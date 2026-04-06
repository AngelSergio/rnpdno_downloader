"""Cliente de listado paginado para RNPDNO."""

from __future__ import annotations

from typing import Any

import requests

from src.client.encrypted_api_client import EncryptedApiClient
from src.config import Settings
from src.parsers.listing_parser import extract_records_from_listing


class ListingClient:
    """Cliente del endpoint de listado (modo cifrado y modo genérico)."""

    def __init__(
        self,
        session: requests.Session,
        settings: Settings,
        encrypted_api_client: EncryptedApiClient | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.encrypted_api_client = encrypted_api_client

    def _listing_action_data(self) -> dict[str, Any]:
        """Combina parámetros estáticos + filtros configurados."""
        action_data = dict(self.settings.listing_static_params)
        action_data.update(self.settings.listing_filters)
        return action_data

    def _request_json(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Ejecuta request al endpoint de listado en modo no-cifrado."""
        method = self.settings.listing_http_method
        timeout = self.settings.timeout_seconds

        if method == "GET":
            response = self.session.get(self.settings.listing_url, params=payload, timeout=timeout)
            response.raise_for_status()
            return response.json()

        request_kwargs: dict[str, Any] = {"timeout": timeout}
        if self.settings.listing_payload_mode == "form":
            request_kwargs["data"] = payload
        elif self.settings.listing_payload_mode == "params":
            request_kwargs["params"] = payload
        else:
            request_kwargs["json"] = payload

        response = self.session.post(self.settings.listing_url, **request_kwargs)
        response.raise_for_status()
        return response.json()

    def fetch_page(self, page: int, page_size: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Trae una página de listado y retorna (registros_normalizados, payload_crudo)."""
        action_data = self._listing_action_data()
        if self.settings.use_encrypted_actions:
            if not self.encrypted_api_client:
                raise RuntimeError("EncryptedApiClient no configurado")
            raw = self.encrypted_api_client.post_action(
                action=self.settings.listing_action_name,
                action_data=action_data,
                body={"rows": page_size, "page": page},
            )
            return extract_records_from_listing(raw), raw

        payload = dict(action_data)
        payload[self.settings.listing_page_param] = page
        payload[self.settings.listing_page_size_param] = page_size
        data = self._request_json(payload)
        return extract_records_from_listing(data), data
