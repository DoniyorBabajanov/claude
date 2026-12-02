"""Первый вход в ваш аккаунт Telegram: python login.py

Спросит номер телефона, код из Telegram и (если включён) пароль двухэтапной проверки.
Создаёт файл сессии data/user.session — храните его в секрете, это доступ к аккаунту.
"""
from telethon.sync import TelegramClient

from assistant.config import load_config

cfg = load_config()
with TelegramClient(cfg.user_session, cfg.api_id, cfg.api_hash) as client:
    me = client.get_me()
    print(f"Готово: вошли как {me.first_name} (id {me.id}). Теперь запустите: python main.py")
