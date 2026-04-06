"""Normalizadores de payload de detalle RNPDNO."""

from __future__ import annotations

from typing import Any


def normalize_detail_payload(payload: Any) -> dict[str, Any]:
    """Normaliza múltiples formatos de detalle a un diccionario plano.

    El backend entrega detalle en 3 variantes:
    - lista de pares {key,value}
    - dict con `result.data`
    - dict plano
    """
    if isinstance(payload, list):
        out: dict[str, Any] = {}
        for item in payload:
            if not isinstance(item, dict):
                continue
            key = item.get("key")
            if key is None:
                continue
            out[str(key)] = item.get("value")
        return out

    if isinstance(payload, dict):
        if isinstance(payload.get("result"), dict):
            data = payload["result"].get("data")
            if isinstance(data, list):
                return normalize_detail_payload(data)
            if isinstance(data, dict):
                return data
        return payload

    return {}
