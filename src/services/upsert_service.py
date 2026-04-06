"""Capa de aplicación para operaciones upsert sobre SQLite."""

from __future__ import annotations

from src.db import Database
from src.models import ImageRecord, RecordPayload


class UpsertService:
    """Capa mínima de intención: persistencia idempotente por upsert."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def save_record(self, payload: RecordPayload) -> None:
        self.db.upsert_record(payload)

    def save_image(self, image: ImageRecord) -> None:
        self.db.upsert_image(image)
