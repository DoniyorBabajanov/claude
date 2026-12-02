"""Вспомогательные функции для Telegram: описание сообщений, ссылки, вложения, склейка серий сообщений."""
from __future__ import annotations

import asyncio
import base64
import io
import logging
import time as _time
from typing import Any, Awaitable, Callable, Hashable, Optional

log = logging.getLogger(__name__)

IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # лимит API на одно изображение
MAX_TEXT_CHARS = 300_000
TEXT_EXTENSIONS = {
    ".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".yaml", ".yml", ".html", ".htm", ".css", ".js", ".ts",
    ".py", ".java", ".kt", ".c", ".h", ".cpp", ".cs", ".go", ".php", ".rb", ".sql", ".log", ".ini", ".toml",
}
MAX_ATTACHMENTS = 8


def describe(msg: Any) -> str:
    """Короткое текстовое описание сообщения (без скачивания файлов)."""
    parts: list[str] = []
    if getattr(msg, "fwd_from", None):
        parts.append("[переслано]")
    file = getattr(msg, "file", None)
    if getattr(msg, "photo", None):
        parts.append("[фото]")
    elif getattr(msg, "voice", None):
        parts.append(f"[голосовое, {getattr(file, 'duration', None) or '?'} с]")
    elif getattr(msg, "video_note", None):
        parts.append("[видеосообщение]")
    elif getattr(msg, "video", None):
        parts.append("[видео]")
    elif getattr(msg, "sticker", None):
        parts.append("[стикер]")
    elif getattr(msg, "gif", None):
        parts.append("[gif]")
    elif getattr(msg, "contact", None):
        parts.append("[контакт]")
    elif getattr(msg, "geo", None):
        parts.append("[геолокация]")
    elif getattr(msg, "poll", None):
        parts.append("[опрос]")
    elif getattr(msg, "document", None):
        name = getattr(file, "name", None) or getattr(file, "mime_type", None) or "файл"
        parts.append(f"[файл: {name}]")
    text = getattr(msg, "raw_text", None) or ""
    if text:
        parts.append(text)
    return " ".join(parts) or "[пустое сообщение]"


def chat_link(chat: Any, msg_id: Optional[int]) -> Optional[str]:
    """Ссылка, по которой владелец откроет чат/сообщение."""
    from telethon.tl.types import Channel, User

    username = getattr(chat, "username", None)
    if isinstance(chat, User):
        return f"https://t.me/{username}" if username else f"tg://user?id={chat.id}"
    if username:
        return f"https://t.me/{username}/{msg_id}" if msg_id else f"https://t.me/{username}"
    if isinstance(chat, Channel):
        return f"https://t.me/c/{chat.id}/{msg_id}" if msg_id else None
    return None


def _ext(name: str) -> str:
    return ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""


def _docx_text(data: bytes) -> str:
    import docx  # python-docx

    document = docx.Document(io.BytesIO(data))
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(c.text for c in row.cells))
    return "\n".join(lines)


def _xlsx_text(data: bytes) -> str:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out: list[str] = []
    for ws in wb.worksheets:
        out.append(f"# Лист: {ws.title}")
        for row in ws.iter_rows(values_only=True):
            if any(v is not None for v in row):
                out.append(" | ".join("" if v is None else str(v) for v in row))
    return "\n".join(out)


def _text_document(name: str, text: str, notes: list[str]) -> dict:
    if len(text) > MAX_TEXT_CHARS:
        notes.append(f"файл «{name}» очень большой — проверены только первые {MAX_TEXT_CHARS} символов")
        text = text[:MAX_TEXT_CHARS]
    return {"type": "document", "title": name, "source": {"type": "text", "media_type": "text/plain", "data": text}}


async def extract_attachments(messages: list[Any], max_file_mb: float) -> tuple[list[dict], list[str]]:
    """Скачивает вложения и превращает их в блоки для Claude.

    Возвращает (блоки контента, заметки о том, что проверить не удалось).
    """
    blocks: list[dict] = []
    notes: list[str] = []
    max_bytes = int(max_file_mb * 1024 * 1024)
    for msg in messages:
        if len(blocks) >= MAX_ATTACHMENTS:
            notes.append(f"вложений больше {MAX_ATTACHMENTS} — проверены только первые {MAX_ATTACHMENTS}")
            break
        file = getattr(msg, "file", None)
        if getattr(msg, "voice", None) or getattr(msg, "video_note", None) or getattr(msg, "video", None):
            notes.append("есть голосовое/видео — автоматически не проверено")
            continue
        if not (getattr(msg, "photo", None) or getattr(msg, "document", None)) or getattr(msg, "sticker", None):
            continue
        name = getattr(file, "name", None) or "фото.jpg"
        mime = (getattr(file, "mime_type", None) or "").lower()
        size = getattr(file, "size", None) or 0
        if size > max_bytes:
            notes.append(f"файл «{name}» больше {max_file_mb:g} МБ — не проверен")
            continue
        try:
            data: bytes = await msg.download_media(file=bytes)
        except Exception as e:  # noqa: BLE001
            notes.append(f"не удалось скачать «{name}»: {e}")
            continue
        ext = _ext(name)
        try:
            if getattr(msg, "photo", None) or mime in IMAGE_TYPES:
                if len(data) > MAX_IMAGE_BYTES:
                    notes.append(f"изображение «{name}» больше 5 МБ — не проверено")
                    continue
                media_type = "image/jpeg" if getattr(msg, "photo", None) else mime
                blocks.append({"type": "image", "source": {
                    "type": "base64", "media_type": media_type, "data": base64.standard_b64encode(data).decode()}})
            elif mime == "application/pdf" or ext == ".pdf":
                blocks.append({"type": "document", "title": name, "source": {
                    "type": "base64", "media_type": "application/pdf",
                    "data": base64.standard_b64encode(data).decode()}})
            elif ext == ".docx":
                blocks.append(_text_document(name, _docx_text(data), notes))
            elif ext in (".xlsx", ".xlsm"):
                blocks.append(_text_document(name, _xlsx_text(data), notes))
            elif ext in TEXT_EXTENSIONS or mime.startswith("text/"):
                blocks.append(_text_document(name, data.decode("utf-8", errors="replace"), notes))
            else:
                notes.append(f"файл «{name}» ({mime or ext or 'неизвестный формат'}) — формат не поддерживается, проверьте сами")
        except Exception as e:  # noqa: BLE001
            notes.append(f"не удалось прочитать «{name}»: {e}")
    return blocks, notes


class Debouncer:
    """Собирает серию сообщений из одного чата и отдаёт её пачкой после паузы.

    Люди часто пишут несколькими сообщениями подряд (файл, подпись, «готово»),
    поэтому обрабатываем их вместе: дешевле и точнее.
    """

    def __init__(self, delay: float, callback: Callable[[Hashable, list], Awaitable[None]], max_wait: float = 180.0):
        self.delay = delay
        self.max_wait = max_wait
        self.callback = callback
        self._items: dict[Hashable, list] = {}
        self._first: dict[Hashable, float] = {}
        self._timers: dict[Hashable, asyncio.Task] = {}

    def add(self, key: Hashable, item: Any) -> None:
        self._items.setdefault(key, []).append(item)
        self._first.setdefault(key, _time.monotonic())
        timer = self._timers.pop(key, None)
        if timer:
            timer.cancel()
        waited = _time.monotonic() - self._first[key]
        delay = 0.0 if waited >= self.max_wait else min(self.delay, self.max_wait - waited)
        self._timers[key] = asyncio.create_task(self._fire(key, delay))

    def drop(self, key: Hashable) -> None:
        timer = self._timers.pop(key, None)
        if timer:
            timer.cancel()
        self._items.pop(key, None)
        self._first.pop(key, None)

    async def _fire(self, key: Hashable, delay: float) -> None:
        try:
            await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        self._timers.pop(key, None)
        self._first.pop(key, None)
        items = self._items.pop(key, [])
        if not items:
            return
        try:
            await self.callback(key, items)
        except Exception:  # noqa: BLE001
            log.exception("Ошибка при обработке сообщений чата %s", key)
