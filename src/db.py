"""Acceso a SQLite y operaciones de persistencia (upsert/state)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.models import ImageRecord, RecordPayload
from src.utils import json_dumps_sorted, utc_now_iso


class Database:
    """Pequeño gateway SQLite para records, images y estado del extractor."""
    def __init__(self, db_path: Path) -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def close(self) -> None:
        """Cierra conexión SQLite."""
        self.conn.close()

    def initialize(self) -> None:
        # WAL mejora concurrencia de lectura/escritura para extractor + viewer live.
        self.conn.executescript(
            """
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_key TEXT NOT NULL UNIQUE,
                id_victima_directa TEXT,
                id_vinculacion TEXT,
                id_reporte INTEGER,
                dependencia_origen TEXT,
                nombre TEXT,
                primer_apellido TEXT,
                segundo_apellido TEXT,
                fecha_nacimiento TEXT,
                sexo TEXT,
                fecha_hechos TEXT,
                fecha_percato TEXT,
                estatus_victima TEXT,
                estado TEXT,
                municipio TEXT,
                fecha_captura TEXT,
                edad_actual INTEGER,
                publicar_ficha INTEGER,
                registro_confidencial INTEGER NOT NULL DEFAULT 0,
                raw_listing_json TEXT NOT NULL,
                raw_detail_json TEXT,
                detalle_hash TEXT,
                fecha_extraccion TEXT NOT NULL,
                fecha_actualizacion TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_records_id_victima_directa
            ON records(id_victima_directa);

            CREATE TABLE IF NOT EXISTS images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_victima_directa TEXT NOT NULL,
                image_kind TEXT NOT NULL,
                image_class TEXT NOT NULL DEFAULT 'person',
                mime_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                fecha_extraccion TEXT NOT NULL,
                UNIQUE(id_victima_directa, image_kind)
            );

            CREATE TABLE IF NOT EXISTS extractor_state (
                state_key TEXT PRIMARY KEY,
                state_value TEXT NOT NULL
            );
            """
        )
        self._migrate_images_table()
        self.conn.commit()

    def _migrate_images_table(self) -> None:
        """Agrega columnas nuevas sin requerir recrear la base existente."""
        columns = {
            row["name"]
            for row in self.conn.execute("PRAGMA table_info(images)").fetchall()
        }
        if "image_class" not in columns:
            self.conn.execute(
                "ALTER TABLE images ADD COLUMN image_class TEXT NOT NULL DEFAULT 'person'"
            )
            self.conn.execute(
                """
                UPDATE images
                SET image_class = CASE
                    WHEN image_kind IN (
                        'pleca_segob',
                        'imagen_tabla',
                        'imagen_icono',
                        'imagen_header',
                        'imagen_lista'
                    ) THEN 'decorative'
                    ELSE 'person'
                END
                WHERE image_class IS NULL OR image_class = ''
                """
            )

    def get_last_page(self) -> int:
        """Estado de paginación para reanudar extracción con `--resume`."""
        row = self.conn.execute(
            "SELECT state_value FROM extractor_state WHERE state_key = ?",
            ("last_processed_page",),
        ).fetchone()
        if not row:
            return 0
        try:
            return int(row["state_value"])
        except ValueError:
            return 0

    def set_last_page(self, page: int) -> None:
        """Persistencia atómica de la última página procesada."""
        self.conn.execute(
            """
            INSERT INTO extractor_state(state_key, state_value)
            VALUES(?, ?)
            ON CONFLICT(state_key) DO UPDATE SET state_value = excluded.state_value
            """,
            ("last_processed_page", str(page)),
        )
        self.conn.commit()

    def upsert_record(self, payload: RecordPayload) -> None:
        """Inserta o actualiza un registro en base a `source_key` único."""
        now = utc_now_iso()
        self.conn.execute(
            """
            INSERT INTO records(
                source_key, id_victima_directa, id_vinculacion, id_reporte,
                dependencia_origen, nombre, primer_apellido, segundo_apellido,
                fecha_nacimiento, sexo, fecha_hechos, fecha_percato, estatus_victima,
                estado, municipio, fecha_captura, edad_actual, publicar_ficha,
                registro_confidencial, raw_listing_json, raw_detail_json, detalle_hash,
                fecha_extraccion, fecha_actualizacion
            )
            VALUES(
                :source_key, :id_victima_directa, :id_vinculacion, :id_reporte,
                :dependencia_origen, :nombre, :primer_apellido, :segundo_apellido,
                :fecha_nacimiento, :sexo, :fecha_hechos, :fecha_percato, :estatus_victima,
                :estado, :municipio, :fecha_captura, :edad_actual, :publicar_ficha,
                :registro_confidencial, :raw_listing_json, :raw_detail_json, :detalle_hash,
                :fecha_extraccion, :fecha_actualizacion
            )
            ON CONFLICT(source_key) DO UPDATE SET
                id_victima_directa=excluded.id_victima_directa,
                id_vinculacion=excluded.id_vinculacion,
                id_reporte=excluded.id_reporte,
                dependencia_origen=excluded.dependencia_origen,
                nombre=excluded.nombre,
                primer_apellido=excluded.primer_apellido,
                segundo_apellido=excluded.segundo_apellido,
                fecha_nacimiento=excluded.fecha_nacimiento,
                sexo=excluded.sexo,
                fecha_hechos=excluded.fecha_hechos,
                fecha_percato=excluded.fecha_percato,
                estatus_victima=excluded.estatus_victima,
                estado=excluded.estado,
                municipio=excluded.municipio,
                fecha_captura=excluded.fecha_captura,
                edad_actual=excluded.edad_actual,
                publicar_ficha=excluded.publicar_ficha,
                registro_confidencial=excluded.registro_confidencial,
                raw_listing_json=excluded.raw_listing_json,
                raw_detail_json=excluded.raw_detail_json,
                detalle_hash=excluded.detalle_hash,
                fecha_extraccion=excluded.fecha_extraccion,
                fecha_actualizacion=excluded.fecha_actualizacion
            """,
            {
                "source_key": payload.source_key,
                "id_victima_directa": payload.id_victima_directa,
                "id_vinculacion": payload.id_vinculacion,
                "id_reporte": payload.id_reporte,
                "dependencia_origen": payload.dependencia_origen,
                "nombre": payload.nombre,
                "primer_apellido": payload.primer_apellido,
                "segundo_apellido": payload.segundo_apellido,
                "fecha_nacimiento": payload.fecha_nacimiento,
                "sexo": payload.sexo,
                "fecha_hechos": payload.fecha_hechos,
                "fecha_percato": payload.fecha_percato,
                "estatus_victima": payload.estatus_victima,
                "estado": payload.estado,
                "municipio": payload.municipio,
                "fecha_captura": payload.fecha_captura,
                "edad_actual": payload.edad_actual,
                "publicar_ficha": payload.publicar_ficha,
                "registro_confidencial": payload.registro_confidencial,
                "raw_listing_json": json_dumps_sorted(payload.raw_listing_json),
                "raw_detail_json": json_dumps_sorted(payload.raw_detail_json)
                if payload.raw_detail_json is not None
                else None,
                "detalle_hash": payload.detalle_hash,
                "fecha_extraccion": now,
                "fecha_actualizacion": now,
            },
        )
        self.conn.commit()

    def upsert_image(self, image: ImageRecord) -> None:
        """Inserta o actualiza una imagen por (victima, tipo de imagen)."""
        self.conn.execute(
            """
            INSERT INTO images(
                id_victima_directa, image_kind, image_class, mime_type, file_path, sha256, fecha_extraccion
            )
            VALUES(?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id_victima_directa, image_kind) DO UPDATE SET
                image_class=excluded.image_class,
                mime_type=excluded.mime_type,
                file_path=excluded.file_path,
                sha256=excluded.sha256,
                fecha_extraccion=excluded.fecha_extraccion
            """,
            (
                image.id_victima_directa,
                image.image_kind,
                image.image_class,
                image.mime_type,
                image.file_path,
                image.sha256,
                utc_now_iso(),
            ),
        )
        self.conn.commit()
