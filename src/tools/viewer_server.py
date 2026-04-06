"""Servidor HTTP para viewer web y API `/api/records` en vivo."""

from __future__ import annotations

import json
import sqlite3
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from src.tools.viewer_payload import build_viewer_record, fetch_images_by_victim


def build_records_payload(db_path: Path, limit: int | None = None) -> dict[str, Any]:
    """Construye payload JSON del viewer desde SQLite."""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    sql = """
        SELECT
          id,
          source_key,
          id_victima_directa,
          id_vinculacion,
          id_reporte,
          dependencia_origen,
          nombre,
          primer_apellido,
          segundo_apellido,
          fecha_nacimiento,
          sexo,
          estatus_victima,
          estado,
          municipio,
          fecha_hechos,
          fecha_percato,
          fecha_captura,
          edad_actual,
          publicar_ficha,
          registro_confidencial,
          raw_detail_json,
          fecha_extraccion
        FROM records
        ORDER BY id DESC
    """
    params: tuple[Any, ...] = ()
    if limit is not None and limit > 0:
        sql += " LIMIT ?"
        params = (limit,)

    records_rows = con.execute(sql, params).fetchall()
    victim_ids = [r["id_victima_directa"] for r in records_rows if r["id_victima_directa"]]

    images_by_victim, images_rows_count = fetch_images_by_victim(con, victim_ids)
    records_out = [build_viewer_record(row, images_by_victim) for row in records_rows]

    total_records = con.execute("SELECT COUNT(*) AS c FROM records").fetchone()["c"]
    total_images = con.execute("SELECT COUNT(*) AS c FROM images WHERE image_kind='imagen'").fetchone()["c"]
    con.close()

    return {
        "meta": {
            "records_returned": len(records_out),
            "records_total_db": total_records,
            "images_total_db": total_images,
            "images_attached_to_response": images_rows_count,
            "limit": limit or 0,
        },
        "records": records_out,
    }


class ViewerRequestHandler(SimpleHTTPRequestHandler):
    """Handler HTTP con endpoints API + estáticos del proyecto."""
    db_path: Path | None = None

    def do_GET(self) -> None:  # noqa: N802
        """Despacha rutas API conocidas y delega estáticos al handler base."""
        parsed = urlparse(self.path)

        if parsed.path == "/api/health":
            self._send_json({"ok": True})
            return

        if parsed.path == "/api/records":
            if not self.db_path:
                self._send_json({"error": "db_path no configurado en servidor"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            qs = parse_qs(parsed.query)
            limit_raw = qs.get("limit", ["0"])[0]
            try:
                limit = int(limit_raw)
            except ValueError:
                limit = 0
            payload = build_records_payload(self.db_path, limit=limit or None)
            self._send_json(payload)
            return

        super().do_GET()

    def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        """Envía respuesta JSON UTF-8 con status HTTP configurable."""
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run_viewer_server(host: str, port: int, base_dir: Path, db_path: Path) -> None:
    """Arranca server multihilo para viewer + API live."""
    class ConfiguredViewerHandler(ViewerRequestHandler):
        pass

    ConfiguredViewerHandler.db_path = db_path
    handler = partial(ConfiguredViewerHandler, directory=str(base_dir))
    server = ThreadingHTTPServer((host, port), handler)
    print(f"Viewer API activo en http://{host}:{port}/viewer/index.html")
    print(f"API records: http://{host}:{port}/api/records")
    server.serve_forever()
