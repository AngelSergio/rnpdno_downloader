"""Helpers para construir payloads del viewer desde SQLite.

Este módulo concentra la transformación de filas SQLite -> JSON del visor
para mantener un único flujo de datos (modo live con DB).
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

# Campos de detalle que no conviene enviar al viewer:
# contienen imágenes base64 grandes de plantilla/formato.
DETAIL_EXCLUDE_KEYS = {
    "imagen",
    "imagen_header",
    "imagen_icono",
    "imagen_lista",
    "imagen_tabla",
    "pleca_segob",
}


def sanitize_detail(raw_detail_json: str | None) -> dict[str, Any]:
    """Parsea y limpia el detalle JSON de una ficha.

    Devuelve dict vacío cuando el JSON no existe o es inválido.
    """
    if not raw_detail_json:
        return {}
    try:
        detail = json.loads(raw_detail_json)
    except json.JSONDecodeError:
        return {}
    if not isinstance(detail, dict):
        return {}
    return {k: v for k, v in detail.items() if k not in DETAIL_EXCLUDE_KEYS}


def chunked(items: list[str], size: int) -> list[list[str]]:
    """Parte una lista en bloques del tamaño `size`."""
    if size <= 0:
        raise ValueError("size debe ser > 0")
    return [items[i : i + size] for i in range(0, len(items), size)]


def fetch_images_by_victim(
    con: sqlite3.Connection,
    victim_ids: list[str],
    batch_size: int = 500,
) -> tuple[dict[str, list[dict[str, str]]], int]:
    """Carga imágenes tipo `imagen` y las agrupa por `id_victima_directa`.

    Retorna:
    - dict agrupado por víctima
    - número total de filas de imagen leídas
    """
    images_rows: list[sqlite3.Row] = []
    for batch in chunked(victim_ids, batch_size):
        placeholders = ",".join("?" for _ in batch)
        rows = con.execute(
            f"""
            SELECT
              id_victima_directa,
              image_kind,
              image_class,
              mime_type,
              file_path,
              sha256,
              fecha_extraccion
            FROM images
            WHERE image_kind = 'imagen'
              AND id_victima_directa IN ({placeholders})
            ORDER BY id DESC
            """,
            tuple(batch),
        ).fetchall()
        images_rows.extend(rows)

    grouped: dict[str, list[dict[str, str]]] = {}
    for row in images_rows:
        victim_id = row["id_victima_directa"]
        grouped.setdefault(victim_id, []).append(
            {
                "kind": row["image_kind"],
                "class": row["image_class"],
                "mime_type": row["mime_type"],
                "file_path": row["file_path"],
                "sha256": row["sha256"],
                "fecha_extraccion": row["fecha_extraccion"],
            }
        )
    return grouped, len(images_rows)


def build_viewer_record(
    row: sqlite3.Row,
    images_by_victim: dict[str, list[dict[str, str]]],
) -> dict[str, Any]:
    """Construye el objeto de salida del viewer para una fila de `records`."""
    victim_id = row["id_victima_directa"] or ""
    return {
        "id": row["id"],
        "source_key": row["source_key"],
        "id_victima_directa": row["id_victima_directa"],
        "id_vinculacion": row["id_vinculacion"],
        "id_reporte": row["id_reporte"],
        "dependencia_origen": row["dependencia_origen"],
        "nombre": row["nombre"],
        "primer_apellido": row["primer_apellido"],
        "segundo_apellido": row["segundo_apellido"],
        "fecha_nacimiento": row["fecha_nacimiento"],
        "sexo": row["sexo"],
        "estatus_victima": row["estatus_victima"],
        "estado": row["estado"],
        "municipio": row["municipio"],
        "fecha_hechos": row["fecha_hechos"],
        "fecha_percato": row["fecha_percato"],
        "fecha_captura": row["fecha_captura"],
        "edad_actual": row["edad_actual"],
        "publicar_ficha": row["publicar_ficha"],
        "registro_confidencial": row["registro_confidencial"],
        "detail": sanitize_detail(row["raw_detail_json"]),
        "fecha_extraccion": row["fecha_extraccion"],
        "images": images_by_victim.get(victim_id, []),
    }
