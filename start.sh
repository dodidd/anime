#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if ! python3 -c "import flask, requests, bs4, lxml" >/dev/null 2>&1; then
  echo "Installing dependencies..."
  python3 -m pip install -r requirements.txt
fi
exec python3 app.py "$@"
