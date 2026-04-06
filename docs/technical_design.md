# Diseño Técnico (v1)

## Objetivo

Extracción incremental de fichas RNPDNO: listado paginado, detalle por registro, imágenes base64 y persistencia en SQLite.

## Arquitectura

- `client/`: llamadas HTTP desacopladas (`listing_client`, `detail_client`, `session`).
- `parsers/`: normalización de respuestas JSON.
- `services/`: orquestación de extracción, imágenes y upserts.
- `db.py`: esquema y operaciones SQLite.
- `main.py`: CLI (`extract`, `verify-config`, `discover-har`).

## Decisiones de diseño

- Endpoints y payloads totalmente parametrizados por `.env`.
- `requests` con reintentos y backoff en capa de sesión.
- `source_key` lógico para evitar duplicados incluso si falta `IDvictimadirecta`.
- `detalle_hash` y `sha256` para detectar cambios.
- Control de estado de paginación (`extractor_state`) para `--resume`.

## Riesgos y mitigación

- Endpoint real puede requerir headers/cookies dinámicos:
  - mitigación: `RNPDNO_HEADERS_JSON`, `RNPDNO_COOKIES_JSON`, `discover-har`.
- Variabilidad de formato de detalle:
  - mitigación: parser tolerante para `list[key/value]` o `dict`.

