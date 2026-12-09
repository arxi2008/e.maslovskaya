# -*- coding: utf-8 -*-
"""Запись заявок в Google Таблицу.

Авторизация — OAuth клиентом пользователя (client_id + client_secret).
Первый запуск: python google_auth.py — откроется браузер, сохранится google_token.json.
Дальше токен обновляется сам.
"""
from __future__ import annotations

import asyncio
import csv
import logging
from datetime import datetime, timezone

from config import (
    GOOGLE_SCOPES,
    GOOGLE_SHEET_ID,
    GOOGLE_SHEET_TAB,
    GOOGLE_TOKEN,
    LEADS_CSV,
)

log = logging.getLogger(__name__)

HEADERS = ["Дата", "Имя", "Telegram", "Ниша", "Боль", "Бюджет", "Текущие результаты", "Ссылка", "Резюме диалога"]


def _row(lead):
    return [
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        lead.get("full_name") or "",
        ("@" + lead["username"]) if lead.get("username") else str(lead.get("chat_id") or ""),
        lead.get("niche") or "",
        lead.get("pain") or "",
        lead.get("budget") or "",
        lead.get("results") or "",
        lead.get("site") or "",
        lead.get("summary") or "",
    ]


def append_to_csv(lead):
    """Резервная копия на диск — работает всегда, даже без Google."""
    new_file = not LEADS_CSV.exists()
    with LEADS_CSV.open("a", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=";")
        if new_file:
            writer.writerow(HEADERS)
        writer.writerow(_row(lead))
    return str(LEADS_CSV)


def _append_sync(lead):
    """Синхронная запись в таблицу (выполняется в отдельном потоке)."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    if not GOOGLE_SHEET_ID:
        raise RuntimeError("Не задан GOOGLE_SHEET_ID в .env")
    if not GOOGLE_TOKEN.exists():
        raise RuntimeError("Нет google_token.json — запустите: python google_auth.py")

    creds = Credentials.from_authorized_user_file(str(GOOGLE_TOKEN), GOOGLE_SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            GOOGLE_TOKEN.write_text(creds.to_json(), encoding="utf-8")
        else:
            raise RuntimeError("Токен Google недействителен — запустите: python google_auth.py")

    service = build("sheets", "v4", credentials=creds, cache_discovery=False)
    values = service.spreadsheets().values()

    existing = values.get(spreadsheetId=GOOGLE_SHEET_ID, range=GOOGLE_SHEET_TAB + "!A1:I1").execute()
    if not existing.get("values"):
        values.update(
            spreadsheetId=GOOGLE_SHEET_ID,
            range=GOOGLE_SHEET_TAB + "!A1:H1",
            valueInputOption="RAW",
            body={"values": [HEADERS]},
        ).execute()

    values.append(
        spreadsheetId=GOOGLE_SHEET_ID,
        range=GOOGLE_SHEET_TAB + "!A:I",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": [_row(lead)]},
    ).execute()
    return True


async def append_to_sheet(lead):
    """Пишет в Google Таблицу, не блокируя бота. Возвращает (ok, сообщение)."""
    try:
        await asyncio.to_thread(_append_sync, lead)
        return True, "Google Таблица"
    except Exception as exc:  # noqa: BLE001 — причину показываем админу
        log.warning("Google Sheets недоступен: %s", exc)
        return False, str(exc)
