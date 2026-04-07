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

SORT_SQL = {
    "id_desc": "id DESC",
    "id_asc": "id ASC",
    "nombre_asc": "nombre ASC, primer_apellido ASC, segundo_apellido ASC, id ASC",
    "nombre_desc": "nombre DESC, primer_apellido DESC, segundo_apellido DESC, id DESC",
    "fecha_desc": "fecha_hechos DESC, id DESC",
    "fecha_asc": "fecha_hechos ASC, id ASC",
}

NO_IMAGE_SHA256S = {
    "",
    "15b84f7e41a7f1c626915274576a9531bc703320453248b24579139d27d6bc55",
    "fe0470de07f77ce366f4e5fff958e7e629966f965da5b3d2f479b6249400099a",
}


def _normalize_filters(filters: dict[str, Any] | None) -> dict[str, str]:
    """Normaliza filtros del viewer a strings simples."""
    data = filters or {}
    return {
        "q": str(data.get("q", "") or "").strip(),
        "estado": str(data.get("estado", "") or "").strip(),
        "estatus": str(data.get("estatus", "") or "").strip(),
        "sexo": str(data.get("sexo", "") or "").strip(),
        "conf": str(data.get("conf", "") or "").strip(),
    }


def _build_where_clause(filters: dict[str, str]) -> tuple[str, list[Any]]:
    """Construye `WHERE` SQL y sus parámetros en orden."""
    clauses: list[str] = []
    params: list[Any] = []

    if filters["estado"]:
        clauses.append("LOWER(COALESCE(estado, '')) = LOWER(?)")
        params.append(filters["estado"])
    if filters["estatus"]:
        clauses.append("LOWER(COALESCE(estatus_victima, '')) = LOWER(?)")
        params.append(filters["estatus"])
    if filters["sexo"]:
        clauses.append("LOWER(COALESCE(sexo, '')) = LOWER(?)")
        params.append(filters["sexo"])
    if filters["conf"] in {"0", "1"}:
        clauses.append("registro_confidencial = ?")
        params.append(int(filters["conf"]))
    if filters["q"]:
        pattern = f"%{filters['q'].lower()}%"
        clauses.append(
            """
            LOWER(
              COALESCE(id_victima_directa, '') || ' ' ||
              COALESCE(id_vinculacion, '') || ' ' ||
              COALESCE(CAST(id AS TEXT), '') || ' ' ||
              COALESCE(nombre, '') || ' ' ||
              COALESCE(primer_apellido, '') || ' ' ||
              COALESCE(segundo_apellido, '') || ' ' ||
              COALESCE(estado, '') || ' ' ||
              COALESCE(municipio, '') || ' ' ||
              COALESCE(estatus_victima, '') || ' ' ||
              COALESCE(sexo, '')
            ) LIKE ?
            """
        )
        params.append(pattern)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def _records_select_sql() -> str:
    """Lista explícita de columnas que el viewer necesita de `records`."""
    return """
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
    """


def _fetch_record_rows(
    con: sqlite3.Connection,
    filters: dict[str, str],
    sort_by: str,
    page: int,
    page_size: int | None,
) -> tuple[list[sqlite3.Row], int]:
    """Consulta filas filtradas/paginadas y el total filtrado."""
    where_sql, params = _build_where_clause(filters)
    total_filtered = con.execute(
        f"SELECT COUNT(*) AS c FROM records {where_sql}",
        tuple(params),
    ).fetchone()["c"]

    order_sql = SORT_SQL.get(sort_by, SORT_SQL["id_desc"])
    sql = f"{_records_select_sql()} {where_sql} ORDER BY {order_sql}"
    query_params = list(params)

    if page_size is not None and page_size > 0:
        offset = max(page - 1, 0) * page_size
        sql += " LIMIT ? OFFSET ?"
        query_params.extend([page_size, offset])

    rows = con.execute(sql, tuple(query_params)).fetchall()
    return rows, int(total_filtered)


def build_filter_options(db_path: Path) -> dict[str, Any]:
    """Entrega catálogos simples para poblar selects del viewer."""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    estados = [
        row["value"]
        for row in con.execute(
            "SELECT DISTINCT TRIM(estado) AS value FROM records WHERE TRIM(COALESCE(estado, '')) != '' ORDER BY value"
        ).fetchall()
    ]
    estatus = [
        row["value"]
        for row in con.execute(
            "SELECT DISTINCT TRIM(estatus_victima) AS value FROM records WHERE TRIM(COALESCE(estatus_victima, '')) != '' ORDER BY value"
        ).fetchall()
    ]
    con.close()
    return {"estados": estados, "estatus": estatus}


def build_records_payload(
    db_path: Path,
    page: int = 1,
    page_size: int = 25,
    filters: dict[str, Any] | None = None,
    sort_by: str = "id_desc",
) -> dict[str, Any]:
    """Construye payload JSON del viewer desde SQLite con paginación real."""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    normalized_filters = _normalize_filters(filters)
    rows, total_filtered = _fetch_record_rows(
        con=con,
        filters=normalized_filters,
        sort_by=sort_by,
        page=max(page, 1),
        page_size=page_size if page_size > 0 else None,
    )

    victim_ids = [row["id_victima_directa"] for row in rows if row["id_victima_directa"]]
    images_by_victim, images_rows_count = fetch_images_by_victim(con, victim_ids)
    records_out = [build_viewer_record(row, images_by_victim) for row in rows]

    total_records = con.execute("SELECT COUNT(*) AS c FROM records").fetchone()["c"]
    total_images = con.execute("SELECT COUNT(*) AS c FROM images WHERE image_class = 'person'").fetchone()["c"]
    con.close()

    normalized_page_size = page_size if page_size > 0 else max(total_filtered, 1)
    total_pages = max(1, (total_filtered + normalized_page_size - 1) // normalized_page_size)

    return {
        "meta": {
            "page": max(page, 1),
            "page_size": normalized_page_size,
            "records_returned": len(records_out),
            "records_total_db": int(total_records),
            "records_total_filtered": total_filtered,
            "images_total_db": int(total_images),
            "images_attached_to_response": images_rows_count,
            "total_pages": total_pages,
            "sort_by": sort_by,
            "filters": normalized_filters,
        },
        "records": records_out,
    }


def build_records_xlsx(
    db_path: Path,
    filters: dict[str, Any] | None = None,
    sort_by: str = "id_desc",
) -> tuple[bytes, str]:
    """Genera un XLSX con todas las columnas de `records` para las fichas filtradas."""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    base_columns = [row["name"] for row in con.execute("PRAGMA table_info(records)").fetchall()]
    columns = base_columns + ["image_paths", "image_sha256s", "image_status"]

    normalized_filters = _normalize_filters(filters)
    where_sql, params = _build_where_clause(normalized_filters)
    order_sql = SORT_SQL.get(sort_by, SORT_SQL["id_desc"])
    ordered_rows = con.execute(
        f"SELECT * FROM records {where_sql} ORDER BY {order_sql}",
        tuple(params),
    ).fetchall()

    victim_ids = sorted({row["id_victima_directa"] for row in ordered_rows if row["id_victima_directa"]})
    image_paths_by_victim: dict[str, str] = {}
    image_sha256s_by_victim: dict[str, str] = {}
    if victim_ids:
        placeholders = ",".join("?" for _ in victim_ids)
        image_rows = con.execute(
            f"""
            SELECT id_victima_directa, file_path, sha256
            FROM images
            WHERE image_class = 'person'
              AND id_victima_directa IN ({placeholders})
            ORDER BY id ASC
            """,
            tuple(victim_ids),
        ).fetchall()
        grouped_paths: dict[str, list[str]] = {}
        grouped_sha256s: dict[str, list[str]] = {}
        for row in image_rows:
            grouped_paths.setdefault(row["id_victima_directa"], []).append(row["file_path"])
            grouped_sha256s.setdefault(row["id_victima_directa"], []).append(row["sha256"])
        image_paths_by_victim = {
            victim_id: " | ".join(paths)
            for victim_id, paths in grouped_paths.items()
        }
        image_sha256s_by_victim = {
            victim_id: " | ".join(sha256s)
            for victim_id, sha256s in grouped_sha256s.items()
        }

    wb = Workbook(write_only=True)
    ws = wb.create_sheet("records")
    ws.append(columns)
    for row in ordered_rows:
        image_sha256s = image_sha256s_by_victim.get(row["id_victima_directa"], "")
        image_status = "SIN IMAGEN" if image_sha256s in NO_IMAGE_SHA256S else "CON IMAGEN"
        ws.append(
            [row[column] for column in base_columns]
            + [
                image_paths_by_victim.get(row["id_victima_directa"], ""),
                image_sha256s,
                image_status,
            ]
        )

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

        if parsed.path == "/api/filter-options":
            if not self.db_path:
                self._send_json({"error": "db_path no configurado en servidor"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            self._send_json(build_filter_options(self.db_path))
            return

        if parsed.path == "/api/records":
            if not self.db_path:
                self._send_json({"error": "db_path no configurado en servidor"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            qs = parse_qs(parsed.query)
            page = _to_int(qs.get("page", ["1"])[0], default=1)
            page_size = _to_int(qs.get("page_size", ["25"])[0], default=25)
            filters = {
                "q": qs.get("q", [""])[0],
                "estado": qs.get("estado", [""])[0],
                "estatus": qs.get("estatus", [""])[0],
                "sexo": qs.get("sexo", [""])[0],
                "conf": qs.get("conf", [""])[0],
            }
            sort_by = qs.get("sort_by", ["id_desc"])[0]
            payload = build_records_payload(
                self.db_path,
                page=max(page, 1),
                page_size=max(page_size, 0),
                filters=filters,
                sort_by=sort_by,
            )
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

        data, filename = build_records_xlsx(
            self.db_path,
            filters=payload.get("filters"),
            sort_by=str(payload.get("sort_by", "id_desc")),
        )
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


def _to_int(value: str, default: int) -> int:
    """Convierte a entero tolerando entradas inválidas."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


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
