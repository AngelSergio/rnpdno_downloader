from src.utils import build_source_key, contains_confidential, sha256_hex


def test_contains_confidential_case_insensitive() -> None:
    assert contains_confidential("dato confidencial") is True
    assert contains_confidential("publico") is False


def test_build_source_key_prefers_id_victima() -> None:
    record = {"IDvictimadirecta": "A1", "IDvinculacion": "B1", "IDreporte": 1}
    assert build_source_key(record) == "victima:A1"


def test_sha256_hex_is_stable() -> None:
    assert sha256_hex("abc") == sha256_hex("abc")

