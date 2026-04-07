"""Servidor HTTP para viewer web y API `/api/records` en vivo."""

from __future__ import annotations

import io
import json
import sqlite3
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from openpyxl import Workbook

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


def build_records_xlsx(db_path: Path, source_keys: list[str]) -> tuple[bytes, str]:
    """Genera un XLSX con todas las columnas de `records` para las fichas filtradas."""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    columns = [
        row["name"]
        for row in con.execute("PRAGMA table_info(records)").fetchall()
    ]

    if source_keys:
        placeholders = ",".join("?" for _ in source_keys)
        rows = con.execute(
            f"SELECT * FROM records WHERE source_key IN ({placeholders})",
            tuple(source_keys),
        ).fetchall()
        order_map = {source_key: index for index, source_key in enumerate(source_keys)}
        ordered_rows = sorted(rows, key=lambda row: order_map.get(row["source_key"], len(order_map)))
    else:
        ordered_rows = con.execute("SELECT * FROM records ORDER BY id DESC").fetchall()

    wb = Workbook(write_only=True)
    ws = wb.create_sheet("records")
    ws.append(columns)
    for row in ordered_rows:
        ws.append([row[column] for column in columns])

    stream = io.BytesIO()
    wb.save(stream)
    con.close()

    return stream.getvalue(), "rnpdno_records_filtered.xlsx"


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

    def do_POST(self) -> None:  # noqa: N802
        """Acepta exportaciones que necesitan payload JSON desde el viewer."""
        parsed = urlparse(self.path)
        if parsed.path != "/api/export/records.xlsx":
            self.send_error(HTTPStatus.NOT_FOUND, "Ruta no encontrada")
            return

        if not self.db_path:
            self._send_json({"error": "db_path no configurado en servidor"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        length = int(self.headers.get("Content-Length", "0") or "0")
        raw_body = self.rfile.read(length) if length > 0 else b"{}"

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"error": "JSON inválido"}, status=HTTPStatus.BAD_REQUEST)
            return

        source_keys = payload.get("source_keys", [])
        if not isinstance(source_keys, list) or any(not isinstance(item, str) for item in source_keys):
            self._send_json({"error": "source_keys debe ser lista de strings"}, status=HTTPStatus.BAD_REQUEST)
            return

        data, filename = build_records_xlsx(self.db_path, source_keys)
        self.send_response(HTTPStatus.OK)
        self.send_header(
            "Content-Type",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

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
