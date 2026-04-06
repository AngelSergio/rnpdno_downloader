"""Inspección simple de HAR para descubrir endpoints candidatos."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def discover_from_har(har_path: Path) -> str:
    """Resume requests exitosos relacionados con consulta pública RNPDNO."""
    payload = json.loads(har_path.read_text(encoding="utf-8"))
    entries = payload.get("log", {}).get("entries", [])

    candidates: list[dict[str, Any]] = []
    for entry in entries:
        request = entry.get("request", {})
        response = entry.get("response", {})
        url = request.get("url")
        method = request.get("method")
        status = response.get("status")
        if not isinstance(url, str):
            continue
        if "consultapublicarnpdno" not in url.lower():
            continue
        if status and int(status) >= 400:
            continue
        candidates.append(
            {
                "url": url,
                "method": method,
                "status": status,
            }
        )

    summary = {"total_candidates": len(candidates), "candidates": candidates[:30]}
    return json.dumps(summary, ensure_ascii=False, indent=2)
