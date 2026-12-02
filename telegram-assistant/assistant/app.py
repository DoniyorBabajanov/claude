"""Логика ассистента: чтение сообщений, уведомления, задачи работников, напоминания, проверка работ."""
from __future__ import annotations

import asyncio
import html
import json
import logging
import re
import secrets
import time as _time
from datetime import datetime, timedelta
from typing import Any, Optional

from telethon import Button, TelegramClient, events, utils
from telethon.errors import FloodWaitError

from .brain import Action, Brain, Plan, Triage
from .config import Config
from .db import DB, parse_iso, utcnow
from .texts import fmt_dt, fmt_dt_owner, fmt_left, wt
from .tg_utils import Debouncer, chat_link, describe, extract_attachments

log = logging.getLogger(__name__)
e = html.escape

LEVEL_ICON = {"urgent": "🔴 <b>Срочно</b>", "important": "🟡 <b>Важно</b>"}
STATUS_RU = {"open": "в работе", "revision": "на доработке", "submitted": "на проверке",
             "done": "принята", "cancelled": "отменена"}
ACTIVE_STATUSES = ("open", "revision")


class App:
    def __init__(self, cfg: Config, db: DB, brain: Brain, user: TelegramClient, bot: TelegramClient):
        self.cfg = cfg
        self.db = db
        self.brain = brain
        self.user = user  # ваш аккаунт (читает сообщения, пишет работникам)
        self.bot = bot    # бот-пульт: уведомления и команды владельца
        self.owner_id: int = 0
        self.bot_id: int = 0
        self.pending_plans: dict[str, Plan] = {}
        self.debouncer = Debouncer(cfg.debounce_seconds, self._flush_chat)
        self._last_error_report = 0.0
        self._auto_sent: dict[int, float] = {}  # куда ассистент сам только что написал
        self.send_delay = 1.0

    # ================= запуск =================

    async def start(self) -> None:
        await self.user.connect()
        if not await self.user.is_user_authorized():
            raise SystemExit("Аккаунт Telegram не авторизован. Сначала выполните: python login.py")
        await self.bot.start(bot_token=self.cfg.bot_token)
        me = await self.user.get_me()
        self.owner_id = me.id
        self.bot_id = (await self.bot.get_me()).id
        await self.user.get_dialogs(limit=300)  # прогреваем кэш собеседников
        self._register_handlers()
        try:
            await self.notify_owner("✅ Ассистент запущен. /help — что я умею.")
        except Exception:  # noqa: BLE001
            log.warning("Не могу написать вам через бота — откройте бота и нажмите /start")
        log.info("Запущено: аккаунт %s, бот %s", self.owner_id, self.bot_id)

    async def run(self) -> None:
        await self.start()
        await asyncio.gather(
            self.user.run_until_disconnected(),
            self.bot.run_until_disconnected(),
            self._scheduler_loop(),
        )

    def _register_handlers(self) -> None:
        self.user.add_event_handler(self.on_incoming, events.NewMessage(incoming=True))
        self.user.add_event_handler(self.on_outgoing, events.NewMessage(outgoing=True))
        self.bot.add_event_handler(self.on_owner_message, events.NewMessage(incoming=True, from_users=self.owner_id))
        self.bot.add_event_handler(self.on_callback, events.CallbackQuery(chats=self.owner_id, func=lambda ev: ev.sender_id == self.owner_id))

    # ================= отправка =================

    async def notify_owner(self, text: str, buttons: Any = None) -> int:
        chunks = _chunks(text)
        last_id = 0
        for i, chunk in enumerate(chunks):
            kb = buttons if i == len(chunks) - 1 else None
            try:
                msg = await self.bot.send_message(self.owner_id, chunk, parse_mode="html",
                                                  link_preview=False, buttons=kb)
            except FloodWaitError:
                raise
            except Exception:  # noqa: BLE001 — например, разрезанный HTML-тег: шлём простым текстом
                plain = html.unescape(re.sub(r"<[^>]+>", "", chunk))
                msg = await self.bot.send_message(self.owner_id, plain, parse_mode=None,
                                                  link_preview=False, buttons=kb)
            last_id = msg.id
        return last_id

    async def send_as_owner(self, peer: int, text: str, reply_to: Optional[int] = None) -> None:
        for attempt in range(3):
            try:
                await self.user.send_message(peer, text, reply_to=reply_to)
                return
            except FloodWaitError as err:
                await asyncio.sleep(err.seconds + 1)
            except ValueError:
                # собеседника нет в кэше — обновляем список диалогов и пробуем ещё раз
                if attempt:
                    raise
                await self.user.get_dialogs(limit=None)
        raise RuntimeError("Telegram не дал отправить сообщение (FloodWait)")

    async def send_worker(self, worker: dict, text: str) -> None:
        if self.cfg.signature:
            text = f"{text}\n\n{self.cfg.signature}"
        self._auto_sent[worker["tg_id"]] = _time.monotonic()
        await self.send_as_owner(worker["tg_id"], text)
        await asyncio.sleep(self.send_delay)  # не спешим, чтобы Telegram не счёл это рассылкой

    async def _report_error(self, where: str, err: Exception) -> None:
        log.exception("%s: %s", where, err)
        if _time.monotonic() - self._last_error_report > 3600:
            self._last_error_report = _time.monotonic()
            try:
                await self.notify_owner(f"⚠️ Ошибка ({e(where)}): <code>{e(str(err)[:500])}</code>")
            except Exception:  # noqa: BLE001
                pass

    # ================= входящие в ваш аккаунт =================

    async def on_incoming(self, event: events.NewMessage.Event) -> None:
        if event.chat_id in (self.bot_id, self.owner_id) or event.sender_id == self.bot_id:
            return
        if event.is_channel and not event.is_group:
            return  # каналы-рассылки не разбираем
        if event.is_group and (self.cfg.watch_groups == "off" or
                               (self.cfg.watch_groups == "mentions" and not event.mentioned)):
            return
        sender = await event.get_sender()
        if getattr(sender, "bot", False) and not event.is_group:
            return  # боты (рассылки, сервисы) — пропускаем
        chat = await event.get_chat()
        names = {str(event.chat_id), str(getattr(chat, "username", "") or "").lower()}
        if names & self.cfg.ignore_chats:
            return
        self.debouncer.add(event.chat_id, event.message)

    async def on_outgoing(self, event: events.NewMessage.Event) -> None:
        # Вы сами ответили в чате — значит, уже в курсе: уведомление не нужно.
        # Исключения: сообщения, которые отправил сам ассистент, и чаты работников
        # (сданную работу проверяем, даже если вы успели что-то ответить).
        if _time.monotonic() - self._auto_sent.get(event.chat_id, 0.0) < 15:
            return
        if self.db.active_worker_by_tg(event.chat_id):
            return
        self.debouncer.drop(event.chat_id)

    async def _flush_chat(self, chat_id: int, messages: list) -> None:
        chat = await messages[-1].get_chat()
        is_private = messages[-1].is_private
        transcript = await self._transcript(messages)
        worker = self.db.active_worker_by_tg(chat_id) if is_private else None
        if worker:
            await self._handle_worker_batch(worker, chat, messages, transcript)
        else:
            await self._handle_triage(chat, messages, transcript, is_private)

    async def _transcript(self, messages: list) -> str:
        lines = []
        for m in messages:
            sender = await m.get_sender()
            name = utils.get_display_name(sender) if sender else "?"
            lines.append(f"[{m.date.astimezone(self.cfg.tz):%H:%M}] {name}: {describe(m)}")
        return "\n".join(lines)

    async def _handle_triage(self, chat: Any, messages: list, transcript: str, is_private: bool,
                             label: Optional[str] = None) -> None:
        title = label or utils.get_display_name(chat)
        chat_desc = f"Чат: {title} ({'личные сообщения' if is_private else 'группа'})"
        try:
            tri = await self.brain.triage(chat_desc, transcript)
        except Exception as err:  # noqa: BLE001
            await self._report_error("разбор сообщений", err)
            tri = Triage(importance="normal", summary=transcript[:300], action=None)
        await self._deliver(chat, messages, title, tri.importance, tri.summary, tri.action, transcript)

    async def _deliver(self, chat: Any, messages: list, title: str, importance: str, summary: str,
                       action: Optional[str], transcript: str) -> None:
        chat_id = utils.get_peer_id(chat)
        if importance in LEVEL_ICON:
            link = chat_link(chat, messages[-1].id)
            text = f"{LEVEL_ICON[importance]} · {e(title)}\n{e(summary)}"
            if action:
                text += f"\n👉 {e(action)}"
            if link:
                text += f'\n<a href="{e(link)}">Открыть чат</a>'
            text += "\n<i>Ответьте на это сообщение — отправлю ответ в этот чат от вашего имени.</i>"
            bot_msg_id = await self.notify_owner(text)
            self.db.add_alert(bot_msg_id, chat_id, messages[-1].id)
            self.db.add_inbox(chat_id, title, transcript, importance, summary, digested=True)
        else:
            self.db.add_inbox(chat_id, title, transcript, importance, summary)

    # ================= работники =================

    def _task_view(self, t: dict) -> dict:
        t = dict(t)
        dl = parse_iso(t.get("deadline"))
        t["deadline_local"] = dl.astimezone(self.cfg.tz).strftime("%Y-%m-%d %H:%M") if dl else None
        return t

    def _now_local_str(self) -> str:
        now = utcnow().astimezone(self.cfg.tz)
        days = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
        return f"{now:%Y-%m-%d %H:%M}, {days[now.weekday()]} ({self.cfg.tz.key})"

    async def _handle_worker_batch(self, worker: dict, chat: Any, messages: list, transcript: str) -> None:
        tasks = [self._task_view(t) for t in self.db.open_tasks(worker["id"])]
        label = f"👷 {worker['name']}"
        if not tasks:
            await self._handle_triage(chat, messages, transcript, True, label=label)
            return
        try:
            cls = await self.brain.classify_worker(worker, tasks, transcript, self._now_local_str())
        except Exception as err:  # noqa: BLE001
            await self._report_error("разбор сообщений работника", err)
            await self._deliver(chat, messages, label, "important", transcript[:300], None, transcript)
            return
        task = next((t for t in tasks if t["id"] == cls.task_id), None)
        if cls.is_submission and task:
            await self._handle_submission(worker, task, messages, transcript)
        else:
            await self._deliver(chat, messages, label, cls.importance, cls.summary, cls.action, transcript)

    async def _handle_submission(self, worker: dict, task: dict, messages: list, transcript: str) -> None:
        now = utcnow()
        deadline = parse_iso(task.get("deadline"))
        if deadline is None:
            timing = "срок не был установлен"
        elif now <= deadline:
            timing = f"срок {fmt_dt(deadline, self.cfg.tz)}, сдано вовремя"
        else:
            timing = f"срок {fmt_dt(deadline, self.cfg.tz)}, сдано с опозданием на {fmt_left(now - deadline, 'ru')}"
        blocks, notes = await extract_attachments(messages, self.cfg.max_file_mb)
        try:
            review = await self.brain.review(task, worker, transcript, blocks, timing)
        except Exception as err:  # noqa: BLE001
            await self._report_error("проверка работы", err)
            await self.notify_owner(
                f"📥 <b>{e(worker['name'])}</b> прислал(а) работу по задаче #{task['id']} «{e(task['title'])}», "
                f"но автоматически проверить не получилось — посмотрите сами.")
            self.db.update_task(task["id"], status="submitted")
            return
        owner_notes = review.notes_for_owner
        if notes:
            owner_notes += "\n⚠️ " + "\n⚠️ ".join(notes)
        manual = review.needs_manual_check or bool(notes)
        sub = self.db.add_submission(task["id"], worker["id"], transcript, review.verdict, review.score,
                                     review.feedback_to_worker, owner_notes)
        self.db.update_task(task["id"], status="submitted")

        if self.cfg.feedback_mode == "auto" and not manual:
            await self._send_feedback(sub["id"], accept=review.verdict == "accepted")
            verdict = "✅ принята" if review.verdict == "accepted" else "🔁 отправлена на доработку"
            await self.notify_owner(
                f"📥 <b>{e(worker['name'])}</b> сдал(а) задачу #{task['id']} «{e(task['title'])}» — {verdict}, "
                f"оценка {review.score}/10.\n\n<b>Заметки:</b>\n{e(owner_notes)}\n\n"
                f"<b>Отправленный отзыв:</b>\n<blockquote>{e(review.feedback_to_worker)}</blockquote>")
            return
        await self._send_review_card(sub["id"])

    async def _send_review_card(self, sub_id: int) -> None:
        sub = self.db.submission(sub_id)
        task = self.db.task(sub["task_id"])
        worker = self.db.worker(sub["worker_id"])
        verdict = "✅ можно принять" if sub["verdict"] == "accepted" else "🔁 нужна доработка"
        text = (f"📥 <b>{e(worker['name'])}</b> сдал(а) задачу #{task['id']} «{e(task['title'])}»\n"
                f"Оценка: <b>{sub['score']}/10</b> · {verdict}\n\n"
                f"<b>Заметки для вас:</b>\n{e(sub['notes'] or '')}\n\n"
                f"<b>Черновик отзыва работнику:</b>\n<blockquote>{e(sub['feedback'] or '')}</blockquote>\n"
                f"<i>Чтобы изменить отзыв, ответьте на это сообщение своим текстом.</i>")
        buttons = [
            [Button.inline("📤 Отправить и принять", f"sub:{sub_id}:accept".encode())],
            [Button.inline("🔁 Отправить на доработку", f"sub:{sub_id}:revise".encode())],
            [Button.inline("🗑 Не отправлять", f"sub:{sub_id}:skip".encode())],
        ]
        msg_id = await self.notify_owner(text, buttons=buttons)
        self.db.update_submission(sub_id, owner_msg_id=msg_id)

    async def _send_feedback(self, sub_id: int, accept: bool) -> str:
        sub = self.db.submission(sub_id)
        task = self.db.task(sub["task_id"])
        worker = self.db.worker(sub["worker_id"])
        await self.send_worker(worker, sub["feedback"])
        if accept:
            self.db.update_task(task["id"], status="done")
            await self.send_worker(worker, wt(self.cfg.worker_language, "done", id=task["id"], title=task["title"]))
        else:
            self.db.update_task(task["id"], status="revision")
        self.db.update_submission(sub_id, status="sent")
        return "принята" if accept else "возвращена на доработку"

    # ================= пульт владельца (бот) =================

    async def on_owner_message(self, event: events.NewMessage.Event) -> None:
        try:
            await self._owner_message(event)
        except Exception as err:  # noqa: BLE001
            log.exception("Ошибка команды")
            await event.reply(f"⚠️ Ошибка: <code>{e(str(err)[:500])}</code>", parse_mode="html")

    async def _owner_message(self, event: events.NewMessage.Event) -> None:
        msg = event.message
        text = (msg.raw_text or "").strip()

        if msg.contact:
            await self._add_worker_from_contact(event)
            return

        if msg.reply_to_msg_id and text and not text.startswith("/"):
            if await self._handle_owner_reply(event, msg.reply_to_msg_id, text):
                return

        cmd, _, arg = text.partition(" ")
        cmd = cmd.split("@")[0].lower()
        if cmd in ("/start", "/help"):
            await event.reply(self._help_text(), parse_mode="html")
        elif cmd == "/tasks":
            await event.reply(self._tasks_text(), parse_mode="html")
        elif cmd == "/workers":
            await event.reply(self._workers_text(), parse_mode="html")
        elif cmd == "/digest":
            await self.send_briefing("Сводка по запросу")
        elif cmd in ("/done", "/cancel", "/remind"):
            await self._quick_task_command(event, cmd, arg)
        elif text and not text.startswith("/"):
            await self._plan_from_text(event, text)
        elif text:
            await event.reply("Не знаю такой команды. /help — список.")

    async def _handle_owner_reply(self, event: Any, reply_to: int, text: str) -> bool:
        sub = self.db.submission_by_owner_msg(reply_to)
        if sub:
            if sub["status"] != "pending":
                await event.reply("Этот отзыв уже обработан.")
                return True
            self.db.update_submission(sub["id"], feedback=text, owner_msg_id=None)
            await event.reply("✏️ Отзыв обновлён. Проверьте и подтвердите:")
            await self._send_review_card(sub["id"])
            return True
        alert = self.db.alert(reply_to)
        if alert:
            await self.send_as_owner(alert["chat_id"], text, reply_to=alert["msg_id"])
            await event.reply("✅ Отправлено.")
            return True
        return False

    async def _add_worker_from_contact(self, event: Any) -> None:
        contact = event.message.contact
        if not contact.user_id:
            await event.reply("Этот контакт не зарегистрирован в Telegram.")
            return
        entity = None
        for key in (contact.user_id, contact.phone_number):
            try:
                entity = await self.user.get_entity(key)
                break
            except Exception:  # noqa: BLE001
                continue
        if entity is None:
            await event.reply("Не нашёл этого человека в вашем аккаунте. Сохраните его в контакты или напишите "
                              "ему одно сообщение, затем пришлите контакт ещё раз.")
            return
        name = " ".join(x for x in (contact.first_name, contact.last_name) if x) or utils.get_display_name(entity)
        worker = self.db.add_worker(entity.id, name, getattr(entity, "username", None))
        await event.reply(f"👷 Добавлен работник: <b>{e(worker['name'])}</b> (id {worker['id']}).",
                          parse_mode="html")

    async def _quick_task_command(self, event: Any, cmd: str, arg: str) -> None:
        task = self.db.task(int(arg.strip().lstrip("#"))) if arg.strip().lstrip("#").isdigit() else None
        if not task:
            await event.reply(f"Укажите номер задачи, например: {cmd} 5")
            return
        action_type = {"/done": "complete_task", "/cancel": "cancel_task"}.get(cmd)
        if action_type:
            result = await self.apply_action(Action(type=action_type, task_id=task["id"]))
        else:
            worker = self.db.worker(task["worker_id"])
            dl = parse_iso(task["deadline"])
            text = (wt(self.cfg.worker_language, "remind", id=task["id"], title=task["title"],
                       deadline=fmt_dt(dl, self.cfg.tz, self.cfg.worker_language),
                       left=fmt_left(dl - utcnow(), self.cfg.worker_language))
                    if dl and dl > utcnow() else
                    wt(self.cfg.worker_language, "overdue", id=task["id"], title=task["title"],
                       deadline=fmt_dt(dl, self.cfg.tz, self.cfg.worker_language)))
            await self.send_worker(worker, text)
            result = f"⏰ Напоминание отправлено: {worker['name']}"
        await event.reply(result)

    async def _plan_from_text(self, event: Any, text: str) -> None:
        async with self.bot.action(self.owner_id, "typing"):
            plan = await self.brain.plan(
                text, self.db.workers(), [self._task_view(t) for t in self.db.open_tasks()], self._now_local_str())
        if not plan.actions:
            await event.reply(plan.reply or "Не понял, что сделать. Попробуйте сформулировать иначе.")
            return
        lines, errors = [], []
        for a in plan.actions:
            problem = self._validate_action(a)
            (errors if problem else lines).append(problem or self._describe_action(a))
        if errors:
            await event.reply("⚠️ Не могу выполнить:\n" + "\n".join(f"• {e(x)}" for x in errors)
                              + ("\n\n" + e(plan.reply) if plan.reply else ""), parse_mode="html")
            return
        plan_id = secrets.token_hex(4)
        self.pending_plans[plan_id] = plan
        await event.reply(
            f"{e(plan.reply)}\n\n" + "\n".join(f"• {x}" for x in lines),
            parse_mode="html",
            buttons=[[Button.inline("✅ Выполнить", f"plan:{plan_id}:ok".encode()),
                      Button.inline("❌ Отмена", f"plan:{plan_id}:no".encode())]],
        )

    def _parse_deadline(self, value: Optional[str]) -> Optional[datetime]:
        if not value:
            return None
        value = value.strip().replace("T", " ")
        if len(value) == 10:
            value = f"{value} {self.cfg.default_deadline_time}"
        return datetime.strptime(value[:16], "%Y-%m-%d %H:%M").replace(tzinfo=self.cfg.tz)

    def _validate_action(self, a: Action) -> Optional[str]:
        needs_worker = a.type in ("remove_worker", "create_task", "message_worker")
        if needs_worker and not (a.worker_id and self.db.worker(a.worker_id)):
            return f"{a.type}: работник не найден"
        if a.type in ("update_task", "complete_task", "cancel_task") and not (a.task_id and self.db.task(a.task_id)):
            return f"{a.type}: задача #{a.task_id} не найдена"
        if a.type == "add_worker" and not a.username:
            return "чтобы добавить работника, нужен его @username (или пришлите мне его контакт)"
        if a.type == "create_task" and not a.title:
            return "у задачи нет названия"
        if a.type == "message_worker" and not a.text:
            return "пустое сообщение"
        try:
            self._parse_deadline(a.deadline)
        except ValueError:
            return f"не понял срок: {a.deadline}"
        return None

    def _describe_action(self, a: Action) -> str:
        w = self.db.worker(a.worker_id) if a.worker_id else None
        t = self.db.task(a.task_id) if a.task_id else None
        dl = fmt_dt_owner(self._parse_deadline(a.deadline), self.cfg.tz) if a.deadline else None
        if a.type == "add_worker":
            return f"👷 Добавить работника @{e(a.username.lstrip('@'))} — {e(a.name or '')}{', ' + e(a.role) if a.role else ''}"
        if a.type == "remove_worker":
            return f"🚫 Убрать работника {e(w['name'])}"
        if a.type == "create_task":
            return (f"📌 Задача для <b>{e(w['name'])}</b>: {e(a.title)}\n   ⏳ {dl or 'без срока'}"
                    + (f"\n   {e(a.description)}" if a.description else ""))
        if a.type == "update_task":
            changes = [x for x in (f"название: {e(a.title)}" if a.title else "",
                                   f"описание: {e(a.description)}" if a.description else "",
                                   f"срок: {dl}" if dl else "") if x]
            return f"🔄 Задача #{t['id']} «{e(t['title'])}»: " + "; ".join(changes)
        if a.type == "complete_task":
            return f"✅ Закрыть задачу #{t['id']} «{e(t['title'])}»"
        if a.type == "cancel_task":
            return f"❌ Отменить задачу #{t['id']} «{e(t['title'])}»"
        if a.type == "message_worker":
            return f"✉️ Написать {e(w['name'])}: «{e(a.text)}»"
        return a.type

    def _mark_passed_reminders(self, deadline: Optional[datetime]) -> list[float]:
        """Напоминания, время которых уже прошло к моменту постановки задачи, не шлём."""
        if not deadline:
            return []
        now = utcnow()
        return [h for h in self.cfg.reminder_hours if now >= deadline - timedelta(hours=h)]

    async def apply_action(self, a: Action) -> str:
        lang, tz = self.cfg.worker_language, self.cfg.tz
        if a.type == "add_worker":
            entity = await self.user.get_entity(a.username.lstrip("@"))
            name = a.name or utils.get_display_name(entity)
            w = self.db.add_worker(entity.id, name, getattr(entity, "username", None), a.role)
            return f"👷 Добавлен работник {w['name']} (id {w['id']})"
        if a.type == "remove_worker":
            w = self.db.worker(a.worker_id)
            self.db.deactivate_worker(w["id"])
            return f"🚫 {w['name']} больше не в списке работников"
        if a.type == "create_task":
            w = self.db.worker(a.worker_id)
            deadline = self._parse_deadline(a.deadline)
            t = self.db.add_task(w["id"], a.title, a.description or "", deadline)
            self.db.update_task(t["id"], reminders_sent=self._mark_passed_reminders(deadline))
            await self.send_worker(w, wt(lang, "assign", id=t["id"], title=t["title"],
                                         description=t["description"] or t["title"],
                                         deadline=fmt_dt(deadline, tz, lang)))
            return f"📌 Задача #{t['id']} отправлена: {w['name']}"
        t = self.db.task(a.task_id) if a.task_id else None
        w = self.db.worker(t["worker_id"]) if t else self.db.worker(a.worker_id)
        if a.type == "update_task":
            fields: dict[str, Any] = {}
            if a.title:
                fields["title"] = a.title
            if a.description:
                fields["description"] = a.description
            deadline = self._parse_deadline(a.deadline)
            if deadline:
                fields.update(deadline=deadline, reminders_sent=self._mark_passed_reminders(deadline),
                              last_overdue_ping=None)
            t = self.db.update_task(t["id"], **fields)
            dl_text = fmt_dt(parse_iso(t["deadline"]), tz, lang)
            if a.description:
                await self.send_worker(w, wt(lang, "task_changed", id=t["id"], title=t["title"],
                                             description=t["description"], deadline=dl_text))
            else:
                await self.send_worker(w, wt(lang, "deadline_changed", id=t["id"], title=t["title"],
                                             deadline=dl_text))
            return f"🔄 Задача #{t['id']} обновлена, {w['name']} уведомлён(а)"
        if a.type == "complete_task":
            self.db.update_task(t["id"], status="done")
            await self.send_worker(w, wt(lang, "done", id=t["id"], title=t["title"]))
            return f"✅ Задача #{t['id']} закрыта"
        if a.type == "cancel_task":
            self.db.update_task(t["id"], status="cancelled")
            await self.send_worker(w, wt(lang, "cancelled", id=t["id"], title=t["title"]))
            return f"❌ Задача #{t['id']} отменена"
        if a.type == "message_worker":
            await self.send_worker(w, a.text)
            return f"✉️ Отправлено: {w['name']}"
        return f"неизвестное действие {a.type}"

    async def on_callback(self, event: events.CallbackQuery.Event) -> None:
        kind, ident, choice = event.data.decode().split(":")
        try:
            if kind == "plan":
                plan = self.pending_plans.pop(ident, None)
                if plan is None:
                    await event.answer("План устарел — отправьте запрос ещё раз.", alert=True)
                    return
                if choice == "no":
                    await event.edit("❌ Отменено.")
                    return
                await event.answer("Выполняю…")
                results = []
                for a in plan.actions:
                    try:
                        results.append(await self.apply_action(a))
                    except Exception as err:  # noqa: BLE001
                        log.exception("Действие %s", a.type)
                        results.append(f"⚠️ {a.type}: {err}")
                await event.edit("\n".join(results))
            elif kind == "sub":
                sub = self.db.submission(int(ident))
                if not sub or sub["status"] != "pending":
                    await event.answer("Уже обработано.", alert=True)
                    return
                if choice == "skip":
                    self.db.update_submission(sub["id"], status="discarded")
                    await event.edit("🗑 Отзыв не отправлен. Задача осталась «на проверке» — "
                                     "закройте её командой /done или верните текстом.")
                    return
                await event.answer("Отправляю…")
                result = await self._send_feedback(sub["id"], accept=choice == "accept")
                task = self.db.task(sub["task_id"])
                await event.edit(f"📤 Отзыв отправлен, задача #{task['id']} «{task['title']}» {result}.")
        except Exception as err:  # noqa: BLE001
            log.exception("Ошибка кнопки")
            await self.notify_owner(f"⚠️ Ошибка: <code>{e(str(err)[:500])}</code>")

    # ================= тексты для владельца =================

    def _help_text(self) -> str:
        times = ", ".join(t.strftime("%H:%M") for t in self.cfg.digest_times)
        hours = ", ".join(f"{h:g}" for h in self.cfg.reminder_hours)
        mode = ("показываю вам проверку и черновик отзыва, отправляю после вашего подтверждения"
                if self.cfg.feedback_mode == "approve" else "отправляю отзыв сам и присылаю вам копию")
        return (
            "<b>Я ваш ассистент.</b>\n\n"
            "📨 <b>Сообщения.</b> Читаю входящие в вашем аккаунте и сразу сообщаю о важных "
            "(🔴 срочно, 🟡 важно). Остальное — в сводке в " + times + ".\n"
            "Ответьте на моё уведомление — я отправлю ответ в тот чат от вашего имени.\n\n"
            "👷 <b>Работники и задачи.</b> Пишите обычным текстом, например:\n"
            "• <i>Добавь работника @ahmad — Ахмад, дизайнер</i>\n"
            "• <i>Ахмаду: 3 варианта логотипа для кафе, до пятницы 18:00</i>\n"
            "• <i>Перенеси срок задачи 5 на понедельник</i>\n"
            "• <i>Напиши Диле, чтобы прислала отчёт</i>\n"
            "• <i>Что сейчас у Ахмада?</i>\n"
            "Или пришлите мне контакт работника — добавлю его.\n"
            "Перед действием я покажу, что понял, и попрошу подтвердить.\n\n"
            f"⏰ <b>Напоминания.</b> Пишу работникам за {hours} ч до срока и при просрочке "
            f"(в рабочее время {self.cfg.work_start:%H:%M}–{self.cfg.work_end:%H:%M}).\n\n"
            f"🔍 <b>Проверка работ.</b> Когда работник присылает результат, я проверяю его по задаче и {mode}.\n\n"
            "<b>Команды:</b> /tasks — задачи, /workers — работники, /digest — сводка сейчас, "
            "/done N — закрыть задачу, /cancel N — отменить, /remind N — напомнить сейчас."
        )

    def _tasks_text(self) -> str:
        tasks = self.db.open_tasks()
        if not tasks:
            return "Открытых задач нет."
        now = utcnow()
        out = ["<b>Открытые задачи:</b>"]
        for t in tasks:
            dl = parse_iso(t["deadline"])
            late = " ⚠️ просрочена" if dl and dl < now and t["status"] in ACTIVE_STATUSES else ""
            out.append(f"#{t['id']} <b>{e(t['worker_name'])}</b>: {e(t['title'])} — "
                       f"{fmt_dt_owner(dl, self.cfg.tz)}, {STATUS_RU.get(t['status'], t['status'])}{late}")
        return "\n".join(out)

    def _workers_text(self) -> str:
        workers = self.db.workers()
        if not workers:
            return "Работников пока нет. Напишите: «Добавь работника @username — Имя, должность» или пришлите контакт."
        out = ["<b>Работники:</b>"]
        for w in workers:
            n = len(self.db.open_tasks(w["id"]))
            out.append(f"{w['id']}. <b>{e(w['name'])}</b>"
                       f"{' @' + e(w['username']) if w['username'] else ''}"
                       f"{' — ' + e(w['role']) if w['role'] else ''} · открытых задач: {n}")
        return "\n".join(out)

    async def send_briefing(self, title: str = "Сводка") -> None:
        now = utcnow()
        today = now.astimezone(self.cfg.tz).date()
        tasks = self.db.open_tasks()
        overdue, due_today, submitted = [], [], []
        for t in tasks:
            dl = parse_iso(t["deadline"])
            if t["status"] == "submitted":
                submitted.append(t)
            elif dl and dl < now:
                overdue.append(t)
            elif dl and dl.astimezone(self.cfg.tz).date() == today:
                due_today.append(t)

        def line(t: dict) -> str:
            return f"#{t['id']} {e(t['worker_name'])}: {e(t['title'])} ({fmt_dt_owner(parse_iso(t['deadline']), self.cfg.tz)})"

        parts = [f"🗓 <b>{e(title)}</b> · {now.astimezone(self.cfg.tz):%d.%m %H:%M}"]
        if overdue:
            parts.append("⚠️ <b>Просрочено:</b>\n" + "\n".join(map(line, overdue)))
        if due_today:
            parts.append("⏳ <b>Срок сегодня:</b>\n" + "\n".join(map(line, due_today)))
        if submitted:
            parts.append("📥 <b>Ждут вашей проверки:</b>\n" + "\n".join(map(line, submitted)))
        if tasks and not (overdue or due_today or submitted):
            parts.append(f"Задачи: открыто {len(tasks)}, срочного нет.")

        items = self.db.undigested()
        if items:
            try:
                digest = await self.brain.digest(items)
            except Exception as err:  # noqa: BLE001
                await self._report_error("сводка", err)
                digest = "\n".join(f"• {i['chat_title']}: {i['summary']}" for i in items)
            parts.append(f"📨 <b>Сообщения ({len(items)}):</b>\n{e(digest)}")
            self.db.mark_digested([i["id"] for i in items])
        else:
            parts.append("📨 Новых неважных сообщений нет.")
        await self.notify_owner("\n\n".join(parts))

    # ================= планировщик =================

    async def _scheduler_loop(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception as err:  # noqa: BLE001
                await self._report_error("планировщик", err)
            await asyncio.sleep(60)

    def _is_work_time(self, local: datetime) -> bool:
        return (local.isoweekday() in self.cfg.work_days
                and self.cfg.work_start <= local.time() < self.cfg.work_end)

    async def tick(self, now: Optional[datetime] = None) -> None:
        now = now or utcnow()
        local = now.astimezone(self.cfg.tz)
        working = self._is_work_time(local)
        lang, tz = self.cfg.worker_language, self.cfg.tz

        for t in self.db.open_tasks():
            if t["status"] not in ACTIVE_STATUSES or not t["deadline"] or not working:
                continue
            worker = self.db.worker(t["worker_id"])
            if not worker or not worker["active"]:
                continue
            deadline = parse_iso(t["deadline"])
            if now < deadline:
                sent = set(json.loads(t["reminders_sent"]))
                due = [h for h in self.cfg.reminder_hours if now >= deadline - timedelta(hours=h) and h not in sent]
                if due:
                    await self.send_worker(worker, wt(lang, "remind", id=t["id"], title=t["title"],
                                                      deadline=fmt_dt(deadline, tz, lang),
                                                      left=fmt_left(deadline - now, lang)))
                    self.db.update_task(t["id"], reminders_sent=sorted(sent | set(due)))
            else:
                last = parse_iso(t["last_overdue_ping"])
                if last is None or now - last >= timedelta(hours=self.cfg.overdue_repeat_hours):
                    await self.send_worker(worker, wt(lang, "overdue", id=t["id"], title=t["title"],
                                                      deadline=fmt_dt(deadline, tz, lang)))
                    self.db.update_task(t["id"], last_overdue_ping=now)
                    await self.notify_owner(
                        f"⚠️ Просрочена задача #{t['id']} «{e(t['title'])}» — {e(worker['name'])} "
                        f"(срок {fmt_dt_owner(deadline, tz)}). Работнику отправлено напоминание.")

        for slot_time in self.cfg.digest_times:
            slot = local.replace(hour=slot_time.hour, minute=slot_time.minute, second=0, microsecond=0)
            key = f"digest:{slot:%Y-%m-%d %H:%M}"
            if slot <= local < slot + timedelta(hours=2) and not self.db.get(key):
                self.db.set(key, "1")
                await self.send_briefing()


def _chunks(text: str, limit: int = 4000) -> list[str]:
    """Telegram ограничивает сообщение 4096 символами — режем по строкам."""
    if len(text) <= limit:
        return [text]
    out, cur = [], ""
    for line in text.split("\n"):
        while len(line) > limit:
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:limit])
            line = line[limit:]
        if len(cur) + len(line) + 1 > limit:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out
