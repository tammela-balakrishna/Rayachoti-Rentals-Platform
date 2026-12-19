"""Isolated tests for secure Supabase Auth HTTPS verification and failures."""

import logging
import ssl
import uuid
from pathlib import Path

import certifi
import httpx
import pytest
from fastapi import HTTPException

from app.config import settings
from app.services import supabase_auth


@pytest.fixture(autouse=True)
def configured_auth(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_PUBLISHABLE_KEY", "publishable-test-only")
    supabase_auth._auth_tls_context.cache_clear()
    yield
    supabase_auth._auth_tls_context.cache_clear()


def test_auth_tls_independent_of_database_ca(monkeypatch, tmp_path):
    # Reproduce a DB-only SSL_CERT_FILE without accessing production or the network.
    # A single CA is sufficient to model a database-specific trust file.
    bundle = Path(certifi.where()).read_text()
    first = bundle.split("-----END CERTIFICATE-----", 1)[0] + "-----END CERTIFICATE-----\n"
    path = tmp_path / "db-ca.pem"
    path.write_text(first)
    monkeypatch.setenv("SSL_CERT_FILE", str(path))
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    db_only = ssl.create_default_context()
    assert db_only.cert_store_stats()["x509_ca"] >= 1
    auth = supabase_auth._auth_tls_context()
    public = ssl.create_default_context(cafile=certifi.where())
    assert auth.check_hostname and auth.verify_mode == ssl.CERT_REQUIRED
    assert auth.get_ca_certs(binary_form=True) == public.get_ca_certs(binary_form=True)
    assert auth.cert_store_stats()["x509_ca"] > db_only.cert_store_stats()["x509_ca"]


def mock_transport(monkeypatch, handler):
    original = httpx.AsyncClient

    def client_factory(**kwargs):
        assert kwargs["verify"] is supabase_auth._auth_tls_context()
        assert kwargs["verify"].check_hostname
        assert kwargs["follow_redirects"] is False
        return original(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(supabase_auth.httpx, "AsyncClient", client_factory)


@pytest.mark.asyncio
async def test_valid_identity_and_headers(monkeypatch):
    identity = uuid.uuid4()

    def handler(request):
        assert str(request.url) == "https://example.supabase.co/auth/v1/user"
        assert request.headers["Authorization"] == "Bearer token-test-only"
        assert request.headers["apikey"] == "publishable-test-only"
        return httpx.Response(200, json={
            "id": str(identity), "email": "USER@example.test",
            "role": "authenticated", "email_confirmed_at": "2026-01-01T00:00:00Z"
        })

    mock_transport(monkeypatch, handler)
    assert await supabase_auth.verify_supabase_user("token-test-only") == (identity, "user@example.test")


@pytest.mark.asyncio
@pytest.mark.parametrize("upstream_status,expected", [(401,401),(403,401),(429,503),(502,503),(503,503)])
async def test_auth_status_and_safe_logging(monkeypatch, caplog, upstream_status, expected):
    mock_transport(monkeypatch, lambda request: httpx.Response(
        upstream_status, json={"detail": "sensitive upstream body"}
    ))
    with caplog.at_level(logging.WARNING), pytest.raises(HTTPException) as error:
        await supabase_auth.verify_supabase_user("token-test-only")
    assert error.value.status_code == expected
    if expected == 503:
        assert f"upstream HTTP status={upstream_status}" in caplog.text
    assert "token-test-only" not in caplog.text
    assert "publishable-test-only" not in caplog.text
    assert "sensitive upstream body" not in caplog.text


@pytest.mark.asyncio
async def test_tls_failure_logged_without_credentials(monkeypatch, caplog):
    def handler(request):
        try:
            raise ssl.SSLCertVerificationError("certificate failure")
        except ssl.SSLCertVerificationError as cause:
            raise httpx.ConnectError("private request details", request=request) from cause

    mock_transport(monkeypatch, handler)
    with caplog.at_level(logging.WARNING), pytest.raises(HTTPException) as error:
        await supabase_auth.verify_supabase_user("token-test-only")
    assert error.value.status_code == 503
    assert "error_type=ConnectError tls_certificate_error=True" in caplog.text
    assert "private request details" not in caplog.text
    assert "token-test-only" not in caplog.text
