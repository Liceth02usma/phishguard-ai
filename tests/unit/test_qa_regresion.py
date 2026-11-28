"""Regresiones de la prueba adversaria (QA 2026-11-28).

Cada prueba fija un hallazgo corregido: enmascarado O(n), tope de tamaño en
pegar, JSON anidado, id único, escape CSV con TAB/CR, EML inválido, 404 con
envelope y límite de página.
"""

from __future__ import annotations

import os
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.csv_export import _escapar_celda
from src.api.persistence_repos import CacheVTDoble, RepositorioAnalisisDoble
from src.level2_agent.normalizacion.enmascarado import enmascarar_texto

HDR = {"X-API-Key": "test-key"}
P = "/api/analyses"


@pytest.fixture
def client() -> TestClient:
    os.environ["API_KEY"] = "test-key"
    app = create_app()
    app.state.repo = RepositorioAnalisisDoble()
    app.state.cache_vt = CacheVTDoble()
    return TestClient(app, raise_server_exceptions=False)


def test_enmascarado_texto_largo_sin_arroba_es_rapido() -> None:
    t0 = time.perf_counter()
    enmascarar_texto("A" * 200_000)
    assert time.perf_counter() - t0 < 1.0


def test_enmascarado_sigue_enmascarando_correos_y_tarjetas() -> None:
    salida = enmascarar_texto("escriba a juan.perez@empresa.com o 4111 1111 1111 1111")
    assert "juan.perez@empresa.com" not in salida
    assert "j***@empresa.com" in salida
    assert "[NÚMERO_OCULTO]" in salida
    assert enmascarar_texto(salida) == salida  # idempotente


def test_pegar_asunto_demasiado_largo_es_422(client: TestClient) -> None:
    r = client.post(P, json={"modo": "pegar", "subject": "A" * 999, "text": "x"}, headers=HDR)
    assert r.status_code == 422
    assert r.json()["error"]["codigo"] == "VALIDACION"


def test_pegar_cuerpo_sobre_el_tope_es_413(client: TestClient) -> None:
    r = client.post(P, json={"modo": "pegar", "text": "A" * 20_001}, headers=HDR)
    assert r.status_code == 413


def test_pegar_body_crudo_mayor_a_1mb_es_413(client: TestClient) -> None:
    r = client.post(P, json={"modo": "pegar", "text": "B" * 1_100_000}, headers=HDR)
    assert r.status_code == 413


def test_json_anidado_responde_422_no_500(client: TestClient) -> None:
    cuerpo = ("[" * 2000 + "]" * 2000).encode()
    r = client.post(P, content=cuerpo, headers={**HDR, "Content-Type": "application/json"})
    assert r.status_code == 422
    assert r.json()["error"]["codigo"] == "VALIDACION"


def test_ids_de_analisis_no_colisionan(client: TestClient) -> None:
    ids = {
        client.post(P, json={"modo": "pegar", "text": f"correo {i}"}, headers=HDR).json()["id"]
        for i in range(5)
    }
    assert len(ids) == 5


def test_csv_escapa_formula_precedida_de_tab_o_retorno() -> None:
    assert _escapar_celda("\t=cmd|' /c calc'!A1").startswith("'")
    assert _escapar_celda("\r=1+1").startswith("'")
    assert _escapar_celda("=HYPERLINK(1)").startswith("'")
    assert _escapar_celda("hola") == "hola"


def test_eml_basura_o_vacio_es_422(client: TestClient) -> None:
    basura = {"archivo": ("x.eml", b"\x00\xff" * 300, "message/rfc822")}
    vacio = {"archivo": ("x.eml", b"", "message/rfc822")}
    for archivo in (basura, vacio):
        r = client.post(P, data={"modo": "eml"}, files=archivo, headers=HDR)
        assert r.status_code == 422, r.text


def test_ruta_inexistente_usa_envelope(client: TestClient) -> None:
    r = client.get("/api/no-existe", headers=HDR)
    assert r.status_code == 404
    assert r.json()["error"]["codigo"] == "NO_ENCONTRADO"


def test_pagina_fuera_de_tope_es_422(client: TestClient) -> None:
    r = client.get(P, params={"pagina": 10_001}, headers=HDR)
    assert r.status_code == 422


def test_orden_ya_no_se_acepta_como_filtro(client: TestClient) -> None:
    r: Any = client.get(P, params={"orden": "fecha"}, headers=HDR)
    assert r.status_code == 200
