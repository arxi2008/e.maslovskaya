# -*- coding: utf-8 -*-
"""Быстрая проверка окружения: python check.py"""
from __future__ import annotations

import asyncio
import sys

import aiohttp

from config import (
    ADMIN_ID,
    AGENT_NAME,
    BOT_TOKEN,
    GOOGLE_SHEET_ID,
    GOOGLE_TOKEN,
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    OWNER_NAME,
)
from llm import LLMClient


async def main():
    ok = True

    print("1. Telegram-токен ... ", end="")
    async with aiohttp.ClientSession() as s:
        async with s.get("https://api.telegram.org/bot%s/getMe" % BOT_TOKEN) as r:
            data = await r.json()
    if data.get("ok"):
        me = data["result"]
        print("ок — @%s (%s)" % (me["username"], me["first_name"]))
    else:
        print("ОШИБКА:", data.get("description"))
        ok = False

    print("2. Владелец (ADMIN_ID) ... ", end="")
    print("ок — %s" % ADMIN_ID if ADMIN_ID else "НЕ ЗАДАН (уведомления не уйдут)")

    print("3. ИИ-модель ... ", end="")
    try:
        async with aiohttp.ClientSession() as s:
            client = LLMClient(s)
            msg = await client.chat([{"role": "user", "content": "Ответь одним словом: ок"}])
        print("ок — %s ответила" % LLM_MODEL)
    except Exception as exc:  # noqa: BLE001
        print("ОШИБКА:", exc)
        ok = False

    print("4. Google Таблица ... ", end="")
    if not GOOGLE_SHEET_ID:
        print("не настроена (лиды пойдут в leads.csv)")
    elif not GOOGLE_TOKEN.exists():
        print("нет google_token.json — запустите: python google_auth.py")
    else:
        print("ок — ID %s" % GOOGLE_SHEET_ID)

    print()
    print("Персона: %s → передаёт лиды %s" % (AGENT_NAME, OWNER_NAME))
    print("Итог:", "всё готово" if ok else "есть проблемы, см. выше")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
