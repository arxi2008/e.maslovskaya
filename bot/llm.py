# -*- coding: utf-8 -*-
"""Тонкий асинхронный клиент OpenAI-совместимого API (AIAI.BY).

Умеет то, что нужно агенту: обычный ответ и вызов инструментов (tool calling).
"""
from __future__ import annotations

import json
import logging

import aiohttp

from config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_TEMPERATURE,
    LLM_TIMEOUT,
)

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Ошибка обращения к модели."""


class LLMClient:
    def __init__(self, session):
        self._session = session

    async def chat(self, messages, tools=None):
        """Один шаг диалога. Возвращает message из ответа модели."""
        if not LLM_API_KEY:
            raise LLMError("Не задан LLM_API_KEY в .env")

        payload = {
            "model": LLM_MODEL,
            "messages": messages,
            "temperature": LLM_TEMPERATURE,
            "max_tokens": LLM_MAX_TOKENS,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        headers = {
            "Authorization": "Bearer " + LLM_API_KEY,
            "Content-Type": "application/json",
        }

        timeout = aiohttp.ClientTimeout(total=LLM_TIMEOUT)
        try:
            async with self._session.post(
                LLM_BASE_URL + "/chat/completions",
                json=payload,
                headers=headers,
                timeout=timeout,
            ) as response:
                body = await response.text()
                if response.status != 200:
                    raise LLMError("HTTP %s: %s" % (response.status, body[:400]))
                data = json.loads(body)
        except aiohttp.ClientError as exc:
            raise LLMError("Сеть недоступна: %s" % exc) from exc
        except json.JSONDecodeError as exc:
            raise LLMError("Модель вернула не JSON: %s" % exc) from exc

        choices = data.get("choices") or []
        if not choices:
            raise LLMError("Пустой ответ модели: %s" % str(data)[:300])
        return choices[0].get("message") or {}
