#!/bin/bash
# Запуск сайта двойным кликом: http://localhost:3000
cd "$(dirname "$0")" || exit 1
echo "Сайт: http://localhost:3000"
node server.js
