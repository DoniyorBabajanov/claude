"""Запуск ассистента: python main.py"""
import asyncio
import logging

from telethon import TelegramClient

from assistant.app import App
from assistant.brain import Brain
from assistant.config import load_config
from assistant.db import DB


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("telethon").setLevel(logging.WARNING)
    cfg = load_config()
    app = App(
        cfg=cfg,
        db=DB(cfg.db_path),
        brain=Brain(cfg),
        user=TelegramClient(cfg.user_session, cfg.api_id, cfg.api_hash),
        bot=TelegramClient(cfg.bot_session, cfg.api_id, cfg.api_hash),
    )
    asyncio.run(app.run())


if __name__ == "__main__":
    main()
