# RNPDNO Extractor

Extractor modular para RNPDNO que:

- consume listado paginado,
- consulta detalle por ficha,
- decodifica imágenes base64 a disco,
- guarda listado, detalle e imágenes en SQLite con `upsert`.

## 1) Instalación en Ubuntu

```bash
cd rnpdno-extractor
chmod +x install.sh
./install.sh
```

Instalación manual (si prefieres paso a paso):

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip sqlite3
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python3 -m src.main verify-config
```

## 2) Configuración

```bash
cp .env.example .env
```

Edita `.env`. Para el portal real RNPDNO usa:

- `RNPDNO_USE_ENCRYPTED_ACTIONS=true`
- `RNPDNO_API_BASE_URL=https://apiconsultapublicarnpdno.segob.gob.mx/api`
- `RNPDNO_LISTING_ACTION_NAME=get_info_matriz`
- `RNPDNO_DETAIL_PDF_ACTION_NAME=get_pdf_persona`

Opcionales importantes:

- `RNPDNO_HEADERS_JSON` y `RNPDNO_COOKIES_JSON` (normalmente no necesarios en modo cifrado).
- `RNPDNO_LISTING_STATIC_PARAMS` para filtros/payload del listado.
- `RNPDNO_FILTER_ESTADO`, `RNPDNO_FILTER_MUNICIPIO`, `RNPDNO_FILTER_FOLIO`, `RNPDNO_FILTER_RANGO_FECHA` para filtros del frontend RNPDNO.
- `RNPDNO_DETAIL_PARAM_MAPPING` para mapear parámetros del detalle desde campos del listing.

Modo genérico (sin cifrado):

- `RNPDNO_USE_ENCRYPTED_ACTIONS=false`
- completar `RNPDNO_LISTING_URL`, `RNPDNO_DETAIL_URL`, métodos y payload mode.

## 3) Verificar configuración

```bash
python3 -m src.main verify-config
```

## 4) Ejecutar extracción

```bash
python3 -m src.main extract --max-pages 5
python3 -m src.main extract --page 1 --page-size 20
python3 -m src.main extract --resume
```

## 5) Descubrimiento semiautomático desde HAR (opcional)

Si exportas tráfico del navegador a `.har`, puedes listar candidatos de endpoints:

```bash
python3 -m src.main discover-har --har-path /ruta/trafico.har
```

## 6) Estructura de datos

### Tabla `records`

Incluye campos principales del listado, control de confidencialidad, JSON crudo y hash del detalle.

### Tabla `images`

Guarda vínculo por `id_victima_directa` + `image_kind`, MIME, ruta y hash SHA256.

## 7) Imágenes

Se guardan en:

- `data/images/<IDvictimadirecta>/<image_kind>.<ext>`

El extractor evita reescritura cuando el hash no cambia.

## 8) Pruebas

```bash
pytest
```

## 8.1) Visor HTML/JS (SQLite en vivo)

Levanta servidor con API en vivo contra SQLite:

```bash
python -m src.main serve-viewer --host 0.0.0.0 --port 8000
```

Abre:

- `http://localhost:8000/viewer/index.html`

Endpoints:

- `GET /api/health`
- `GET /api/records` (opcional `?limit=5000`)

El viewer consulta siempre la base de datos actual (no usa JSON estático).

## 9) Notas de operación

- Registros con `CONFIDENCIAL` se marcan como confidenciales y no fuerzan consulta de detalle cuando no hay ID técnico utilizable.
- El estado de paginación para `--resume` se guarda en `extractor_state` dentro de SQLite.
- Logs: consola y archivo en `RNPDNO_LOG_FILE`.
- En modo cifrado RNPDNO, el cliente genera automáticamente los parámetros cifrados observados en HAR para `/api/t`, `/api/p` y `/api/pdf`.

## 10) Transferir DB + imágenes a otro servidor

Crear bundle en el servidor origen:

```bash
cd rnpdno-extractor
./scripts/create_transfer_bundle.sh
```

Salida esperada:

- `data/exports/rnpdno_transfer_bundle_YYYYMMDD_HHMMSS.tar.gz`
- `data/exports/rnpdno_transfer_bundle_YYYYMMDD_HHMMSS.tar.gz.sha256`

En servidor destino:

```bash
tar -xzf rnpdno_transfer_bundle_YYYYMMDD_HHMMSS.tar.gz
cd rnpdno_transfer_bundle
chmod +x merge_bundle_into_project.sh
./merge_bundle_into_project.sh --project-dir /ruta/rnpdno_downloader
```
