"""Normalizadores y reglas de listado RNPDNO."""

from __future__ import annotations

from typing import Any

from src.utils import contains_confidential


def extract_records_from_listing(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extrae filas del listado tolerando respuestas parciales/inesperadas."""
    try:
        data = payload["result"]["data"]["data"]
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
    except (KeyError, TypeError):
        pass
    return []


def is_confidential_record(record: dict[str, Any]) -> bool:
    """Marca registro como confidencial si cualquier identificador viene anonimizado."""
    keys = [
        "IDvictimadirecta",
        "IDvinculacion",
        "nombre",
        "primerapellido",
        "segundoapellido",
    ]
    for key in keys:
        if contains_confidential(record.get(key)):
            return True
    return False
