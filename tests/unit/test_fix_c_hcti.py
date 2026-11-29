"""Bloque C: el screenshot HCTI debe llegar al ticket y sus fallos deben verse (TDD)."""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.persistence_repos import CacheVTDoble, RepositorioAnalisisDoble
from src.level2_agent.models import PhishingReport

HDR = {"X-API-Key": "test-key"}


def test_sin_credenciales_avisa_con_warning(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    from src.level2_agent.screenshots import generar_screenshot

    monkeypatch.delenv("HCTI_API_ID", raising=False)
    monkeypatch.delenv("HCTI_API_KEY", raising=False)
    with caplog.at_level(logging.WARNING):
        assert generar_screenshot("<html>x</html>") is None
    assert any("HCTI" in r.message and r.levelno >= logging.WARNING for r in caplog.records)


def test_html_para_captura_usa_texto_si_no_hay_html() -> None:
    from src.level2_agent.screenshots import html_para_captura

    assert html_para_captura("<b>hola</b>", "ignorado") == "<b>hola</b>"
    assert html_para_captura("", "a <script> b") == "<pre>a &lt;script&gt; b</pre>"
    assert html_para_captura("", "  ") == ""


def test_ticket_incrusta_la_imagen_con_markup_de_jira(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.level2_agent.acciones import EntradaAcciones, ejecutar_acciones
    from src.level2_agent.acciones.ejecutor import _procesados
    from src.level2_agent.acciones.gmail_adapter import GmailAdapter
    from src.level2_agent.acciones.jira_adapter import JiraAdapter, ResultadoJira

    monkeypatch.delenv("MONGODB_ATLAS_CLUSTER_URI", raising=False)
    monkeypatch.setenv("ACCIONES_DRY_RUN", "false")
    monkeypatch.setenv("HCTI_API_ID", "i")
    monkeypatch.setenv("HCTI_API_KEY", "k")
    _procesados.clear()
    report = PhishingReport(
        resumen="r", analisis_tecnico="t", indicadores_phishing=["spf_fail"],
        es_phishing=True, nivel_severidad="Alto", justificacion_veredicto="j",
        veredicto="malicioso",
    )
    entrada = EntradaAcciones(
        veredicto="malicioso", nivel_severidad="Alto", message_id="c-img-1",
        remitente="a@b.co", asunto="s", reporte=report, origen="gmail",
        html_body="<p>x</p>",
    )
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"url": "https://hcti.io/v1/image/t.png"}
    jira = MagicMock(spec=JiraAdapter)
    jira.buscar_por_huella.return_value = None
    jira.crear_ticket.return_value = ResultadoJira(exito=True, issue_key="SCRUM-1")
    with patch("src.level2_agent.screenshots.hcti_adapter.httpx.post", return_value=resp):
        ejecutar_acciones(entrada, gmail=MagicMock(spec=GmailAdapter), jira=jira,
                          ahora=datetime.now(tz=UTC))
    descripcion = jira.crear_ticket.call_args[0][0]["fields"]["description"]
    assert "!https://hcti.io/v1/image/t.png!" in descripcion


def test_api_pasa_el_html_del_correo_al_ejecutor(monkeypatch: pytest.MonkeyPatch) -> None:
    capturado: list[object] = []

    def falso(entrada: object, **_: object) -> SimpleNamespace:
        capturado.append(entrada)
        return SimpleNamespace(ticket_key=None, acciones=[])

    monkeypatch.setattr("src.level2_agent.acciones.ejecutor.ejecutar_acciones", falso)
    monkeypatch.setattr("src.level2_agent.acciones.jira_adapter.JiraReal", lambda: object())
    os.environ["API_KEY"] = "test-key"
    app = create_app()
    app.state.repo = RepositorioAnalisisDoble()
    app.state.cache_vt = CacheVTDoble()
    r = TestClient(app).post(
        "/api/analyses",
        json={"modo": "muestra", "muestra": "malicious", "dry_run": False},
        headers=HDR,
    )
    assert r.status_code == 201
    assert capturado, "el ejecutor no fue invocado"
    assert capturado[0].html_body.strip() != ""  # type: ignore[attr-defined]
