#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [[ ! -d ".venv" ]]; then
  echo "No existe .venv en $ROOT_DIR"
  echo "Crea el entorno primero:"
  echo "  python3 -m venv .venv"
  echo "  . .venv/bin/activate"
  echo "  pip install -r requirements.txt"
  exit 1
fi

. .venv/bin/activate

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-8000}"

echo "Iniciando viewer (SQLite live) en http://$HOST:$PORT/viewer/index.html"
exec python3 -m src.main serve-viewer --host "$HOST" --port "$PORT"
