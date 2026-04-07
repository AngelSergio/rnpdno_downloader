#!/usr/bin/env bash
set -euo pipefail

# Desarrollado y propiedad de Aerogott Tech (r).
# Crea un paquete .tar.gz con DB + imágenes + script de fusión para otro servidor.

usage() {
  cat <<'EOF'
Uso:
  ./scripts/create_transfer_bundle.sh

Opcionales:
  --project-dir /ruta/proyecto
  --output-dir /ruta/salida
  --without-images
  --keep-workdir
  --help
EOF
}

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR=""
INCLUDE_IMAGES=1
KEEP_WORKDIR=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-dir)
      PROJECT_DIR="${2:-}"
      shift 2
      ;;
    --output-dir)
      OUTPUT_DIR="${2:-}"
      shift 2
      ;;
    --without-images)
      INCLUDE_IMAGES=0
      shift
      ;;
    --keep-workdir)
      KEEP_WORKDIR=1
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

PROJECT_DIR="$(cd "${PROJECT_DIR}" && pwd)"
OUTPUT_DIR="${OUTPUT_DIR:-${PROJECT_DIR}/data/exports}"

SOURCE_DB="${PROJECT_DIR}/data/sqlite/rnpdno.db"
SOURCE_IMAGES="${PROJECT_DIR}/data/images"
MERGE_SCRIPT="${PROJECT_DIR}/scripts/merge_bundle_into_project.sh"

if [[ ! -f "${SOURCE_DB}" ]]; then
  echo "[ERROR] No existe DB fuente: ${SOURCE_DB}"
  exit 1
fi

if [[ ! -f "${MERGE_SCRIPT}" ]]; then
  echo "[ERROR] No existe script de merge: ${MERGE_SCRIPT}"
  exit 1
fi

mkdir -p "${OUTPUT_DIR}"

STAMP="$(date +%Y%m%d_%H%M%S)"
WORKDIR="${OUTPUT_DIR}/bundle_work_${STAMP}"
BUNDLE_DIR="${WORKDIR}/rnpdno_transfer_bundle"

mkdir -p "${BUNDLE_DIR}/payload/sqlite" "${BUNDLE_DIR}/payload/images"

cp "${SOURCE_DB}" "${BUNDLE_DIR}/payload/sqlite/rnpdno_source.db"
cp "${MERGE_SCRIPT}" "${BUNDLE_DIR}/merge_bundle_into_project.sh"
chmod +x "${BUNDLE_DIR}/merge_bundle_into_project.sh"

if [[ "${INCLUDE_IMAGES}" -eq 1 ]]; then
  if [[ -d "${SOURCE_IMAGES}" ]]; then
    if command -v rsync >/dev/null 2>&1; then
      rsync -a "${SOURCE_IMAGES}/" "${BUNDLE_DIR}/payload/images/"
    else
      cp -a "${SOURCE_IMAGES}/." "${BUNDLE_DIR}/payload/images/"
    fi
  fi
fi

sqlite3 "${SOURCE_DB}" "SELECT COUNT(*) AS total_records FROM records;" > "${BUNDLE_DIR}/records_count.txt"
sqlite3 "${SOURCE_DB}" "SELECT COUNT(*) AS total_images FROM images;" > "${BUNDLE_DIR}/images_count.txt"

cat > "${BUNDLE_DIR}/README_TRANSFER.txt" <<'EOF'
Bundle de transferencia RNPDNO.

Contenido:
- payload/sqlite/rnpdno_source.db
- payload/images/
- merge_bundle_into_project.sh

Uso en servidor destino:
1) Extraer el bundle.
2) Ejecutar:
   chmod +x merge_bundle_into_project.sh
   ./merge_bundle_into_project.sh --project-dir /ruta/rnpdno_downloader
EOF

(
  cd "${WORKDIR}"
  tar -czf "${OUTPUT_DIR}/rnpdno_transfer_bundle_${STAMP}.tar.gz" "rnpdno_transfer_bundle"
)

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "${OUTPUT_DIR}/rnpdno_transfer_bundle_${STAMP}.tar.gz" > "${OUTPUT_DIR}/rnpdno_transfer_bundle_${STAMP}.tar.gz.sha256"
fi

if [[ "${KEEP_WORKDIR}" -eq 0 ]]; then
  rm -rf "${WORKDIR}"
fi

echo "[OK] Bundle creado:"
echo "  ${OUTPUT_DIR}/rnpdno_transfer_bundle_${STAMP}.tar.gz"
if [[ -f "${OUTPUT_DIR}/rnpdno_transfer_bundle_${STAMP}.tar.gz.sha256" ]]; then
  echo "  ${OUTPUT_DIR}/rnpdno_transfer_bundle_${STAMP}.tar.gz.sha256"
fi
