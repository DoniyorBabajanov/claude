"""Настройки из переменных окружения (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _hhmm(value: str) -> time:
    h, m = value.strip().split(":")
    return time(int(h), int(m))


@dataclass
class Config:
    api_id: int
    api_hash: str
    bot_token: str
    data_dir: Path
    tz: ZoneInfo
    model: str = "claude-opus-5-5"
    triage_model: str = "claude-opus-5-5"
    owner_context: str = ""
    worker_language: str = "ru"
    feedback_mode: str = "approve"  # approve | auto
    reminder_hours: list[float] = field(default_factory=lambda: [24.0, 3.0, 1.0])
    overdue_repeat_hours: float = 24.0
    digest_times: list[time] = field(default_factory=lambda: [time(9, 0), time(18, 0)])
    work_start: time = time(9, 0)
    work_end: time = time(20, 0)
    work_days: set[int] = field(default_factory=lambda: {1, 2, 3, 4, 5, 6})
    watch_groups: str = "mentions"  # off | mentions | all
    ignore_chats: set[str] = field(default_factory=set)
    debounce_seconds: float = 40.0
    max_file_mb: float = 15.0
    default_deadline_time: str = "18:00"
    signature: str = ""

    @property
    def db_path(self) -> Path:
        return self.data_dir / "assistant.db"

    @property
    def user_session(self) -> str:
        return str(self.data_dir / "user")

    @property
    def bot_session(self) -> str:
        return str(self.data_dir / "bot")


def load_config() -> Config:
    load_dotenv()
    env = os.environ
    missing = [k for k in ("TG_API_ID", "TG_API_HASH", "TG_BOT_TOKEN") if not env.get(k)]
    if missing:
        raise SystemExit(f"Не заданы переменные: {', '.join(missing)}. Заполните .env (см. .env.example).")

    model = env.get("CLAUDE_MODEL", "claude-opus-5-5")
    data_dir = Path(env.get("DATA_DIR", "./data")).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)

    work_hours = env.get("WORK_HOURS", "09:00-20:00").split("-")
    feedback_mode = env.get("FEEDBACK_MODE", "approve").strip().lower()
    if feedback_mode not in ("approve", "auto"):
        raise SystemExit("FEEDBACK_MODE должен быть approve или auto")
    watch_groups = env.get("WATCH_GROUPS", "mentions").strip().lower()
    if watch_groups not in ("off", "mentions", "all"):
        raise SystemExit("WATCH_GROUPS должен быть off, mentions или all")

    return Config(
        api_id=int(env["TG_API_ID"]),
        api_hash=env["TG_API_HASH"],
        bot_token=env["TG_BOT_TOKEN"],
        data_dir=data_dir,
        tz=ZoneInfo(env.get("TIMEZONE", "Asia/Tashkent")),
        model=model,
        triage_model=env.get("CLAUDE_TRIAGE_MODEL") or model,
        owner_context=env.get("OWNER_CONTEXT", ""),
        worker_language=env.get("WORKER_LANGUAGE", "ru").strip().lower(),
        feedback_mode=feedback_mode,
        reminder_hours=sorted((float(x) for x in _list(env.get("REMINDER_HOURS", "24,3,1"))), reverse=True),
        overdue_repeat_hours=float(env.get("OVERDUE_REPEAT_HOURS", "24")),
        digest_times=[_hhmm(x) for x in _list(env.get("DIGEST_TIMES", "09:00,18:00"))],
        work_start=_hhmm(work_hours[0]),
        work_end=_hhmm(work_hours[1]),
        work_days={int(x) for x in _list(env.get("WORK_DAYS", "1,2,3,4,5,6"))},
        watch_groups=watch_groups,
        ignore_chats={x.lstrip("@").lower() for x in _list(env.get("IGNORE_CHATS", ""))},
        debounce_seconds=float(env.get("DEBOUNCE_SECONDS", "40")),
        max_file_mb=float(env.get("MAX_FILE_MB", "15")),
        default_deadline_time=env.get("DEFAULT_DEADLINE_TIME", "18:00"),
        signature=env.get("SIGNATURE", ""),
    )
