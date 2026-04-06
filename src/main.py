"""CLI principal del extractor/visor RNPDNO."""

from __future__ import annotations

"""Developed by and property of Aerogott Tech (R)."""

import argparse
import logging
import sys
from pathlib import Path
from typing import Callable

from src.client.detail_client import DetailClient
from src.client.encrypted_api_client import EncryptedApiClient
from src.client.listing_client import ListingClient
from src.client.session import build_session
from src.config import configure_logging, ensure_runtime_paths, load_settings
from src.db import Database
from src.services.extractor import ExtractorService
from src.services.image_service import ImageService
from src.services.upsert_service import UpsertService
from src.tools.har_discovery import discover_from_har
from src.tools.viewer_server import run_viewer_server

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Define CLI única del proyecto."""
    parser = argparse.ArgumentParser(description="Extractor RNPDNO")
    sub = parser.add_subparsers(dest="command", required=True)

    extract = sub.add_parser("extract", help="Ejecuta extracción de listado + detalle + imágenes")
    extract.add_argument("--max-pages", type=int, default=None, help="Máximo de páginas")
    extract.add_argument("--page", type=int, default=1, help="Página inicial")
    extract.add_argument("--page-size", type=int, default=None, help="Tamaño de página")
    extract.add_argument("--resume", action="store_true", help="Reanuda desde última página")

    sub.add_parser("verify-config", help="Valida variables de entorno obligatorias")

    discover = sub.add_parser("discover-har", help="Inspecciona un HAR y muestra candidatos")
    discover.add_argument("--har-path", type=Path, required=True, help="Ruta del archivo HAR")

    serve_viewer = sub.add_parser(
        "serve-viewer",
        help="Levanta visor HTML + API dinámica contra SQLite",
    )
    serve_viewer.add_argument("--host", type=str, default="0.0.0.0", help="Host de escucha")
    serve_viewer.add_argument("--port", type=int, default=8000, help="Puerto")
    serve_viewer.add_argument(
        "--base-dir",
        type=Path,
        default=Path("."),
        help="Directorio raíz para servir archivos estáticos",
    )

    return parser


def cmd_verify_config() -> int:
    """Valida configuración mínima antes de ejecutar extracción."""
    settings = load_settings()
    errors = settings.required_config_errors
    if errors:
        print("Configuración incompleta o inválida:")
        for item in errors:
            print(f"- {item}")
        return 1
    print("Configuración mínima válida.")
    return 0


def cmd_discover_har(har_path: Path) -> int:
    """Muestra hallazgos de endpoints/headers a partir de HAR."""
    result = discover_from_har(har_path)
    print(result)
    return 0


def cmd_extract(args: argparse.Namespace) -> int:
    """Punto de entrada de extracción completa RNPDNO."""
    settings = load_settings()
    errors = settings.required_config_errors
    if errors:
        print("Falta configurar endpoints o método HTTP.")
        print("Ejecuta: python -m src.main verify-config")
        return 1

    ensure_runtime_paths(settings)
    configure_logging(settings)

    logger.info("Iniciando extracción RNPDNO")
    db = Database(settings.db_path)
    db.initialize()

    session = build_session(settings)
    extractor = _build_extractor_service(settings=settings, db=db, session=session)

    page_size = args.page_size or settings.default_page_size
    start_page = args.page
    if args.resume:
        last_page = db.get_last_page()
        start_page = max(start_page, last_page + 1)
        logger.info("Modo resume activo. Última página procesada=%s", last_page)

    try:
        processed_pages = extractor.run(
            start_page=start_page,
            page_size=page_size,
            max_pages=args.max_pages,
            on_page_processed=db.set_last_page,
        )
        logger.info("Extracción finalizada. Páginas procesadas=%s", processed_pages)
    finally:
        db.close()
        session.close()

    return 0


def cmd_serve_viewer(args: argparse.Namespace) -> int:
    """Levanta viewer + API live sobre SQLite local."""
    settings = load_settings()
    ensure_runtime_paths(settings)
    run_viewer_server(
        host=args.host,
        port=args.port,
        base_dir=args.base_dir.resolve(),
        db_path=settings.db_path.resolve(),
    )
    return 0


def _build_extractor_service(settings, db: Database, session):
    """Crea dependencias del extractor en un único punto."""
    encrypted_api_client = EncryptedApiClient(session=session, settings=settings) if settings.use_encrypted_actions else None
    listing_client = ListingClient(session=session, settings=settings, encrypted_api_client=encrypted_api_client)
    detail_client = DetailClient(session=session, settings=settings, encrypted_api_client=encrypted_api_client)
    image_service = ImageService(images_dir=settings.images_dir)
    upsert_service = UpsertService(db=db)
    return ExtractorService(
        listing_client=listing_client,
        detail_client=detail_client,
        image_service=image_service,
        upsert_service=upsert_service,
    )


def _command_handlers() -> dict[str, Callable[[argparse.Namespace], int]]:
    """Tabla de despacho comando -> handler."""
    return {
        "verify-config": lambda args: cmd_verify_config(),
        "discover-har": lambda args: cmd_discover_har(args.har_path),
        "extract": cmd_extract,
        "serve-viewer": cmd_serve_viewer,
    }


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    handler = _command_handlers().get(args.command)
    if not handler:
        parser.print_help()
        return 1
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
