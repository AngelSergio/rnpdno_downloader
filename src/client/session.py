"""Fábrica de sesión HTTP con retry y configuración base."""

from __future__ import annotations

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import Settings


def build_session(settings: Settings) -> requests.Session:
    """Construye una sesión requests con headers/cookies y política de retry."""
    session = requests.Session()
    if settings.headers:
        session.headers.update(settings.headers)
    if settings.cookies:
        session.cookies.update(settings.cookies)

    retry = Retry(
        total=settings.max_retries,
        connect=settings.max_retries,
        read=settings.max_retries,
        backoff_factor=settings.backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session
