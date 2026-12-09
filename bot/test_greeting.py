# -*- coding: utf-8 -*-
"""Проверка нового приветствия и того, что агент не представляется Марией."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import aiohttp

import storage
from agent import build_system_prompt
from config import MEMORY_WINDOW
from llm import LLMClient

CHAT = 999000777


async def main():
    storage.init_db()
    storage.clear_history(CHAT)

    # 1. Приветствие
    import bot as botmod
    print("=== ПРИВЕТСТВИЕ ===")
    print(botmod.WELCOME)
    print()
    assert "Привет! 👋" in botmod.WELCOME, "нет нового приветствия"
    assert "Мария" not in botmod.WELCOME, "осталось имя Мария"
    assert "аудит" in botmod.WELCOME.lower(), "нет слова аудит"
    print("приветствие корректно, Марии нет")

    # 2. Промпт без имени
    prompt = build_system_prompt()
    print()
    print("=== ПРОМПТ ===")
    assert "Тебя зовут" not in prompt, "промпт всё ещё представляет агента"
    assert "Мария" not in prompt, "в промпте осталась Мария"
    print("имя из промпта убрано")

    # 3. Первый ответ агента после приветствия
    print()
    print("=== ПЕРВЫЙ ОТВЕТ АГЕНТА ===")
    storage.add_message(CHAT, "assistant", botmod.WELCOME)
    storage.add_message(CHAT, "user", "привет")
    messages = [{"role": "system", "content": prompt}]
    messages += storage.history(CHAT, MEMORY_WINDOW)
    async with aiohttp.ClientSession() as session:
        client = LLMClient(session)
        msg = await client.chat(messages)
        reply = (msg.get("content") or "").strip()
    print(reply)
    print()
    bad = [w for w in ("Мария", "маркетолог в команде", "Я —", "меня зовут") if w.lower() in reply.lower()]
    print("нежелательные фразы:", bad if bad else "нет")
    print()
    print("ВСЁ ОК")


asyncio.run(main())
