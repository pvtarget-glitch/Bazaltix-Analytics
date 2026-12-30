#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
if [ ! -e .env ]; then
  password=$(openssl rand -hex 16)
  (set -C; printf 'ADMIN_PASSWORD=%s\n' "$password" > .env)
  printf 'Пароль администратора (сохранён в .env)  %s\n' "$password"
fi
set -- -f compose.yaml
docker compose "$@" up -d --build
echo "Bazaltix Analytics · аналитика сайтов"
docker compose "$@" port analytics 8130
