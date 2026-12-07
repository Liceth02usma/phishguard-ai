"""Cuentas Gmail por usuario (MVP): cifrado, firma de estado y rutas /api/cuentas/google."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
import requests
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.gmail_integration import cuentas_google as gg


@pytest.fixture
def entorno(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """OAuth configurado, sin MongoDB (almacén en memoria) y sin API key."""
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "secreto")
    redirect = "https://testserver/api/cuentas/google/callback"
    monkeypatch.setenv("GOOGLE_OAUTH_REDIRECT_URI", redirect)
    monkeypatch.setenv("FRONT_URL", "https://front.test")
    monkeypatch.setenv("TOKEN_CIFRADO_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("MONGODB_ATLAS_CLUSTER_URI", "")
    monkeypatch.setenv("API_KEY", "")
    gg.reiniciar_almacen_memoria()
    yield
    gg.reiniciar_almacen_memoria()


@pytest.fixture
def cliente(entorno: None) -> TestClient:
    return TestClient(create_app(), base_url="https://testserver")


def test_refresh_token_se_guarda_cifrado(entorno: None) -> None:
    gg.guardar_cuenta("ana@example.com", "refresh-en-claro")
    assert "refresh-en-claro" not in gg._memoria["ana@example.com"]
    assert gg.obtener_refresh_token("ana@example.com") == "refresh-en-claro"


def test_estado_manipulado_se_rechaza(entorno: None) -> None:
    token = gg.firmar("estado", {"n": "abc"})
    assert gg.verificar("estado", token) == {"n": "abc"}
    assert gg.verificar("estado", token[:-2] + "xx") is None
    # Una firma de otra sal (p. ej. la de sesión) no vale como estado.
    assert gg.verificar("estado", gg.firmar("sesion", {"n": "abc"})) is None


def test_login_sin_configuracion_devuelve_503(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GOOGLE_OAUTH_CLIENT_ID")
    assert cliente.get("/api/cuentas/google/login", follow_redirects=False).status_code == 503


def test_login_redirige_a_google_con_estado(cliente: TestClient) -> None:
    r = cliente.get("/api/cuentas/google/login", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"].startswith("https://accounts.google.com/")
    assert "state=" in r.headers["location"]
    assert "pg_estado" in r.headers["set-cookie"]


def test_callback_con_estado_invalido_vuelve_al_front_con_error(cliente: TestClient) -> None:
    r = cliente.get("/api/cuentas/google/callback?code=x&state=falso", follow_redirects=False)
    assert r.headers["location"] == "https://front.test?gmail=error"


def test_callback_feliz_guarda_cuenta_y_abre_sesion(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def intercambio(code: str) -> str:
        gg.guardar_cuenta("ana@example.com", "refresh")
        return "ana@example.com"

    monkeypatch.setattr(gg, "intercambiar_codigo", intercambio)
    nonce = "n-123"
    cliente.cookies.set("pg_estado", nonce)
    state = gg.firmar("estado", {"n": nonce})
    r = cliente.get(f"/api/cuentas/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"] == "https://front.test?gmail=conectado"
    assert "pg_cuenta" in r.headers["set-cookie"]

    yo = cliente.get("/api/cuentas/google/yo").json()
    assert yo == {"conectada": True, "email": "ana@example.com"}


def test_yo_sin_sesion_no_conectada(cliente: TestClient) -> None:
    assert cliente.get("/api/cuentas/google/yo").json() == {"conectada": False, "email": None}


def test_analizar_sin_sesion_da_401(cliente: TestClient) -> None:
    assert cliente.post("/api/cuentas/google/analizar").status_code == 401


def test_analizar_con_sesion_inicia_ciclo(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    llamadas: list[str] = []
    def _analizar(email: str) -> int:
        llamadas.append(email)
        return 0

    monkeypatch.setattr(gg, "analizar_cuenta", _analizar)
    gg.guardar_cuenta("ana@example.com", "refresh")
    cliente.cookies.set("pg_cuenta", gg.firmar("sesion", {"email": "ana@example.com"}))
    r = cliente.post("/api/cuentas/google/analizar")
    assert r.status_code == 202
    assert llamadas == ["ana@example.com"]


def test_desconectar_revoca_y_borra(cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    revocados: list[Any] = []
    monkeypatch.setattr(requests, "post", lambda url, params, timeout: revocados.append(params))
    gg.guardar_cuenta("ana@example.com", "refresh")
    cliente.cookies.set("pg_cuenta", gg.firmar("sesion", {"email": "ana@example.com"}))
    r = cliente.delete("/api/cuentas/google")
    assert r.status_code == 204
    assert revocados == [{"token": "refresh"}]
    assert gg.obtener_refresh_token("ana@example.com") is None
