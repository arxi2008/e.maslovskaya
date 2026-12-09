# -*- coding: utf-8 -*-
"""Разовая авторизация Google. Запуск: python google_auth.py

Откроет браузер, попросит войти в Google и разрешить доступ к Таблицам.
Рядом появится google_token.json — дальше бот обновляет его сам.
"""
from __future__ import annotations

import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

from config import GOOGLE_CREDENTIALS, GOOGLE_SCOPES, GOOGLE_TOKEN


def main():
    if not GOOGLE_CREDENTIALS.exists():
        print("Нет файла %s" % GOOGLE_CREDENTIALS.name)
        print("Скачайте его: Google Cloud → APIs & Services → Credentials →")
        print("OAuth client ID (Desktop app) → Download JSON.")
        return 1

    flow = InstalledAppFlow.from_client_secrets_file(str(GOOGLE_CREDENTIALS), GOOGLE_SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    GOOGLE_TOKEN.write_text(creds.to_json(), encoding="utf-8")
    print("Готово! Токен сохранён в %s" % GOOGLE_TOKEN.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
