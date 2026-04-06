#!/usr/bin/env bash
set -euo pipefail

# Desarrollado y propiedad de Aerogott Tech (r).
# Instalador reproducible para Ubuntu/Debian.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$ROOT_DIR/.venv"
ENV_FILE="$ROOT_DIR/.env"
ENV_EXAMPLE="$ROOT_DIR/.env.example"

APT_BIN="$(command -v apt-get || true)"
SUDO_BIN="$(command -v sudo || true)"

run_apt() {
  if [[ -z "$APT_BIN" ]]; then
    echo "[WARN] apt-get no disponible. Instala manualmente: python3 python3-venv python3-pip sqlite3"
    return 0
  fi

  if [[ "$(id -u)" -eq 0 ]]; then
    "$APT_BIN" update
    "$APT_BIN" install -y python3 python3-venv python3-pip sqlite3
    return 0
  fi

  if [[ -n "$SUDO_BIN" ]]; then
    "$SUDO_BIN" "$APT_BIN" update
    "$SUDO_BIN" "$APT_BIN" install -y python3 python3-venv python3-pip sqlite3
    return 0
  fi

  echo "[WARN] Sin permisos root/sudo para instalar paquetes del sistema."
  echo "[WARN] Instala manualmente: python3 python3-venv python3-pip sqlite3"
}

ensure_python() {
  if ! command -v python3 >/dev/null 2>&1; then
    echo "[ERROR] python3 no está instalado o no está en PATH."
    exit 1
  fi
}

create_venv() {
  if [[ ! -d "$VENV_DIR" ]]; then
    echo "[INFO] Creando entorno virtual en $VENV_DIR"
    python3 -m venv "$VENV_DIR"
  else
    echo "[INFO] Entorno virtual existente: $VENV_DIR"
  fi
}

install_python_deps() {
  echo "[INFO] Instalando dependencias Python"
  "$VENV_DIR/bin/python3" -m pip install --upgrade pip
  "$VENV_DIR/bin/pip" install -r "$ROOT_DIR/requirements.txt"
}

ensure_env_file() {
  if [[ -f "$ENV_FILE" ]]; then
    echo "[INFO] Archivo .env ya existe"
    return 0
  fi
  if [[ -f "$ENV_EXAMPLE" ]]; then
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    echo "[INFO] .env creado desde .env.example"
    return 0
  fi
  echo "[WARN] No existe .env ni .env.example"
}

ensure_dirs() {
  mkdir -p "$ROOT_DIR/data/sqlite" "$ROOT_DIR/data/images" "$ROOT_DIR/data/logs" "$ROOT_DIR/data/exports"
}

verify_cli() {
  echo "[INFO] Verificando CLI"
  "$VENV_DIR/bin/python3" -m src.main -h >/dev/null
  echo "[INFO] Verificando configuración"
  "$VENV_DIR/bin/python3" -m src.main verify-config
}

echo "[INFO] Instalación RNPDNO Extractor en: $ROOT_DIR"
run_apt
ensure_python
create_venv
install_python_deps
ensure_env_file
ensure_dirs
verify_cli

cat <<'EOF'
[OK] Instalación finalizada.

Siguientes comandos:
  cd /ruta/rnpdno-extractor
  . .venv/bin/activate
  python3 -m src.main extract --resume
  ./start.sh
EOF
