import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from validator import (
    check_runbook,
    generate_reports,
    load_runbooks,
    validate_url
)


def test_valid_url():
    assert validate_url("https://example.com") is True


def test_invalid_url():
    assert validate_url("invalid-url") is False


def test_ftp_url_rejected():
    assert validate_url("ftp://example.com") is False


def test_successful_http_response(monkeypatch):
    def mock_get(*args, **kwargs):
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr("validator.requests.get", mock_get)

    runbook = {
        "project": "RF",
        "name": "Test Runbook",
        "url": "https://example.com"
    }

    result = check_runbook(runbook)

    assert result["result"] == "VALID"
    assert result["http_status"] == 200


def test_http_404(monkeypatch):
    def mock_get(*args, **kwargs):
        return SimpleNamespace(status_code=404)

    monkeypatch.setattr("validator.requests.get", mock_get)

    runbook = {
        "project": "CX",
        "name": "Missing Runbook",
        "url": "https://example.com/missing"
    }

    result = check_runbook(runbook)

    assert result["result"] == "FAILED"
    assert result["http_status"] == 404


def test_connection_failure(monkeypatch):
    def mock_get(*args, **kwargs):
        raise requests.exceptions.ConnectionError()

    monkeypatch.setattr("validator.requests.get", mock_get)

    runbook = {
        "project": "LMC",
        "name": "Connection Test",
        "url": "https://example.com"
    }

    result = check_runbook(runbook)

    assert result["result"] == "FAILED"
    assert result["details"] == "Connection failed"


def test_invalid_url_does_not_make_request(monkeypatch):
    def mock_get(*args, **kwargs):
        pytest.fail("Invalid URL should not trigger a request")

    monkeypatch.setattr("validator.requests.get", mock_get)

    runbook = {
        "project": "RF",
        "name": "Invalid Test",
        "url": "invalid-url"
    }

    result = check_runbook(runbook)

    assert result["result"] == "FAILED"


def test_load_runbooks():
    data = [
        {
            "project": "RF",
            "name": "Test",
            "url": "https://example.com"
        }
    ]

    path = Path("test_runbooks.json")
    path.write_text(json.dumps(data), encoding="utf-8")

    try:
        assert len(load_runbooks(path)) == 1
    finally:
        path.unlink()


def test_generate_reports(tmp_path, monkeypatch):
    import validator

    monkeypatch.setattr(validator, "OUTPUT_DIR", tmp_path)

    results = [
        {
            "project": "RF",
            "name": "Test",
            "url": "https://example.com",
            "http_status": 200,
            "result": "VALID",
            "details": "URL accessible"
        }
    ]

    csv_path, json_path = generate_reports(results)

    assert csv_path.exists()
    assert json_path.exists()

    saved_data = json.loads(json_path.read_text(encoding="utf-8"))
    assert saved_data[0]["result"] == "VALID"
