# -*- coding: utf-8 -*-
"""Настройки бота-аудитора. Читаются из .env рядом с файлом."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _get(name, default=""):
    return (os.getenv(name) or default).strip()


def _int(name, default):
    try:
        return int(_get(name, str(default)))
    except ValueError:
        return default


def _float(name, default):
    try:
        return float(_get(name, str(default)))
    except ValueError:
        return default


# --- Telegram ---
BOT_TOKEN = _get("BOT_TOKEN")
ADMIN_ID = _int("ADMIN_ID", 0)

# --- LLM (OpenAI-совместимый API, например AIAI.BY) ---
LLM_BASE_URL = _get("LLM_BASE_URL", "https://api.aiai.by/v1").rstrip("/")
LLM_API_KEY = _get("LLM_API_KEY")
LLM_MODEL = _get("LLM_MODEL", "deepseek-v4.1-flash")
LLM_TEMPERATURE = _float("LLM_TEMPERATURE", 0.6)
LLM_MAX_TOKENS = _int("LLM_MAX_TOKENS", 800)
LLM_TIMEOUT = _int("LLM_TIMEOUT", 60)

# --- Память и поведение ---
MEMORY_WINDOW = _int("MEMORY_WINDOW", 10)      # Window Buffer Memory: 10 сообщений
REMINDER_AFTER = _int("REMINDER_AFTER", 2)     # напомнить после 2 сообщений без ответа
MAX_TOOL_ROUNDS = _int("MAX_TOOL_ROUNDS", 4)   # защита от зацикливания агента

# --- Персоны ---
AGENT_NAME = _get("AGENT_NAME", "Мария")       # как агент представляется
OWNER_NAME = _get("OWNER_NAME", "Елена")       # кому передаёт лиды

# --- Хранение ---
DB_PATH = BASE_DIR / _get("DB_PATH", "bot.sqlite3")
LEADS_CSV = BASE_DIR / _get("LEADS_CSV", "leads.csv")

# --- Google Sheets ---
GOOGLE_CREDENTIALS = BASE_DIR / _get("GOOGLE_CREDENTIALS", "google_credentials.json")
GOOGLE_TOKEN = BASE_DIR / _get("GOOGLE_TOKEN", "google_token.json")
GOOGLE_SHEET_ID = _get("GOOGLE_SHEET_ID")
GOOGLE_SHEET_TAB = _get("GOOGLE_SHEET_TAB", "Лиды")
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

# --- Прочее ---
LOG_LEVEL = _get("LOG_LEVEL", "INFO")
