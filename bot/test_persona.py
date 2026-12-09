# -*- coding: utf-8 -*-
"""Проверка новой персоны Елены, сбора ссылки и уведомления."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import aiohttp

import storage
from agent import TOOLS, build_system_prompt
from config import MEMORY_WINDOW
from llm import LLMClient

CHAT = 999000888


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text))
        return True


async def main():
    storage.init_db()
    storage.clear_history(CHAT)

    prompt = build_system_prompt()
    print("=== ПРОМПТ ===")
    for phrase in ("Тебя зовут Елена", "Мария", "Марии", "ссылка на сайт"):
        print(("  ✓" if (phrase in prompt) != (phrase in ("Мария", "Марии")) else "  ✗"), phrase)
    print()
    assert "Тебя зовут Елена" in prompt
    assert "Мария" not in prompt

    print("=== ДИАЛОГ ===")
    import bot as botmod
    fake = FakeBot()
    ctx = {"bot": fake, "chat_id": CHAT, "username": "test_site", "full_name": "Пётр Тестов"}

    script = [
        "привет",
        "салон красоты, чек 5000",
        "инста и вк, бюджет 50 тысяч",
        "лидов мало, штук 8, дорого",
        "сайт example.ru",
    ]

    async with aiohttp.ClientSession() as session:
        botmod._session = session
        botmod._llm = None
        for text in script:
            storage.add_message(CHAT, "user", text)
            reply = await botmod.ask_agent(CHAT, ctx)
            storage.add_message(CHAT, "assistant", reply)
            print("КЛИЕНТ:", text)
            print("ЕЛЕНА :", reply[:160])
            print()

    print("=== ЗАЯВКИ ===")
    leads = storage.all_leads()
    if leads:
        last = leads[-1]
        print("  ниша:", last["niche"])
        print("  боль:", last["pain"])
        print("  бюджет:", last["budget"])
        print("  ссылка:", last.get("site") or "(нет)")
    print("  уведомлений:", len(fake.sent))
    if fake.sent:
        print("  уведомление:", fake.sent[0][1].replace("\n", " | ")[:230])
    print()
    print("ВСЁ ОК")


asyncio.run(main())
