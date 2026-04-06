"""Orquestador principal de extracción: listing, detalle, imágenes y upsert."""

from __future__ import annotations

import logging
import time
from typing import Any, Callable

from src.client.detail_client import DetailClient
from src.client.listing_client import ListingClient
from src.models import RecordPayload
from src.parsers.listing_parser import is_confidential_record
from src.services.image_service import ImageService
from src.services.upsert_service import UpsertService
from src.utils import build_source_key, json_dumps_sorted, sha256_hex

logger = logging.getLogger(__name__)


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class ExtractorService:
    """Orquesta el flujo: listing -> detalle -> imágenes -> upsert."""

    def __init__(
        self,
        listing_client: ListingClient,
        detail_client: DetailClient,
        image_service: ImageService,
        upsert_service: UpsertService,
    ) -> None:
        self.listing_client = listing_client
        self.detail_client = detail_client
        self.image_service = image_service
        self.upsert_service = upsert_service

    def run(
        self,
        start_page: int,
        page_size: int,
        max_pages: int | None = None,
        on_page_processed: Callable[[int], None] | None = None,
    ) -> int:
        """Recorre páginas del listado hasta agotar datos o alcanzar límite."""
        processed_pages = 0
        page = start_page

        while True:
            if max_pages is not None and processed_pages >= max_pages:
                logger.info("Se alcanzó --max-pages=%s", max_pages)
                break

            logger.info("Consultando página=%s size=%s", page, page_size)
            try:
                records, _raw_listing = self.listing_client.fetch_page(page=page, page_size=page_size)
            except Exception as exc:
                logger.exception("Error consultando página %s: %s", page, exc)
                # Reintento sobre la misma página para no dejar huecos.
                logger.info("Reintentando misma página=%s en 2s", page)
                time.sleep(2)
                continue

            if not records:
                logger.info("Sin más registros en página %s. Fin de extracción.", page)
                break

            for listing_record in records:
                self._process_record(listing_record)

            processed_pages += 1
            if on_page_processed:
                on_page_processed(page)
            page += 1

        return processed_pages

    def _fetch_detail_and_images(
        self,
        listing_record: dict[str, Any],
        id_victima_directa: str | None,
        source_key: str,
        registro_confidencial: int,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Pide detalle, calcula hash y guarda imágenes cuando aplica."""
        detail_normalized: dict[str, Any] | None = None
        detail_hash: str | None = None
        can_query_detail = bool(id_victima_directa) and registro_confidencial == 0
        if not can_query_detail:
            logger.info(
                "Saltando detalle (confidencial o sin ID técnico). source_key=%s",
                source_key,
            )
            return detail_normalized, detail_hash

        try:
            detail_normalized, detail_raw = self.detail_client.fetch_detail(listing_record)
            detail_hash = sha256_hex(json_dumps_sorted(detail_raw))
            logger.info(
                "Detalle obtenido id_victima=%s campos=%s",
                id_victima_directa,
                len(detail_normalized),
            )
            self._process_images(id_victima_directa=id_victima_directa, detail=detail_normalized)
        except Exception as exc:
            logger.exception(
                "Error al pedir detalle para id_victima=%s: %s",
                id_victima_directa,
                exc,
            )
        return detail_normalized, detail_hash

    def _build_record_payload(
        self,
        listing_record: dict[str, Any],
        source_key: str,
        id_victima_directa: str | None,
        registro_confidencial: int,
        detail_normalized: dict[str, Any] | None,
        detail_hash: str | None,
    ) -> RecordPayload:
        """Mapea una fila del listing al modelo persistente."""
        return RecordPayload(
            source_key=source_key,
            id_victima_directa=id_victima_directa,
            id_vinculacion=listing_record.get("IDvinculacion"),
            id_reporte=_to_int(listing_record.get("IDreporte")),
            dependencia_origen=listing_record.get("dependenciaOrigen"),
            nombre=listing_record.get("nombre"),
            primer_apellido=listing_record.get("primerapellido"),
            segundo_apellido=listing_record.get("segundoapellido"),
            fecha_nacimiento=listing_record.get("fechanacimiento"),
            sexo=listing_record.get("Sexo"),
            fecha_hechos=listing_record.get("fechahechos"),
            fecha_percato=listing_record.get("fechapercato"),
            estatus_victima=listing_record.get("EstatusVictima"),
            estado=listing_record.get("estado"),
            municipio=listing_record.get("municipio"),
            fecha_captura=listing_record.get("fechacaptura"),
            edad_actual=_to_int(listing_record.get("edadActual")),
            publicar_ficha=_to_int(listing_record.get("publicarficha")),
            registro_confidencial=registro_confidencial,
            raw_listing_json=listing_record,
            raw_detail_json=detail_normalized,
            detalle_hash=detail_hash,
        )

    def _process_record(self, listing_record: dict[str, Any]) -> None:
        source_key = build_source_key(listing_record)
        id_victima_directa = listing_record.get("IDvictimadirecta")
        registro_confidencial = 1 if is_confidential_record(listing_record) else 0
        detail_normalized, detail_hash = self._fetch_detail_and_images(
            listing_record=listing_record,
            id_victima_directa=id_victima_directa,
            source_key=source_key,
            registro_confidencial=registro_confidencial,
        )

        payload = self._build_record_payload(
            listing_record=listing_record,
            source_key=source_key,
            id_victima_directa=id_victima_directa,
            registro_confidencial=registro_confidencial,
            detail_normalized=detail_normalized,
            detail_hash=detail_hash,
        )
        self.upsert_service.save_record(payload)
        logger.info("Registro guardado source_key=%s", source_key)

    def _process_images(self, id_victima_directa: str, detail: dict[str, Any]) -> None:
        entries = ImageService.extract_image_entries(detail)
        for image_kind, data_uri in entries.items():
            try:
                image_record = self.image_service.save_if_changed(
                    id_victima_directa=id_victima_directa,
                    image_kind=image_kind,
                    data_uri=data_uri,
                )
                self.upsert_service.save_image(image_record)
                logger.info(
                    "Imagen guardada id_victima=%s tipo=%s",
                    id_victima_directa,
                    image_kind,
                )
            except Exception as exc:
                logger.exception(
                    "Error guardando imagen id_victima=%s tipo=%s: %s",
                    id_victima_directa,
                    image_kind,
                    exc,
                )
