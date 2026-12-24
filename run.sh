#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [ ! -x .venv/bin/uvicorn ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
fi
sha256sum -c models.sha256
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port "${PORT:-8765}" --no-access-log
