# -*- coding: utf-8 -*-
"""Прогон диалога с агентом без Telegram — проверяем логику и вызов инструментов."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import aiohttp

import storage
from agent import TOOLS, build_system_prompt
from config import MEMORY_WINDOW
from llm import LLMClient

CHAT_ID = 999000001


async def main():
    storage.init_db()
    storage.clear_history(CHAT_ID)

    script = [
        "привет",
        "барбершоп, средний чек 2500",
        "инстаграм и вк, бюджет 40 тысяч в месяц",
        "лидов мало, штук 10, лид выходит рублей 800",
    ]

    async with aiohttp.ClientSession() as session:
        client = LLMClient(session)
        for user_text in script:
            storage.add_message(CHAT_ID, "user", user_text)
            messages = [{"role": "system", "content": build_system_prompt()}]
            messages += storage.history(CHAT_ID, MEMORY_WINDOW)

            print("\n" + "=" * 70)
            print("КЛИЕНТ:", user_text)

            for _ in range(4):
                msg = await client.chat(messages, tools=TOOLS)
                calls = msg.get("tool_calls") or []
                if not calls:
                    reply = (msg.get("content") or "").strip()
                    print("МАРИЯ:", reply)
                    storage.add_message(CHAT_ID, "assistant", reply)
                    break
                messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls})
                for c in calls:
                    fn = c.get("function") or {}
                    print("  [ИНСТРУМЕНТ]", fn.get("name"), fn.get("arguments"))
                    messages.append({"role": "tool", "tool_call_id": c.get("id"), "content": json.dumps({"status": "saved"})})

    print("\n" + "=" * 70)
    print("Сообщений в памяти:", len(storage.history(CHAT_ID, 50)))


asyncio.run(main())
