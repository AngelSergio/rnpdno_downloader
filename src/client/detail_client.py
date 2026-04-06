"""Cliente de detalle/ficha para RNPDNO."""

from __future__ import annotations

from typing import Any

import requests

from src.client.encrypted_api_client import EncryptedApiClient
from src.config import Settings
from src.parsers.detail_parser import normalize_detail_payload


class DetailClient:
    """Cliente del endpoint de detalle/ficha (modo cifrado y modo genérico)."""

    def __init__(
        self,
        session: requests.Session,
        settings: Settings,
        encrypted_api_client: EncryptedApiClient | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.encrypted_api_client = encrypted_api_client

    @staticmethod
    def _listing_dep_id(listing_record: dict[str, Any]) -> Any:
        """Normaliza la lectura del id de dependencia origen."""
        return listing_record.get("iddependenciaorigen", listing_record.get("idDependenciaOrigen"))

    def _build_payload(self, listing_record: dict[str, Any]) -> dict[str, Any]:
        """Construye payload para modo no-cifrado desde mapping configurable."""
        payload = dict(self.settings.detail_static_params)
        for param_name, listing_key in self.settings.detail_param_mapping.items():
            payload[param_name] = listing_record.get(listing_key)
        return payload

    def _request_json(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Ejecuta request al endpoint de detalle en modo no-cifrado."""
        method = self.settings.detail_http_method
        timeout = self.settings.timeout_seconds

        if method == "GET":
            response = self.session.get(self.settings.detail_url, params=payload, timeout=timeout)
            response.raise_for_status()
            return response.json()

        request_kwargs: dict[str, Any] = {"timeout": timeout}
        if self.settings.detail_payload_mode == "form":
            request_kwargs["data"] = payload
        elif self.settings.detail_payload_mode == "params":
            request_kwargs["params"] = payload
        else:
            request_kwargs["json"] = payload
        response = self.session.post(self.settings.detail_url, **request_kwargs)
        response.raise_for_status()
        return response.json()

    def fetch_detail(self, listing_record: dict[str, Any]) -> tuple[dict[str, Any], Any]:
        """Trae detalle y devuelve (detalle_normalizado, payload_crudo)."""
        if self.settings.use_encrypted_actions:
            if not self.encrypted_api_client:
                raise RuntimeError("EncryptedApiClient no configurado")
            action_data = {
                "idvictimadirecta": listing_record.get("IDvictimadirecta"),
                "idreporte": listing_record.get("IDreporte"),
                "iddependenciaorigen": self._listing_dep_id(listing_record),
            }
            raw = self.encrypted_api_client.get_pdf_action(
                action=self.settings.detail_pdf_action_name,
                action_data=action_data,
            )
            normalized = normalize_detail_payload(raw)
            return normalized, raw

        payload = self._build_payload(listing_record)
        raw = self._request_json(payload)
        return normalize_detail_payload(raw), raw
