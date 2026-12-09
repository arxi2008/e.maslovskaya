# -*- coding: utf-8 -*-
"""Вход в Google. Ссылка пишется в /tmp/google_auth_url.txt, прогресс — в /tmp/google_auth.log.

Скрипт сам ловит ответ на http://localhost:8765/ и сохраняет google_token.json.
Важно: не открывать этот порт вручную — иначе сбивается state.
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from google_auth_oauthlib.flow import InstalledAppFlow

from config import GOOGLE_CREDENTIALS, GOOGLE_SCOPES, GOOGLE_TOKEN

PORT = 8765
LOG = Path("/tmp/google_auth.log")


def log(msg):
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(str(msg) + "\n")


flow = InstalledAppFlow.from_client_secrets_file(
    str(GOOGLE_CREDENTIALS),
    GOOGLE_SCOPES,
    redirect_uri="http://localhost:%d/" % PORT,
)
url, _ = flow.authorization_url(access_type="offline", prompt="consent")
Path("/tmp/google_auth_url.txt").write_text(url, encoding="utf-8")
log("ССЫЛКА ГОТОВА")
log(url)

try:
    creds = flow.run_local_server(
        port=PORT,
        authorization_prompt_message="",
        success_message="Готово! Можно закрыть вкладку и вернуться в чат.",
        open_browser=False,
    )
    GOOGLE_TOKEN.write_text(creds.to_json(), encoding="utf-8")
    log("ТОКЕН СОХРАНЁН: %s" % GOOGLE_TOKEN)
except Exception as exc:  # noqa: BLE001
    log("ОШИБКА: %s" % exc)
    log(traceback.format_exc())
    sys.exit(1)
