"""Reparaciones de la API tras la prueba en deploy (2026-11-28).

R1 body inválido → 422 VALIDACION; R2 entradas vacías/inexistentes → 422/404;
R3 modo y cuerpo persistidos; R4 descripciones humanas; R6 jobs sin credenciales
→ 503; R7 CSV respeta filtros.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.persistence_repos import CacheVTDoble, RepositorioAnalisisDoble

HDR = {"X-API-Key": "test-key"}


@pytest.fixture
def client() -> TestClient:
    os.environ["API_KEY"] = "test-key"
    app = create_app()
    app.state.repo = RepositorioAnalisisDoble()
    app.state.cache_vt = CacheVTDoble()
    return TestClient(app)


def test_r1_body_modo_invalido_da_422(client: TestClient) -> None:
    r = client.post("/api/analyses", json={"modo": "xx"}, headers=HDR)
    assert r.status_code == 422
    assert r.json()["error"]["codigo"] == "VALIDACION"


def test_r1_json_malformado_da_422(client: TestClient) -> None:
    r = client.post(
        "/api/analyses",
        content=b"{no-json",
        headers={**HDR, "Content-Type": "application/json"},
    )
    assert r.status_code == 422
    assert r.json()["error"]["codigo"] == "VALIDACION"


def test_r2_pegar_vacio_da_422(client: TestClient) -> None:
    r = client.post("/api/analyses", json={"modo": "pegar"}, headers=HDR)
    assert r.status_code == 422
    assert r.json()["error"]["codigo"] == "VALIDACION"


def test_r2_muestra_inexistente_da_404(client: TestClient) -> None:
    r = client.post(
        "/api/analyses",
        json={"modo": "muestra", "muestra": "no_existe"},
        headers=HDR,
    )
    assert r.status_code == 404
    assert r.json()["error"]["codigo"] == "NO_ENCONTRADO"


def test_r3_muestra_persiste_modo_y_cuerpo(client: TestClient) -> None:
    r = client.post(
        "/api/analyses",
        json={"modo": "muestra", "muestra": "malicious"},
        headers=HDR,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["modo"] == "muestra"
    assert body["correo"]["cuerpo_enmascarado"] != ""
    # GET debe devolver lo mismo que el POST
    g = client.get(f"/api/analyses/{body['id']}", headers=HDR).json()
    assert g["modo"] == "muestra"
    assert g["correo"]["cuerpo_enmascarado"] != ""


def test_r4_indicadores_tienen_descripcion_humana(client: TestClient) -> None:
    r = client.post(
        "/api/analyses",
        json={"modo": "muestra", "muestra": "malicious"},
        headers=HDR,
    )
    indicadores = r.json()["resultado"]["indicadores"]
    assert indicadores, "malicious debe reportar indicadores"
    for ind in indicadores:
        assert ind["descripcion"] != ind["codigo"], ind


def test_r4_describe_terminos_y_deja_frases_del_agente() -> None:
    from src.api.indicadores import describir_indicador

    assert '"premio"' in describir_indicador("termino:premio")
    assert describir_indicador("Remitente suplanta al banco") == "Remitente suplanta al banco"


def test_r6_jobs_sin_credenciales_da_503(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # raíz vacía: sin token.json ni credenciales.json (ni en /etc/secrets)
    monkeypatch.setattr("src.gmail_integration.gmail_auth._RAIZ", str(tmp_path))
    r = client.post("/api/jobs/gmail/run", headers=HDR)
    assert r.status_code == 503
    assert r.json()["error"]["codigo"] == "SERVICIO_NO_DISPONIBLE"


def test_ruta_secreto_encuentra_el_archivo_en_la_raiz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.gmail_integration.gmail_auth import ruta_secreto

    monkeypatch.setattr("src.gmail_integration.gmail_auth._RAIZ", str(tmp_path))
    (tmp_path / "token.json").write_text("{}")
    assert ruta_secreto("token.json") == str(tmp_path / "token.json")


def test_r7_csv_respeta_filtro_veredicto(client: TestClient) -> None:
    client.post(
        "/api/analyses", json={"modo": "muestra", "muestra": "malicious"}, headers=HDR
    )
    client.post(
        "/api/analyses", json={"modo": "muestra", "muestra": "benign"}, headers=HDR
    )
    r = client.get(
        "/api/analyses/export.csv", params={"veredicto": "malicioso"}, headers=HDR
    )
    assert r.status_code == 200
    assert "malicioso" in r.text
    assert "sin_indicadores" not in r.text


def test_lista_de_analisis_devuelve_los_mas_recientes_primero(client: TestClient) -> None:
    for muestra in ("benign", "malicious"):
        client.post("/api/analyses", json={"modo": "muestra", "muestra": muestra}, headers=HDR)
    items = client.get("/api/analyses", headers=HDR).json()["items"]
    fechas = [i["creado_en"] for i in items]
    assert fechas == sorted(fechas, reverse=True)
