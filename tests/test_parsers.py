from src.parsers.detail_parser import normalize_detail_payload
from src.parsers.listing_parser import extract_records_from_listing, is_confidential_record


def test_extract_records_from_listing_happy_path() -> None:
    payload = {"result": {"data": {"data": [{"IDvictimadirecta": "abc"}]}}}
    records = extract_records_from_listing(payload)
    assert len(records) == 1
    assert records[0]["IDvictimadirecta"] == "abc"


def test_normalize_detail_payload_key_value_list() -> None:
    payload = [
        {"key": "imagen", "value": "data:image/png;base64,AAA"},
        {"key": "otro", "value": "x"},
    ]
    normalized = normalize_detail_payload(payload)
    assert normalized["imagen"].startswith("data:image/")
    assert normalized["otro"] == "x"


def test_is_confidential_record() -> None:
    record = {"nombre": "CONFIDENCIAL", "IDvictimadirecta": None}
    assert is_confidential_record(record) is True

