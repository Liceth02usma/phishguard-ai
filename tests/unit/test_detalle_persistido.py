"""El detalle del análisis se persiste y se devuelve completo en GET, listado y PATCH.

Antes, POST devolvía indicadores/URLs/resumen pero GET los devolvía vacíos porque
el documento persistido no guardaba el resultado.
"""

from __future__ import annotations

import os
from typing import Any

import pytest
from fastapi.testclient import TestClient
from src.api.analisis_conversor import (
    _detalle_persistible,
    persistido_a_response,
)
from src.api.app import create_app
from src.api.persistence_repos import CacheVTDoble, RepositorioAnalisisDoble

HDR = {"X-API-Key": "test-key"}
CAMPOS_RICOS = ("resumen", "analisis_tecnico", "justificacion_veredicto")


@pytest.fixture
def client() -> TestClient:
    os.environ["API_KEY"] = "test-key"
    app = create_app()
    app.state.repo = RepositorioAnalisisDoble()
    app.state.cache_vt = CacheVTDoble()
    return TestClient(app)


def _post_malicious(client: TestClient) -> dict[str, Any]:
    r = client.post(
        "/api/analyses", json={"modo": "muestra", "muestra": "malicious"}, headers=HDR
    )
    assert r.status_code == 201
    datos: dict[str, Any] = r.json()
    return datos


def _assert_rico(res: dict[str, Any]) -> None:
    r = res["resultado"]
    for campo in CAMPOS_RICOS:
        assert r[campo], f"{campo} vacío"
    assert r["indicadores"], "indicadores vacíos"
    assert r["urls"], "urls vacías"
    assert isinstance(r["score_genetico"], int), "score_genetico no numérico"


def test_get_por_id_devuelve_detalle_igual_al_post(client: TestClient) -> None:
    post = _post_malicious(client)
    get: dict[str, Any] = client.get(f"/api/analyses/{post['id']}", headers=HDR).json()
    _assert_rico(get)
    for campo in CAMPOS_RICOS:
        assert get["resultado"][campo] == post["resultado"][campo]
    assert get["resultado"]["indicadores"] == post["resultado"]["indicadores"]


def test_listado_devuelve_detalle(client: TestClient) -> None:
    post = _post_malicious(client)
    items: list[dict[str, Any]] = client.get("/api/analyses?limite=5", headers=HDR).json()["items"]
    item = next(i for i in items if i["id"] == post["id"])
    _assert_rico(item)


def test_patch_feedback_conserva_detalle(client: TestClient) -> None:
    post = _post_malicious(client)
    r = client.patch(
        f"/api/analyses/{post['id']}/feedback",
        json={"feedback": "confirmado"},
        headers=HDR,
    )
    assert r.status_code == 200
    _assert_rico(r.json())
    assert r.json()["retroalimentacion"] == "confirmado"


def test_documento_viejo_sin_resultado_sigue_convirtiendose() -> None:
    doc = {
        "message_id": "viejo-1",
        "origen": "api",
        "modo": "produccion",
        "correo_enmascarado": {"remitente": "a@b.com", "asunto": "Hola"},
        "score_final": 14,
        "ruta": "heuristica",
        "veredicto": "sin_indicadores",
        "nivel_severidad": "Bajo",
    }
    res = persistido_a_response(doc)
    assert res.resultado.score == 14
    assert res.resultado.indicadores == []


def test_detalle_persistible_enmascara_pii() -> None:
    from src.api.schemas.analisis import ResultadoResponse

    resultado = ResultadoResponse(
        score=60,
        ruta="ia",
        es_phishing=True,
        veredicto="sospechoso",
        nivel_severidad="Medio",
        resumen="Contactar a victima@ejemplo.com para validar.",
        analisis_tecnico="Sin cambios.",
        justificacion_veredicto="Sin cambios.",
    )
    detalle = _detalle_persistible(resultado)
    assert "victima@ejemplo.com" not in str(detalle)
    assert detalle["analisis_tecnico"] == "Sin cambios."
