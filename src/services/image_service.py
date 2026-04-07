"""Servicio de parseo/guardado de imágenes embebidas en detalle."""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any

from src.models import ImageRecord
from src.utils import sha256_hex

IMAGE_EXTENSION_BY_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/bmp": ".bmp",
}

EXCLUDED_IMAGE_KINDS = {
    "pleca_segob",
    "imagen_tabla",
    "imagen_icono",
    "imagen_header",
    "imagen_lista",
}


def classify_image_kind(image_kind: str) -> str:
    """Clasifica una imagen como útil (`person`) o decorativa (`decorative`)."""
    return "decorative" if image_kind in EXCLUDED_IMAGE_KINDS else "person"


def parse_data_uri(data_uri: str) -> tuple[str, bytes]:
    """Parsea y valida data URI base64 (retorna mime + bytes)."""
    if not isinstance(data_uri, str):
        raise ValueError("Formato de imagen inválido")
    if not data_uri.startswith("data:"):
        raise ValueError("No es data URI")
    header, encoded = data_uri.split(",", 1)
    if ";base64" not in header:
        raise ValueError("Data URI sin base64")
    mime_type = header[5:].split(";")[0].strip().lower()
    clean_encoded = re.sub(r"\s+", "", encoded)
    data = base64.b64decode(clean_encoded, validate=True)
    return mime_type, data


class ImageService:
    def __init__(self, images_dir: Path) -> None:
        self.images_dir = images_dir

    def save_if_changed(self, id_victima_directa: str, image_kind: str, data_uri: str) -> ImageRecord:
        """Guarda imagen solo si cambió (control por hash)."""
        mime_type, data = parse_data_uri(data_uri)
        extension = IMAGE_EXTENSION_BY_MIME.get(mime_type, ".bin")
        image_class = classify_image_kind(image_kind)

        target_dir = self.images_dir / id_victima_directa
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / f"{image_kind}{extension}"

        new_hash = sha256_hex(data)
        if file_path.exists():
            current_hash = sha256_hex(file_path.read_bytes())
            if current_hash == new_hash:
                # Reusar metadata evita IO innecesario y mantiene idempotencia.
                return ImageRecord(
                    id_victima_directa=id_victima_directa,
                    image_kind=image_kind,
                    image_class=image_class,
                    mime_type=mime_type,
                    file_path=str(file_path),
                    sha256=new_hash,
                )

        file_path.write_bytes(data)
        return ImageRecord(
            id_victima_directa=id_victima_directa,
            image_kind=image_kind,
            image_class=image_class,
            mime_type=mime_type,
            file_path=str(file_path),
            sha256=new_hash,
        )

    @staticmethod
    def extract_image_entries(detail: dict[str, Any]) -> dict[str, str]:
        """Extrae únicamente campos de imagen útiles desde `detail`."""
        out: dict[str, str] = {}
        for key, value in detail.items():
            if classify_image_kind(key) != "person":
                continue
            if not isinstance(value, str):
                continue
            if not value.startswith("data:image/"):
                continue
            out[key] = value
        return out
