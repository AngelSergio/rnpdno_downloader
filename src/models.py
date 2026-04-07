"""Modelos de datos internos para persistencia y servicios."""

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class ImageRecord:
    """Representa una imagen persistida asociada a una víctima."""

    id_victima_directa: str
    image_kind: str
    image_class: str
    mime_type: str
    file_path: str
    sha256: str


@dataclass(slots=True)
class RecordPayload:
    """Representa una ficha normalizada lista para upsert en SQLite."""

    source_key: str
    id_victima_directa: str | None
    id_vinculacion: str | None
    id_reporte: int | None
    dependencia_origen: str | None
    nombre: str | None
    primer_apellido: str | None
    segundo_apellido: str | None
    fecha_nacimiento: str | None
    sexo: str | None
    fecha_hechos: str | None
    fecha_percato: str | None
    estatus_victima: str | None
    estado: str | None
    municipio: str | None
    fecha_captura: str | None
    edad_actual: int | None
    publicar_ficha: int | None
    registro_confidencial: int
    raw_listing_json: dict[str, Any]
    raw_detail_json: dict[str, Any] | None
    detalle_hash: str | None
