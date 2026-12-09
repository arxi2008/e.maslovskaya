#!/bin/bash
# Запуск бота «Мария» двойным кликом.
cd "$(dirname "$0")" || exit 1

if [ ! -d ".venv" ]; then
  echo "Создаю окружение и ставлю зависимости..."
  python3 -m venv .venv || exit 1
  .venv/bin/pip install --quiet -r requirements.txt || exit 1
fi

echo "Проверяю настройки..."
.venv/bin/python check.py

echo
echo "Запускаю бота. Остановить — Ctrl+C."
.venv/bin/python bot.py
