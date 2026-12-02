"""Шаблоны сообщений работникам (ru / uz / en) и форматирование времени."""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

WORKER_TEXTS = {
    "ru": {
        "assign": "📌 Новая задача #{id}: {title}\n\n{description}\n\n⏳ Срок: {deadline}\n\n"
                  "Когда будет готово — пришлите результат сюда, в этот чат.",
        "remind": "⏰ Напоминание: задача #{id} «{title}» — срок {deadline} (осталось {left}).",
        "overdue": "⚠️ Срок задачи #{id} «{title}» истёк ({deadline}). Напишите, пожалуйста, статус и когда будет готово.",
        "deadline_changed": "🔄 Задача #{id} «{title}» изменена. Срок: {deadline}.",
        "task_changed": "🔄 Задача #{id} «{title}» изменена:\n\n{description}\n\n⏳ Срок: {deadline}",
        "done": "✅ Задача #{id} «{title}» принята. Спасибо!",
        "cancelled": "❌ Задача #{id} «{title}» отменена.",
        "no_deadline": "без срока",
        "h": "ч", "d": "дн", "m": "мин",
    },
    "uz": {
        "assign": "📌 Yangi vazifa #{id}: {title}\n\n{description}\n\n⏳ Muddat: {deadline}\n\n"
                  "Tayyor bo'lgach, natijani shu chatga yuboring.",
        "remind": "⏰ Eslatma: #{id} «{title}» vazifasi — muddat {deadline} ({left} qoldi).",
        "overdue": "⚠️ #{id} «{title}» vazifasining muddati tugadi ({deadline}). Iltimos, holatini va qachon tayyor bo'lishini yozing.",
        "deadline_changed": "🔄 #{id} «{title}» vazifasi o'zgardi. Muddat: {deadline}.",
        "task_changed": "🔄 #{id} «{title}» vazifasi o'zgardi:\n\n{description}\n\n⏳ Muddat: {deadline}",
        "done": "✅ #{id} «{title}» vazifasi qabul qilindi. Rahmat!",
        "cancelled": "❌ #{id} «{title}» vazifasi bekor qilindi.",
        "no_deadline": "muddatsiz",
        "h": "soat", "d": "kun", "m": "daqiqa",
    },
    "en": {
        "assign": "📌 New task #{id}: {title}\n\n{description}\n\n⏳ Deadline: {deadline}\n\n"
                  "When it's ready, send the result here in this chat.",
        "remind": "⏰ Reminder: task #{id} “{title}” is due {deadline} ({left} left).",
        "overdue": "⚠️ Task #{id} “{title}” is overdue (deadline was {deadline}). Please send a status update and an ETA.",
        "deadline_changed": "🔄 Task #{id} “{title}” was updated. Deadline: {deadline}.",
        "task_changed": "🔄 Task #{id} “{title}” was updated:\n\n{description}\n\n⏳ Deadline: {deadline}",
        "done": "✅ Task #{id} “{title}” is accepted. Thank you!",
        "cancelled": "❌ Task #{id} “{title}” was cancelled.",
        "no_deadline": "no deadline",
        "h": "h", "d": "d", "m": "min",
    },
}

WEEKDAYS_RU = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]


def wt(lang: str, key: str, **kw) -> str:
    texts = WORKER_TEXTS.get(lang, WORKER_TEXTS["ru"])
    return texts[key].format(**kw)


def fmt_dt(dt: datetime | None, tz: ZoneInfo, lang: str = "ru") -> str:
    if dt is None:
        return WORKER_TEXTS.get(lang, WORKER_TEXTS["ru"])["no_deadline"]
    return dt.astimezone(tz).strftime("%d.%m.%Y %H:%M")


def fmt_dt_owner(dt: datetime | None, tz: ZoneInfo) -> str:
    if dt is None:
        return "без срока"
    local = dt.astimezone(tz)
    return f"{WEEKDAYS_RU[local.weekday()]} {local.strftime('%d.%m %H:%M')}"


def fmt_left(delta: timedelta, lang: str) -> str:
    t = WORKER_TEXTS.get(lang, WORKER_TEXTS["ru"])
    minutes = max(0, int(delta.total_seconds() // 60))
    if minutes >= 48 * 60:
        return f"{round(minutes / 1440)} {t['d']}"
    if minutes >= 60:
        return f"{round(minutes / 60)} {t['h']}"
    return f"{minutes} {t['m']}"
