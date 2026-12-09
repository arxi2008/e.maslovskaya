# -*- coding: utf-8 -*-
"""Telegram-бот экспресс-аудита рекламы для Елены Масловской.

Что делает:
  • ведёт диалог с клиентом как живой маркетолог (промпт в agent.py);
  • держит окно памяти 10 сообщений;
  • когда данных достаточно — вызывает инструменты: сохраняет лид и уведомляет Елену;
  • если клиент молчит после 2 сообщений — один раз напоминает о себе;
  • команды админа: /leads, /stats, /reset.
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import sys

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

import storage
from agent import TOOLS, build_system_prompt
from config import (
    ADMIN_ID,
    BOT_TOKEN,
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    LOG_LEVEL,
    MAX_TOOL_ROUNDS,
    MEMORY_WINDOW,
    OWNER_NAME,
    REMINDER_AFTER,
)
from llm import LLMClient, LLMError
from sheets import append_to_csv, append_to_sheet

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s  %(levelname)-7s %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("bot")

dp = Dispatcher()
_session = None
_llm = None


def llm():
    global _llm
    if _llm is None:
        _llm = LLMClient(_session)
    return _llm


# ------------------------------------------------------------------ инструменты

async def run_tool(name, args, ctx):
    """Выполняет инструмент агента. Возвращает текст-результат для модели."""
    if name == "save_lead":
        lead = {
            "chat_id": ctx["chat_id"],
            "username": ctx["username"],
            "full_name": ctx["full_name"],
            "niche": args.get("niche", ""),
            "pain": args.get("pain", ""),
            "budget": args.get("budget", ""),
            "results": args.get("results", ""),
            "site": args.get("site", ""),
            "summary": args.get("summary", ""),
        }
        lead_id = storage.save_lead(ctx["chat_id"], ctx["username"], ctx["full_name"], lead)
        csv_path = append_to_csv(lead)
        ok, info = await append_to_sheet(lead)
        storage.mark_lead_saved(ctx["chat_id"])
        log.info("Лид #%s сохранён (%s)", lead_id, info if ok else "только CSV")
        return json.dumps(
            {
                "status": "saved",
                "lead_id": lead_id,
                "google_sheet": ok,
                "note": info if not ok else "записано в таблицу",
                "csv": csv_path,
            },
            ensure_ascii=False,
        )

    if name == "notify_owner":
        if not ADMIN_ID:
            return json.dumps({"status": "skipped", "reason": "ADMIN_ID не задан"}, ensure_ascii=False)
        site = str(args.get("site") or "").strip()
        text = (
            "🔥 <b>Новый лид на аудит</b>\n\n"
            "<b>Кто:</b> {name} (@{user})\n"
            "<b>Ниша:</b> {niche}\n"
            "<b>Боль:</b> {pain}\n"
            "<b>Бюджет:</b> {budget}".format(
                name=html.escape(ctx["full_name"] or "без имени"),
                user=html.escape(ctx["username"] or str(ctx["chat_id"])),
                niche=html.escape(str(args.get("niche") or "—")),
                pain=html.escape(str(args.get("pain") or "—")),
                budget=html.escape(str(args.get("budget") or "—")),
            )
        )
        if site:
            text += "\n<b>Ссылка:</b> " + html.escape(site)
        try:
            await ctx["bot"].send_message(ADMIN_ID, text)
            return json.dumps({"status": "sent"}, ensure_ascii=False)
        except Exception as exc:  # noqa: BLE001
            log.warning("Не смог уведомить владельца: %s", exc)
            return json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False)

    return json.dumps({"status": "unknown_tool", "name": name}, ensure_ascii=False)


async def ask_agent(chat_id, ctx):
    """Полный цикл: собрать контекст, вызвать модель, выполнить инструменты."""
    messages = [{"role": "system", "content": build_system_prompt()}]
    messages += storage.history(chat_id, MEMORY_WINDOW)

    for round_no in range(MAX_TOOL_ROUNDS):
        message = await llm().chat(messages, tools=TOOLS)
        tool_calls = message.get("tool_calls") or []

        if not tool_calls:
            content = (message.get("content") or "").strip()
            if content:
                return content
            # модель промолчала — пробуем ещё раз с подсказкой
            messages.append({"role": "user", "content": "Ответь клиенту коротко."})
            continue

        messages.append(
            {
                "role": "assistant",
                "content": message.get("content") or "",
                "tool_calls": tool_calls,
            }
        )
        for call in tool_calls:
            fn = call.get("function") or {}
            name = fn.get("name") or ""
            raw = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else (raw or {})
            except json.JSONDecodeError:
                args = {}
            result = await run_tool(name, args, ctx)
            messages.append(
                {"role": "tool", "tool_call_id": call.get("id") or name, "content": result}
            )

    log.warning("Агент не ответил текстом за %s раундов", MAX_TOOL_ROUNDS)
    return "Секунду, уточню пару деталей и вернусь 🙂"


# --------------------------------------------------------------------- хендлеры

WELCOME = (
    "Привет! 👋\n\n"
    "Я " + OWNER_NAME + ", маркетолог и таргетолог. Провожу бесплатный экспресс-аудит рекламы — "
    "посмотрю, где проседает.\n\n"
    "Ответь на несколько вопросов, это займёт минуту."
)


@dp.message(CommandStart())
async def on_start(message: Message):
    storage.reset_silent(message.chat.id)
    storage.add_message(message.chat.id, "assistant", WELCOME)
    await message.answer(WELCOME)
    # сразу первый диагностический вопрос
    first = "Что беспокоит больше всего — дорогие лиды, мало заявок или непонятно, куда уходит бюджет?"
    storage.add_message(message.chat.id, "assistant", first)
    await message.answer(first)


@dp.message(Command("reset"))
async def on_reset(message: Message):
    storage.clear_history(message.chat.id)
    await message.answer("Начнём заново 🙂 Напишите /start")


@dp.message(Command("leads"))
async def on_leads(message: Message):
    if message.from_user and message.from_user.id != ADMIN_ID:
        return
    leads = storage.all_leads()
    if not leads:
        await message.answer("Заявок пока нет.")
        return
    lines = ["<b>Последние заявки:</b>", ""]
    for lead in leads[-10:]:
        lines.append(
            "• {who} — {niche} / {pain} / {budget}".format(
                who=html.escape(lead.get("full_name") or lead.get("username") or "—"),
                niche=html.escape(lead.get("niche") or "—"),
                pain=html.escape(lead.get("pain") or "—"),
                budget=html.escape(lead.get("budget") or "—"),
            )
        )
    await message.answer("\n".join(lines))


@dp.message(Command("stats"))
async def on_stats(message: Message):
    if message.from_user and message.from_user.id != ADMIN_ID:
        return
    leads = storage.all_leads()
    await message.answer(
        "Всего заявок: <b>%s</b>\nМодель: <code>%s</code>\nОкно памяти: %s сообщений"
        % (len(leads), LLM_MODEL, MEMORY_WINDOW)
    )


@dp.message(F.text)
async def on_text(message: Message):
    text = (message.text or "").strip()
    if not text:
        return

    storage.reset_silent(message.chat.id)
    storage.add_message(message.chat.id, "user", text)

    ctx = {
        "bot": message.bot,
        "chat_id": message.chat.id,
        "username": (message.from_user.username if message.from_user else "") or "",
        "full_name": (message.from_user.full_name if message.from_user else "") or "",
    }

    try:
        await message.bot.send_chat_action(message.chat.id, "typing")
        reply = await ask_agent(message.chat.id, ctx)
    except LLMError as exc:
        log.error("LLM: %s", exc)
        reply = "Что-то у меня со связью. Напишите, пожалуйста, ещё раз через минуту."
    except Exception as exc:  # noqa: BLE001
        log.exception("Неожиданная ошибка: %s", exc)
        reply = "Ой, я споткнулась. Повторите сообщение, пожалуйста."

    storage.add_message(message.chat.id, "assistant", reply)
    storage.bump_silent(message.chat.id)
    await message.answer(reply)


# ------------------------------------------------------------------- напоминание

async def reminder_loop(bot: Bot):
    """Раз в минуту: если клиент молчит после REMINDER_AFTER сообщений — напомнить один раз."""
    await asyncio.sleep(15)
    while True:
        try:
            for chat_id in storage.chats_for_reminder(REMINDER_AFTER):
                text = (
                    "Эй, ты тут? 🙂 Если неудобно писать — могу просто задать 3 вопроса, "
                    "ответишь как получится."
                )
                try:
                    await bot.send_message(chat_id, text)
                    storage.add_message(chat_id, "assistant", text)
                    storage.mark_reminded(chat_id)
                    log.info("Напоминание отправлено в %s", chat_id)
                except Exception as exc:  # noqa: BLE001
                    log.warning("Не смог напомнить в %s: %s", chat_id, exc)
        except Exception as exc:  # noqa: BLE001
            log.warning("Ошибка в цикле напоминаний: %s", exc)
        await asyncio.sleep(60)


# ------------------------------------------------------------------------ запуск

async def main():
    global _session

    if not BOT_TOKEN:
        raise SystemExit("Не задан BOT_TOKEN в .env")
    if not LLM_API_KEY:
        log.warning("LLM_API_KEY пуст — бот не сможет отвечать")

    storage.init_db()

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    log.info("Бот запущен: @%s (%s)", me.username, me.full_name)
    log.info("Модель: %s @ %s", LLM_MODEL, LLM_BASE_URL)
    log.info("Владелец для уведомлений: %s", ADMIN_ID or "не задан")

    async with aiohttp.ClientSession() as session:
        _session = session
        task = asyncio.create_task(reminder_loop(bot))
        try:
            await dp.start_polling(bot)
        finally:
            task.cancel()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit) as exc:
        log.info("Остановлено: %s", exc)
