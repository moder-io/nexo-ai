#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
mkdir -p backups
file=backups/nexo-$(date -u +%Y%m%dT%H%M%SZ).dump
trap 'rm -f "$file.part"' EXIT
docker compose exec -T db pg_dump -Fc -U nexo nexo > "$file.part"
docker compose exec -T db pg_restore -l < "$file.part" >/dev/null
mv "$file.part" "$file"
echo "$file"
