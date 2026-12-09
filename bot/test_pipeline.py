# -*- coding: utf-8 -*-
"""Проверка памяти, напоминаний и полного конвейера ask_agent (с мок-ботом)."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import aiohttp

import storage

CHAT = 999000002


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text))
        return True

    async def send_chat_action(self, chat_id, action):
        return True


async def main():
    storage.init_db()
    storage.clear_history(CHAT)

    print("--- 1. Память: окно 10 сообщений ---")
    for i in range(15):
        storage.add_message(CHAT, "user", "сообщение %d" % i)
    hist = storage.history(CHAT, 10)
    print("в истории:", len(hist), "| первое:", hist[0]["content"], "| последнее:", hist[-1]["content"])
    assert len(hist) == 10 and hist[-1]["content"] == "сообщение 14"

    print("\n--- 2. Напоминание после 2 сообщений ---")
    storage.clear_history(CHAT)
    storage.add_message(CHAT, "user", "привет")
    storage.bump_silent(CHAT)
    print("после 1 сообщения бота, к напоминанию:", storage.chats_for_reminder(2))
    storage.bump_silent(CHAT)
    print("после 2 сообщений бота, к напоминанию:", storage.chats_for_reminder(2))
    assert storage.chats_for_reminder(2) == [CHAT]
    storage.mark_reminded(CHAT)
    print("после отправки напоминания:", storage.chats_for_reminder(2), "(повторно не шлём)")
    assert storage.chats_for_reminder(2) == []
    storage.reset_silent(CHAT)
    print("клиент ответил, счётчик:", storage.get_state(CHAT)["silent_msgs"])

    print("\n--- 3. Полный конвейер ask_agent с инструментами ---")
    import bot as botmod
    storage.clear_history(CHAT)
    fake = FakeBot()
    ctx = {"bot": fake, "chat_id": CHAT, "username": "test_barber", "full_name": "Иван Тестов"}

    async with aiohttp.ClientSession() as session:
        botmod._session = session
        botmod._llm = None
        for text in ["привет", "барбершоп, чек 2500", "инста и вк, 40 тыс/мес", "лидов 10, дорого, 800 руб"]:
            storage.add_message(CHAT, "user", text)
            reply = await botmod.ask_agent(CHAT, ctx)
            storage.add_message(CHAT, "assistant", reply)
            print("КЛИЕНТ:", text)
            print("МАРИЯ :", reply[:150])
            print()

    print("--- 4. Что сохранилось ---")
    leads = storage.all_leads()
    print("заявок в базе:", len(leads))
    if leads:
        last = leads[-1]
        print("  ниша:", last["niche"])
        print("  боль:", last["pain"])
        print("  бюджет:", last["budget"])
        print("  результаты:", last["results"])
    print("уведомлений владельцу:", len(fake.sent))
    if fake.sent:
        print("  текст:", fake.sent[0][1].replace("\n", " | ")[:160])
    print("\nВСЁ ОК")


asyncio.run(main())
