"""Cliente HTTP para endpoints RNPDNO con acciones cifradas."""

from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime
from typing import Any

import requests
try:
    from Crypto.Cipher import AES
    from Crypto.Random import get_random_bytes
    from Crypto.Util.Padding import pad
except ModuleNotFoundError:  # pragma: no cover
    AES = None  # type: ignore[assignment]
    get_random_bytes = None  # type: ignore[assignment]
    pad = None  # type: ignore[assignment]

from src.config import Settings


def _js_date_string(now: datetime) -> str:
    """Replica el formato de fecha que espera el frontend RNPDNO."""
    # JavaScript: getDay() => Sunday=0, Monday=1 ... Saturday=6
    js_day = now.isoweekday() % 7
    js_month = now.month - 1
    return f"{js_day}-{js_month}-{now.year}"


def _evp_bytes_to_key(passphrase: bytes, salt: bytes, key_len: int, iv_len: int) -> tuple[bytes, bytes]:
    """Implementa EVP_BytesToKey (MD5) usado por CryptoJS/OpenSSL legacy."""
    material = b""
    prev = b""
    while len(material) < (key_len + iv_len):
        prev = hashlib.md5(prev + passphrase + salt).digest()
        material += prev
    return material[:key_len], material[key_len : key_len + iv_len]


def _cryptojs_encrypt_to_base64(json_payload: str, passphrase: str) -> str:
    if AES is None or get_random_bytes is None or pad is None:
        raise RuntimeError(
            "Falta dependencia 'pycryptodome'. Instala requirements.txt para usar RNPDNO_USE_ENCRYPTED_ACTIONS=true."
        )
    # Compatible con CryptoJS.AES.encrypt(plain, passphrase).toString()
    # (formato OpenSSL: b"Salted__" + salt + ciphertext).
    salt = get_random_bytes(8)
    key, iv = _evp_bytes_to_key(passphrase.encode("utf-8"), salt, key_len=32, iv_len=16)
    cipher = AES.new(key, AES.MODE_CBC, iv)
    ciphertext = cipher.encrypt(pad(json_payload.encode("utf-8"), AES.block_size))
    openssl_blob = b"Salted__" + salt + ciphertext
    return base64.b64encode(openssl_blob).decode("ascii")


def build_encrypted_action_param(action: str, data: Any, passphrase: str) -> str:
    """Construye parámetro cifrado de acción tal como lo hace el frontend."""
    payload = {
        "fecha": _js_date_string(datetime.now()),
        "accion": action,
        "data": data,
    }
    first_b64 = _cryptojs_encrypt_to_base64(json.dumps(payload, separators=(",", ":")), passphrase)
    # Frontend aplica btoa() sobre el base64 anterior (doble base64).
    return base64.b64encode(first_b64.encode("ascii")).decode("ascii")


class EncryptedApiClient:
    def __init__(self, session: requests.Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self._bearer_token: str | None = None

    def _ensure_token(self) -> str:
        """Obtiene/cacha token JWT de sesión para firmar acciones siguientes."""
        if self._bearer_token:
            return self._bearer_token

        token_param = build_encrypted_action_param(
            action="token",
            data=None,
            passphrase=self.settings.token_static_secret,
        )
        url = f"{self.settings.api_base_url}/t/{token_param}"
        response = self.session.post(url, timeout=self.settings.timeout_seconds)
        response.raise_for_status()
        payload = response.json()

        token = payload.get("result", {}).get("data")
        if not token or not isinstance(token, str):
            raise RuntimeError("No se pudo obtener token de sesión RNPDNO")
        self._bearer_token = token
        return token

    def _auth_headers(self) -> dict[str, str]:
        token = self._ensure_token()
        return {"Authorization": f"Bearer {token}"}

    def post_action(self, action: str, action_data: Any, body: dict[str, Any]) -> dict[str, Any]:
        """Invoca endpoint `/api/p/<accion_cifrada>`."""
        token = self._ensure_token()
        enc = build_encrypted_action_param(action=action, data=action_data, passphrase=token)
        url = f"{self.settings.api_base_url}/p/{enc}"
        response = self.session.post(
            url,
            json=body,
            headers=self._auth_headers(),
            timeout=self.settings.timeout_seconds,
        )
        response.raise_for_status()
        return response.json()

    def get_pdf_action(self, action: str, action_data: Any) -> dict[str, Any]:
        """Invoca endpoint `/api/pdf/<accion_cifrada>`."""
        token = self._ensure_token()
        enc = build_encrypted_action_param(action=action, data=action_data, passphrase=token)
        url = f"{self.settings.api_base_url}/pdf/{enc}"
        response = self.session.get(
            url,
            headers=self._auth_headers(),
            timeout=self.settings.timeout_seconds,
        )
        response.raise_for_status()
        return response.json()
