#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
if [ ! -e .env ]; then
  sed -e "s/^POSTGRES_PASSWORD=$/POSTGRES_PASSWORD=$(openssl rand -hex 32)/" \
      -e "s/^SETUP_TOKEN=$/SETUP_TOKEN=$(openssl rand -hex 24)/" \
      -e "s/^MASTER_KEY=$/MASTER_KEY=$(openssl rand -base64 32 | tr '+/' '_-')/" .env.example > .env
fi
docker compose up -d --build
echo 'Abre http://localhost:8080 y usa el código inicial guardado en .env (SETUP_TOKEN).'
