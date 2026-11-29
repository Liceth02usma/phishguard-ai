"""Bloque A: el sistema no debe inventar destinatarios (TDD, pruebas primero)."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.eml_parser import parsear_eml
from src.api.imagen_extractor import PROMPT_EXTRACCION_CORREO
from src.api.persistence_repos import CacheVTDoble, RepositorioAnalisisDoble
from src.level2_agent.normalizacion import _destinatario_limpio

HDR = {"X-API-Key": "test-key"}


def test_varios_to_toma_el_primero_no_el_ultimo() -> None:
    assert _destinatario_limpio("Ana <ana@x.co>, Beto <beto@y.co>") == "ana@x.co"


def test_to_vacio_o_basura_da_cadena_vacia() -> None:
    assert _destinatario_limpio("") == ""
    assert _destinatario_limpio("undisclosed-recipients:;") == ""


def test_eml_con_varios_to_devuelve_el_primero() -> None:
    eml = b"From: a@x.co\r\nTo: Ana <ana@x.co>, Beto <beto@y.co>\r\nSubject: s\r\n\r\ncuerpo"
    assert parsear_eml(eml).destinatario == "ana@x.co"


def test_eml_solo_con_cc_no_toma_el_cc_como_destinatario() -> None:
    eml = b"From: a@x.co\r\nCc: otro@y.co\r\nSubject: s\r\n\r\ncuerpo"
    assert parsear_eml(eml).destinatario == ""


def test_prompt_vision_solo_lee_para_y_prohibe_inventar() -> None:
    regla = PROMPT_EXTRACCION_CORREO.split('2) "destinatario"')[1].split("3) ")[0]
    assert '/ "Cc"' not in regla and "Bcc" not in regla  # Cc ya no es fuente válida
    assert "ignora cc" in regla.lower()
    assert "no inventes" in regla.lower()


def test_pegar_sin_to_no_inyecta_el_remitente_como_destinatario(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    capturado: list[object] = []

    def falso(email_data: object) -> None:
        capturado.append(email_data)
        raise RuntimeError("corta el pipeline")

    monkeypatch.setattr("src.level2_agent.agent.analyze_email", falso)
    os.environ["API_KEY"] = "test-key"
    app = create_app()
    app.state.repo = RepositorioAnalisisDoble()
    app.state.cache_vt = CacheVTDoble()
    TestClient(app, raise_server_exceptions=False).post(
        "/api/analyses",
        json={"modo": "pegar", "from": "estafa@malo.com", "subject": "x", "text": "hola"},
        headers=HDR,
    )
    assert capturado, "analyze_email no fue invocado"
    assert capturado[0].recipient == ""  # type: ignore[attr-defined]
