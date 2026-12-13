#!/bin/sh
set -eu
cd "$(dirname "$0")/../agent"
umask 077
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -f agent.json ]; then
  cp example.json agent.json
  echo 'Configura url en agent/agent.json y vuelve a ejecutar este script.'
  exit 0
fi
exec .venv/bin/python main.py
