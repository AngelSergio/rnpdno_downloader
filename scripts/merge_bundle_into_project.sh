#!/usr/bin/env bash
set -euo pipefail

# Desarrollado y propiedad de Aerogott Tech (r).
# Mezcla un bundle de transferencia (SQLite + imágenes) dentro de un proyecto destino.

usage() {
  cat <<'EOF'
Uso:
  ./merge_bundle_into_project.sh --project-dir /ruta/rnpdno_downloader

Opcionales:
  --source-db /ruta/rnpdno_source.db
  --source-images /ruta/images
  --no-images        (no copiar imágenes)
  --help
EOF
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR=""
SOURCE_DB="${SCRIPT_DIR}/payload/sqlite/rnpdno_source.db"
SOURCE_IMAGES="${SCRIPT_DIR}/payload/images"
COPY_IMAGES=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-dir)
      PROJECT_DIR="${2:-}"
      shift 2
      ;;
    --source-db)
      SOURCE_DB="${2:-}"
      shift 2
      ;;
    --source-images)
      SOURCE_IMAGES="${2:-}"
      shift 2
      ;;
    --no-images)
      COPY_IMAGES=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "[ERROR] Opción no reconocida: $1"
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${PROJECT_DIR}" ]]; then
  echo "[ERROR] Falta --project-dir"
  usage
  exit 1
fi

if [[ ! -f "${SOURCE_DB}" ]]; then
  echo "[ERROR] No existe SOURCE_DB: ${SOURCE_DB}"
  exit 1
fi

if ! command -v sqlite3 >/dev/null 2>&1; then
  echo "[ERROR] sqlite3 no está instalado."
  exit 1
fi

PROJECT_DIR="$(cd "${PROJECT_DIR}" && pwd)"
DEST_DB="${PROJECT_DIR}/data/sqlite/rnpdno.db"
DEST_IMAGES="${PROJECT_DIR}/data/images"

mkdir -p "${PROJECT_DIR}/data/sqlite" "${DEST_IMAGES}"

if [[ ! -f "${DEST_DB}" ]]; then
  echo "[INFO] No existe DB destino. Se copiará DB fuente completa."
  cp "${SOURCE_DB}" "${DEST_DB}"
else
  BACKUP_DB="${DEST_DB}.bak.$(date +%Y%m%d_%H%M%S)"
  cp "${DEST_DB}" "${BACKUP_DB}"
  echo "[INFO] Backup DB: ${BACKUP_DB}"

  BEFORE_RECORDS="$(sqlite3 "${DEST_DB}" "SELECT COUNT(*) FROM records;")"
  BEFORE_IMAGES="$(sqlite3 "${DEST_DB}" "SELECT COUNT(*) FROM images;")"

  sqlite3 "${DEST_DB}" <<SQL
ATTACH '${SOURCE_DB}' AS src;
BEGIN;
INSERT OR IGNORE INTO records (
  source_key, id_victima_directa, id_vinculacion, id_reporte, dependencia_origen,
  nombre, primer_apellido, segundo_apellido, fecha_nacimiento, sexo,
  fecha_hechos, fecha_percato, estatus_victima, estado, municipio,
  fecha_captura, edad_actual, publicar_ficha, registro_confidencial,
  raw_listing_json, raw_detail_json, detalle_hash, fecha_extraccion, fecha_actualizacion
)
SELECT
  source_key, id_victima_directa, id_vinculacion, id_reporte, dependencia_origen,
  nombre, primer_apellido, segundo_apellido, fecha_nacimiento, sexo,
  fecha_hechos, fecha_percato, estatus_victima, estado, municipio,
  fecha_captura, edad_actual, publicar_ficha, registro_confidencial,
  raw_listing_json, raw_detail_json, detalle_hash, fecha_extraccion, fecha_actualizacion
FROM src.records;

INSERT OR IGNORE INTO images (
  id_victima_directa, image_kind, image_class, mime_type, file_path, sha256, fecha_extraccion
)
SELECT
  id_victima_directa,
  image_kind,
  COALESCE(image_class, 'person'),
  mime_type,
  file_path,
  sha256,
  fecha_extraccion
FROM src.images;

INSERT INTO extractor_state(state_key, state_value)
SELECT state_key, state_value
FROM src.extractor_state
WHERE state_key != 'last_processed_page'
  AND state_key NOT IN (SELECT state_key FROM extractor_state);

INSERT INTO extractor_state(state_key, state_value)
VALUES(
  'last_processed_page',
  CAST(
    MAX(
      COALESCE((SELECT CAST(state_value AS INTEGER) FROM extractor_state WHERE state_key = 'last_processed_page'), 0),
      COALESCE((SELECT CAST(state_value AS INTEGER) FROM src.extractor_state WHERE state_key = 'last_processed_page'), 0)
    ) AS TEXT
  )
)
ON CONFLICT(state_key) DO UPDATE SET state_value = excluded.state_value;
COMMIT;
DETACH src;
SQL

  AFTER_RECORDS="$(sqlite3 "${DEST_DB}" "SELECT COUNT(*) FROM records;")"
  AFTER_IMAGES="$(sqlite3 "${DEST_DB}" "SELECT COUNT(*) FROM images;")"

  echo "[OK] Records: ${BEFORE_RECORDS} -> ${AFTER_RECORDS}"
  echo "[OK] Images:  ${BEFORE_IMAGES} -> ${AFTER_IMAGES}"
fi

if [[ "${COPY_IMAGES}" -eq 1 ]]; then
  if [[ -d "${SOURCE_IMAGES}" ]]; then
    if command -v rsync >/dev/null 2>&1; then
      rsync -a --ignore-existing "${SOURCE_IMAGES}/" "${DEST_IMAGES}/"
    else
      cp -an "${SOURCE_IMAGES}/." "${DEST_IMAGES}/"
    fi
    echo "[OK] Imágenes copiadas a ${DEST_IMAGES}"
  else
    echo "[WARN] SOURCE_IMAGES no existe, se omite copia: ${SOURCE_IMAGES}"
  fi
fi

echo "[OK] Fusión completada en ${PROJECT_DIR}"
