"""Carga y validación de configuración de entorno para RNPDNO."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:  # pragma: no cover
    def load_dotenv() -> bool:
        env_path = Path(".env")
        if not env_path.exists():
            return False
        for line in env_path.read_text(encoding="utf-8").splitlines():
            cleaned = line.strip()
            if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
                continue
            key, value = cleaned.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
        return True


def _json_env(name: str, default: dict[str, Any] | None = None) -> dict[str, Any]:
    """Lee variable de entorno JSON objeto y valida tipo."""
    raw = os.getenv(name, "")
    if not raw:
        return default or {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{name} no es JSON válido") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"{name} debe ser JSON tipo objeto")
    return parsed


def _bool_env(name: str, default: bool = False) -> bool:
    """Lee variable booleana tolerando formatos comunes."""
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    """Objeto tipado de configuración efectiva en runtime."""
    use_encrypted_actions: bool
    api_base_url: str
    listing_url: str
    detail_url: str
    listing_http_method: str
    detail_http_method: str
    listing_page_param: str
    listing_page_size_param: str
    default_page_size: int
    listing_payload_mode: str
    detail_payload_mode: str
    headers: dict[str, Any]
    cookies: dict[str, Any]
    listing_static_params: dict[str, Any]
    listing_filters: dict[str, Any]
    detail_static_params: dict[str, Any]
    detail_param_mapping: dict[str, Any]
    timeout_seconds: int
    max_retries: int
    backoff_factor: float
    db_path: Path
    images_dir: Path
    log_file: Path
    log_level: str
    token_static_secret: str
    listing_action_name: str
    detail_pdf_action_name: str

    @property
    def required_config_errors(self) -> list[str]:
        """Lista de variables inválidas/faltantes según el modo de operación."""
        errors: list[str] = []
        if self.use_encrypted_actions:
            if not self.api_base_url:
                errors.append("RNPDNO_API_BASE_URL")
            if not self.token_static_secret:
                errors.append("RNPDNO_TOKEN_STATIC_SECRET")
            if not self.listing_action_name:
                errors.append("RNPDNO_LISTING_ACTION_NAME")
            if not self.detail_pdf_action_name:
                errors.append("RNPDNO_DETAIL_PDF_ACTION_NAME")
        else:
            if not self.listing_url or "REEMPLAZAR" in self.listing_url:
                errors.append("RNPDNO_LISTING_URL")
            if not self.detail_url or "REEMPLAZAR" in self.detail_url:
                errors.append("RNPDNO_DETAIL_URL")
            if self.listing_http_method not in {"GET", "POST"}:
                errors.append("RNPDNO_LISTING_HTTP_METHOD (GET/POST)")
            if self.detail_http_method not in {"GET", "POST"}:
                errors.append("RNPDNO_DETAIL_HTTP_METHOD (GET/POST)")
            if self.listing_payload_mode not in {"json", "form", "params"}:
                errors.append("RNPDNO_LISTING_PAYLOAD_MODE (json/form/params)")
            if self.detail_payload_mode not in {"json", "form", "params"}:
                errors.append("RNPDNO_DETAIL_PAYLOAD_MODE (json/form/params)")
        return errors


def load_settings() -> Settings:
    """Materializa `Settings` desde entorno/.env."""
    load_dotenv()
    listing_filters = {
        "folio": os.getenv("RNPDNO_FILTER_FOLIO", "").strip(),
        "estado": os.getenv("RNPDNO_FILTER_ESTADO", "").strip(),
        "municipio": os.getenv("RNPDNO_FILTER_MUNICIPIO", "").strip(),
        "rango_fecha": os.getenv("RNPDNO_FILTER_RANGO_FECHA", "").strip(),
    }
    listing_filters = {k: v for k, v in listing_filters.items() if v != ""}

    return Settings(
        use_encrypted_actions=_bool_env("RNPDNO_USE_ENCRYPTED_ACTIONS", False),
        api_base_url=os.getenv("RNPDNO_API_BASE_URL", "https://apiconsultapublicarnpdno.segob.gob.mx/api").strip(),
        listing_url=os.getenv("RNPDNO_LISTING_URL", "").strip(),
        detail_url=os.getenv("RNPDNO_DETAIL_URL", "").strip(),
        listing_http_method=os.getenv("RNPDNO_LISTING_HTTP_METHOD", "POST").upper().strip(),
        detail_http_method=os.getenv("RNPDNO_DETAIL_HTTP_METHOD", "POST").upper().strip(),
        listing_page_param=os.getenv("RNPDNO_LISTING_PAGE_PARAM", "page").strip(),
        listing_page_size_param=os.getenv("RNPDNO_LISTING_PAGE_SIZE_PARAM", "pageSize").strip(),
        default_page_size=int(os.getenv("RNPDNO_DEFAULT_PAGE_SIZE", "20")),
        listing_payload_mode=os.getenv("RNPDNO_LISTING_PAYLOAD_MODE", "json").strip().lower(),
        detail_payload_mode=os.getenv("RNPDNO_DETAIL_PAYLOAD_MODE", "json").strip().lower(),
        headers=_json_env("RNPDNO_HEADERS_JSON", {}),
        cookies=_json_env("RNPDNO_COOKIES_JSON", {}),
        listing_static_params=_json_env("RNPDNO_LISTING_STATIC_PARAMS", {}),
        listing_filters=listing_filters,
        detail_static_params=_json_env("RNPDNO_DETAIL_STATIC_PARAMS", {}),
        detail_param_mapping=_json_env(
            "RNPDNO_DETAIL_PARAM_MAPPING", {"IDvictimadirecta": "IDvictimadirecta"}
        ),
        timeout_seconds=int(os.getenv("RNPDNO_TIMEOUT_SECONDS", "30")),
        max_retries=int(os.getenv("RNPDNO_MAX_RETRIES", "3")),
        backoff_factor=float(os.getenv("RNPDNO_BACKOFF_FACTOR", "0.8")),
        db_path=Path(os.getenv("RNPDNO_DB_PATH", "data/sqlite/rnpdno.db")),
        images_dir=Path(os.getenv("RNPDNO_IMAGES_DIR", "data/images")),
        log_file=Path(os.getenv("RNPDNO_LOG_FILE", "data/logs/extractor.log")),
        log_level=os.getenv("RNPDNO_LOG_LEVEL", "INFO").upper(),
        token_static_secret=os.getenv(
            "RNPDNO_TOKEN_STATIC_SECRET",
            "z427FcQwMSPZuFbIjNWGDqUpw1MEo1DG7cIOBSuI3ps",
        ).strip(),
        listing_action_name=os.getenv("RNPDNO_LISTING_ACTION_NAME", "get_info_matriz").strip(),
        detail_pdf_action_name=os.getenv("RNPDNO_DETAIL_PDF_ACTION_NAME", "get_pdf_persona").strip(),
    )


def ensure_runtime_paths(settings: Settings) -> None:
    """Garantiza directorios de DB, imágenes y logs."""
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    settings.images_dir.mkdir(parents=True, exist_ok=True)
    settings.log_file.parent.mkdir(parents=True, exist_ok=True)


def configure_logging(settings: Settings) -> None:
    """Configura logging a consola y archivo."""
    level = getattr(logging, settings.log_level, logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()

    sh = logging.StreamHandler()
    sh.setLevel(level)
    sh.setFormatter(formatter)
    root.addHandler(sh)

    fh = logging.FileHandler(settings.log_file, encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(formatter)
    root.addHandler(fh)
