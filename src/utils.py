"""Utilidades transversales (tiempo, hash, JSON y claves de registro)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Timestamp UTC estable para persistencia y trazabilidad."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_hex(value: bytes | str) -> str:
    """Hash SHA256 en formato hexadecimal (acepta bytes o string)."""
    raw = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def json_dumps_sorted(value: Any) -> str:
    """Serializa JSON de forma determinista (clave para hashing consistente)."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def contains_confidential(value: Any) -> bool:
    """Detección uniforme de marcadores 'CONFIDENCIAL'."""
    if value is None:
        return False
    return "CONFIDENCIAL" in str(value).upper()


def build_source_key(record: dict[str, Any]) -> str:
    """Construye una clave única e idempotente por fila de listing.

    Prioriza IDs técnicos cuando están disponibles y no son confidenciales.
    Si no hay identificadores confiables, usa hash del JSON completo.
    """
    id_victima = record.get("IDvictimadirecta")
    id_vinculacion = record.get("IDvinculacion")
    id_reporte = record.get("IDreporte")

    if id_victima and not contains_confidential(id_victima):
        return f"victima:{id_victima}"
    if id_vinculacion and not contains_confidential(id_vinculacion):
        if id_reporte is not None and not contains_confidential(id_reporte):
            return f"vinculacion:{id_vinculacion}:reporte:{id_reporte}"
        return f"vinculacion:{id_vinculacion}"
    return f"listing_hash:{sha256_hex(json_dumps_sorted(record))}"
