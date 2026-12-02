"""Офлайн-тесты: Telegram и Claude подменены заглушками. Запуск: python -m unittest discover tests"""
import asyncio
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import anthropic  # noqa: E402
import httpx2  # noqa: E402
from telethon.tl.types import User  # noqa: E402

from assistant.app import App, _chunks  # noqa: E402
from assistant.brain import Action, Brain, Plan, Review, Triage, WorkerMessage  # noqa: E402
from assistant.config import Config  # noqa: E402
from assistant.db import DB, utcnow  # noqa: E402
from assistant.tg_utils import Debouncer, extract_attachments  # noqa: E402

TZ = ZoneInfo("Asia/Tashkent")
OWNER = 1000
WORKER_TG = 2000


class FakeClient:
    def __init__(self):
        self.sent = []
        self._id = 500

    async def send_message(self, peer, text, **kw):
        self._id += 1
        self.sent.append(SimpleNamespace(peer=peer, text=text, kw=kw, id=self._id))
        return SimpleNamespace(id=self._id)

    async def get_dialogs(self, limit=None):
        return []

    async def get_entity(self, key):
        return User(id=WORKER_TG, first_name="Ахмад", username="ahmad")


class FakeBrain:
    def __init__(self):
        self.triage_result = Triage(importance="urgent", summary="Клиент просит счёт сегодня", action="Отправить счёт")
        self.classify_result = None
        self.review_result = None
        self.digest_calls = []

    async def triage(self, chat_desc, transcript):
        return self.triage_result

    async def classify_worker(self, worker, tasks, transcript, now_local):
        return self.classify_result

    async def review(self, task, worker, text, attachments, timing):
        self.review_args = (task, worker, text, attachments, timing)
        return self.review_result

    async def digest(self, items):
        self.digest_calls.append(items)
        return "Иван: спросил про встречу"


def make_cfg(tmp: str, **kw) -> Config:
    return Config(api_id=1, api_hash="x", bot_token="y", data_dir=Path(tmp), tz=TZ,
                  work_start=time(9, 0), work_end=time(20, 0), work_days={1, 2, 3, 4, 5, 6},
                  digest_times=[time(9, 0)], **kw)


def fake_msg(text, msg_id=1, sender=None):
    sender = sender or User(id=WORKER_TG, first_name="Ахмад")

    async def get_sender():
        return sender

    return SimpleNamespace(raw_text=text, id=msg_id, date=utcnow(), get_sender=get_sender,
                           photo=None, document=None, voice=None, video=None, video_note=None,
                           sticker=None, file=None, fwd_from=None)


def local(y, mo, d, h, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=TZ).astimezone(timezone.utc)


class AppTestBase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = make_cfg(self.tmp.name)
        self.db = DB(Path(self.tmp.name) / "t.db")
        self.brain = FakeBrain()
        self.user, self.bot = FakeClient(), FakeClient()
        self.app = App(self.cfg, self.db, self.brain, self.user, self.bot)
        self.app.owner_id = OWNER
        self.app.send_delay = 0

    def tearDown(self):
        self.db.conn.close()
        self.tmp.cleanup()

    def worker_texts(self):
        return [m.text for m in self.user.sent if m.peer == WORKER_TG]

    def owner_texts(self):
        return [m.text for m in self.bot.sent if m.peer == OWNER]


class TaskTests(AppTestBase):
    async def test_create_task_reminders_and_overdue(self):
        w = self.db.add_worker(WORKER_TG, "Ахмад", "ahmad", "дизайнер")
        # срок: среда 06.01.2027 18:00 по Ташкенту
        result = await self.app.apply_action(Action(type="create_task", worker_id=w["id"], title="Логотип",
                                                    description="3 варианта", deadline="2027-01-06 18:00"))
        self.assertIn("отправлена", result)
        self.assertIn("Новая задача", self.worker_texts()[0])
        self.assertIn("06.01.2027 18:00", self.worker_texts()[0])

        await self.app.tick(local(2027, 1, 5, 10))          # за 32 ч — рано
        self.assertEqual(len(self.worker_texts()), 1)
        await self.app.tick(local(2027, 1, 5, 19))          # за 23 ч — напоминание «за 24»
        self.assertIn("Напоминание", self.worker_texts()[-1])
        await self.app.tick(local(2027, 1, 5, 19, 30))      # повторно не шлём
        self.assertEqual(len(self.worker_texts()), 2)
        await self.app.tick(local(2027, 1, 6, 15, 30))      # за 2.5 ч — «за 3»
        await self.app.tick(local(2027, 1, 6, 17, 30))      # за 0.5 ч — «за 1»
        self.assertEqual(len(self.worker_texts()), 4)
        self.assertIn("30 мин", self.worker_texts()[-1])

        await self.app.tick(local(2027, 1, 6, 18, 30))      # просрочка
        self.assertIn("истёк", self.worker_texts()[-1])
        self.assertTrue(any("Просрочена" in t for t in self.owner_texts()))
        await self.app.tick(local(2027, 1, 6, 19, 30))      # через час — не повторяем
        self.assertEqual(len(self.worker_texts()), 5)
        await self.app.tick(local(2027, 1, 7, 18, 31))      # через сутки — повтор
        self.assertEqual(len(self.worker_texts()), 6)

    async def test_no_reminders_outside_work_hours(self):
        w = self.db.add_worker(WORKER_TG, "Ахмад")
        await self.app.apply_action(Action(type="create_task", worker_id=w["id"], title="Отчёт",
                                           deadline="2027-01-06 10:00"))
        await self.app.tick(local(2027, 1, 6, 7, 30))       # 07:30 — ночь/утро, не пишем
        self.assertEqual(len(self.worker_texts()), 1)
        await self.app.tick(local(2027, 1, 6, 9, 5))        # 09:05 — пишем одно напоминание
        self.assertEqual(len(self.worker_texts()), 2)

    async def test_task_close_to_deadline_skips_passed_reminders(self):
        w = self.db.add_worker(WORKER_TG, "Ахмад")
        deadline = (utcnow() + timedelta(hours=2)).astimezone(TZ).strftime("%Y-%m-%d %H:%M")
        await self.app.apply_action(Action(type="create_task", worker_id=w["id"], title="Срочно", deadline=deadline))
        task = self.db.open_tasks()[0]
        self.assertEqual(sorted(json.loads(task["reminders_sent"])), [3.0, 24.0])

    async def test_update_complete_cancel(self):
        w = self.db.add_worker(WORKER_TG, "Ахмад")
        await self.app.apply_action(Action(type="create_task", worker_id=w["id"], title="A", deadline="2027-01-06 18:00"))
        t = self.db.open_tasks()[0]
        await self.app.apply_action(Action(type="update_task", task_id=t["id"], deadline="2027-01-08"))
        self.assertIn("08.01.2027 18:00", self.worker_texts()[-1])
        await self.app.apply_action(Action(type="complete_task", task_id=t["id"]))
        self.assertEqual(self.db.task(t["id"])["status"], "done")
        self.assertIn("принята", self.worker_texts()[-1])

    def test_validation(self):
        self.assertIsNotNone(self.app._validate_action(Action(type="create_task", worker_id=99, title="x")))
        self.assertIsNotNone(self.app._validate_action(Action(type="add_worker", name="Без юзернейма")))
        w = self.db.add_worker(WORKER_TG, "Ахмад")
        self.assertIsNotNone(self.app._validate_action(Action(type="create_task", worker_id=w["id"], title="x",
                                                              deadline="в пятницу")))
        self.assertIsNone(self.app._validate_action(Action(type="create_task", worker_id=w["id"], title="x",
                                                           deadline="2027-01-06")))

    async def test_add_worker_by_username(self):
        result = await self.app.apply_action(Action(type="add_worker", username="@ahmad", name="Ахмад", role="дизайнер"))
        self.assertIn("Добавлен", result)
        self.assertEqual(self.db.workers()[0]["tg_id"], WORKER_TG)


class SubmissionTests(AppTestBase):
    async def asyncSetUp(self):
        self.worker = self.db.add_worker(WORKER_TG, "Ахмад")
        self.task = self.db.add_task(self.worker["id"], "Логотип", "3 варианта", utcnow() + timedelta(days=1))
        self.brain.classify_result = WorkerMessage(is_submission=True, task_id=self.task["id"], importance="important",
                                                   summary="сдал логотип", action=None)
        self.brain.review_result = Review(verdict="needs_revision", score=6, feedback_to_worker="Нужен вариант в ч/б.",
                                          notes_for_owner="Два варианта из трёх.", needs_manual_check=False)

    async def test_submission_approve_flow(self):
        chat = User(id=WORKER_TG, first_name="Ахмад")
        await self.app._handle_worker_batch(self.worker, chat, [fake_msg("готово, вот варианты")], "готово")
        card = self.bot.sent[-1]
        self.assertIn("сдал(а) задачу", card.text)
        self.assertIn("6/10", card.text)
        self.assertIsNotNone(card.kw.get("buttons"))
        self.assertEqual(self.db.task(self.task["id"])["status"], "submitted")
        self.assertEqual(self.worker_texts(), [])  # без подтверждения работнику ничего не ушло

        # владелец правит отзыв ответом на карточку
        sub = self.db.pending_submissions()[0]
        reply_event = SimpleNamespace(replies=[])

        async def reply(text, **kw):
            reply_event.replies.append(text)
        reply_event.reply = reply
        handled = await self.app._handle_owner_reply(reply_event, sub["owner_msg_id"], "Сделай ещё ч/б, остальное отлично")
        self.assertTrue(handled)
        self.assertEqual(self.db.submission(sub["id"])["feedback"], "Сделай ещё ч/б, остальное отлично")

        # нажимает «Отправить на доработку»
        edits = []

        async def answer(*a, **k):
            pass

        async def edit(text, **k):
            edits.append(text)
        await self.app.on_callback(SimpleNamespace(data=f"sub:{sub['id']}:revise".encode(), answer=answer, edit=edit))
        self.assertEqual(self.worker_texts(), ["Сделай ещё ч/б, остальное отлично"])
        self.assertEqual(self.db.task(self.task["id"])["status"], "revision")
        self.assertIn("доработку", edits[-1])

    async def test_submission_auto_mode(self):
        self.app.cfg.feedback_mode = "auto"
        self.brain.review_result.verdict = "accepted"
        chat = User(id=WORKER_TG, first_name="Ахмад")
        await self.app._handle_worker_batch(self.worker, chat, [fake_msg("готово")], "готово")
        self.assertEqual(self.worker_texts()[0], "Нужен вариант в ч/б.")
        self.assertIn("принята", self.worker_texts()[1])
        self.assertEqual(self.db.task(self.task["id"])["status"], "done")

    async def test_non_submission_goes_to_alert(self):
        self.brain.classify_result = WorkerMessage(is_submission=False, task_id=None, importance="important",
                                                   summary="Спрашивает про шрифт", action="Ответить")
        chat = User(id=WORKER_TG, first_name="Ахмад")
        await self.app._handle_worker_batch(self.worker, chat, [fake_msg("какой шрифт?")], "какой шрифт?")
        self.assertIn("Спрашивает про шрифт", self.owner_texts()[-1])


class InboxTests(AppTestBase):
    async def test_urgent_alert_and_reply_through_bot(self):
        chat = User(id=3000, first_name="Иван", username="ivan")
        await self.app._handle_triage(chat, [fake_msg("Нужен счёт сегодня", 77, chat)], "счёт", True)
        alert = self.bot.sent[-1]
        self.assertIn("Срочно", alert.text)
        self.assertIn("https://t.me/ivan", alert.text)
        ev = SimpleNamespace()

        async def reply(text, **kw):
            ev.last = text
        ev.reply = reply
        self.assertTrue(await self.app._handle_owner_reply(ev, alert.id, "Отправлю через час"))
        sent = self.user.sent[-1]
        self.assertEqual((sent.peer, sent.text, sent.kw.get("reply_to")), (3000, "Отправлю через час", 77))

    async def test_normal_goes_to_digest(self):
        self.brain.triage_result = Triage(importance="normal", summary="Иван спросил про встречу", action=None)
        chat = User(id=3000, first_name="Иван")
        await self.app._handle_triage(chat, [fake_msg("привет", 5, chat)], "привет", True)
        self.assertEqual(self.bot.sent, [])
        await self.app.send_briefing()
        self.assertIn("спросил про встречу", self.bot.sent[-1].text)
        self.assertEqual(self.db.undigested(), [])

    async def test_scheduled_digest_once(self):
        await self.app.tick(local(2027, 1, 6, 9, 1))
        await self.app.tick(local(2027, 1, 6, 9, 2))
        self.assertEqual(sum("Сводка" in t for t in self.owner_texts()), 1)


class UtilTests(unittest.IsolatedAsyncioTestCase):
    async def test_debouncer_batches(self):
        got = []

        async def cb(key, items):
            got.append((key, items))
        d = Debouncer(0.05, cb)
        for i in range(3):
            d.add(1, i)
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.15)
        self.assertEqual(got, [(1, [0, 1, 2])])

    async def test_attachments(self):
        import docx
        buf = io.BytesIO()
        doc = docx.Document()
        doc.add_paragraph("Отчёт за ноябрь")
        doc.save(buf)

        def file_msg(name, mime, data):
            async def download_media(file=None):
                return data
            return SimpleNamespace(photo=None, document=True, voice=None, video=None, video_note=None, sticker=None,
                                   file=SimpleNamespace(name=name, mime_type=mime, size=len(data)),
                                   download_media=download_media)
        msgs = [file_msg("report.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                         buf.getvalue()),
                file_msg("a.pdf", "application/pdf", b"%PDF-1.4"),
                file_msg("notes.txt", "text/plain", "привет".encode()),
                file_msg("design.psd", "image/vnd.adobe.photoshop", b"x")]
        blocks, notes = await extract_attachments(msgs, 15)
        self.assertIn("Отчёт за ноябрь", blocks[0]["source"]["data"])
        self.assertEqual(blocks[1]["source"]["media_type"], "application/pdf")
        self.assertEqual(blocks[2]["source"]["data"], "привет")
        self.assertEqual(len(blocks), 3)
        self.assertIn("design.psd", notes[0])

    def test_chunks(self):
        text = "\n".join(["строка " * 50] * 40)
        parts = _chunks(text)
        self.assertTrue(all(len(p) <= 4000 for p in parts))
        self.assertEqual("\n".join(parts), text)


class BrainRequestTests(unittest.IsolatedAsyncioTestCase):
    """Проверяем, какой запрос уходит в Claude API (без сети)."""

    async def test_triage_request_shape(self):
        captured = {}

        def handler(request):
            captured["body"] = json.loads(request.content)
            captured["beta"] = request.headers.get("anthropic-beta")
            return httpx2.Response(200, json={
                "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                "content": [{"type": "text", "text": json.dumps(
                    {"importance": "urgent", "summary": "Срочно нужен счёт", "action": None})}],
                "stop_reason": "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 10}})

        client = anthropic.AsyncAnthropic(api_key="test",
                                          http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)))
        with tempfile.TemporaryDirectory() as tmp:
            brain = Brain(make_cfg(tmp, owner_context="Я владелец кафе"), client)
            result = await brain.triage("Чат: Иван", "[10:00] Иван: счёт!")
        body = captured["body"]
        self.assertEqual(result.importance, "urgent")
        self.assertEqual(body["model"], "claude-opus-5-5")
        self.assertEqual(body["fallbacks"], "default")
        self.assertIn("server-side-fallback-2026-07-01", captured["beta"])
        self.assertEqual(body["output_config"]["effort"], "low")
        self.assertEqual(body["output_config"]["format"]["type"], "json_schema")
        self.assertIn("Я владелец кафе", body["system"])
        self.assertNotIn("thinking", body)

    async def test_haiku_has_no_fallbacks(self):
        captured = {}

        def handler(request):
            captured["body"] = json.loads(request.content)
            return httpx2.Response(200, json={
                "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
                "content": [{"type": "text", "text": "Сводка"}], "stop_reason": "end_turn", "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1}})

        client = anthropic.AsyncAnthropic(api_key="test",
                                          http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)))
        with tempfile.TemporaryDirectory() as tmp:
            brain = Brain(make_cfg(tmp, triage_model="claude-haiku-5-5"), client)
            text = await brain.digest([{"chat_title": "Иван", "importance": "normal", "summary": "привет"}])
        self.assertEqual(text, "Сводка")
        self.assertNotIn("fallbacks", captured["body"])

    async def test_plan_schema_parses(self):
        payload = {"actions": [{"type": "create_task", "worker_id": 1, "username": None, "name": None, "role": None,
                                "task_id": None, "title": "Логотип", "description": "3 варианта",
                                "deadline": "2027-01-06 18:00", "text": None}], "reply": "Ставлю задачу Ахмаду"}

        def handler(request):
            body = json.loads(request.content)
            self.assertEqual(body["output_config"]["effort"], "medium")
            return httpx2.Response(200, json={
                "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
                "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}})

        client = anthropic.AsyncAnthropic(api_key="test",
                                          http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(handler)))
        with tempfile.TemporaryDirectory() as tmp:
            brain = Brain(make_cfg(tmp), client)
            plan = await brain.plan("Ахмаду логотип до среды", [{"id": 1, "name": "Ахмад", "username": None,
                                                                  "role": None}], [], "2027-01-04 10:00")
        self.assertIsInstance(plan, Plan)
        self.assertEqual(plan.actions[0].title, "Логотип")


if __name__ == "__main__":
    unittest.main()
