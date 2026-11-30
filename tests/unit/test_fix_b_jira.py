"""Bloque B: tickets Jira (TDD). Dry-run no bloquea, fallos se reintentan y se ven."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
from src.level2_agent.acciones import EntradaAcciones, ejecutar_acciones
from src.level2_agent.acciones.ejecutor import _procesados
from src.level2_agent.acciones.gmail_adapter import GmailAdapter
from src.level2_agent.acciones.jira_adapter import JiraAdapter, JiraReal, ResultadoJira
from src.level2_agent.models import PhishingReport


@pytest.fixture(autouse=True)
def _aislar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MONGODB_ATLAS_CLUSTER_URI", raising=False)
    monkeypatch.delenv("HCTI_API_ID", raising=False)
    _procesados.clear()


def _entrada(msg_id: str) -> EntradaAcciones:
    reporte = PhishingReport(
        resumen="r", analisis_tecnico="t", indicadores_phishing=["spf_fail"],
        es_phishing=True, nivel_severidad="Alto", justificacion_veredicto="j",
        veredicto="malicioso",
    )
    return EntradaAcciones(
        veredicto="malicioso", nivel_severidad="Alto", message_id=msg_id,
        remitente="a@b.co", asunto="s", reporte=reporte, origen="gmail",
    )


def _jira(exito: bool = True) -> MagicMock:
    jira = MagicMock(spec=JiraAdapter)
    jira.buscar_por_huella.return_value = None
    jira.crear_ticket.return_value = ResultadoJira(
        exito=exito, issue_key="SCRUM-1" if exito else "", error="" if exito else "400 campo"
    )
    return jira


def _ejecutar(entrada: EntradaAcciones, jira: MagicMock) -> object:
    return ejecutar_acciones(entrada, gmail=MagicMock(spec=GmailAdapter), jira=jira,
                             ahora=datetime.now(tz=UTC))


def test_dry_run_no_bloquea_la_ejecucion_posterior(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACCIONES_DRY_RUN", "true")
    _ejecutar(_entrada("b-dry"), _jira())
    monkeypatch.setenv("ACCIONES_DRY_RUN", "false")
    jira = _jira()
    resultado = _ejecutar(_entrada("b-dry"), jira)
    jira.crear_ticket.assert_called_once()
    assert resultado.ticket_key == "SCRUM-1"  # type: ignore[attr-defined]


def test_un_fallo_de_jira_se_reintenta_en_la_siguiente_pasada(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ACCIONES_DRY_RUN", "false")
    _ejecutar(_entrada("b-fallo"), _jira(exito=False))
    jira = _jira()
    _ejecutar(_entrada("b-fallo"), jira)
    jira.crear_ticket.assert_called_once()


def test_un_fallo_de_jira_deja_un_warning_con_el_motivo(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("ACCIONES_DRY_RUN", "false")
    with caplog.at_level(logging.WARNING):
        _ejecutar(_entrada("b-log"), _jira(exito=False))
    assert any("400 campo" in r.getMessage() and r.levelno >= logging.WARNING
               for r in caplog.records)


def test_proyecto_y_tipo_se_leen_en_tiempo_de_ejecucion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACCIONES_DRY_RUN", "false")
    monkeypatch.setenv("JIRA_PROYECTO", "SOC")
    monkeypatch.setenv("JIRA_TIPO_TICKET", "Incidente")
    jira = _jira()
    _ejecutar(_entrada("b-env"), jira)
    campos = jira.crear_ticket.call_args[0][0]["fields"]
    assert campos["project"]["key"] == "SOC"
    assert campos["issuetype"]["name"] == "Incidente"


def test_el_ticket_lleva_la_huella_como_label(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ACCIONES_DRY_RUN", "false")
    jira = _jira()
    resultado = _ejecutar(_entrada("b-label"), jira)
    labels = jira.crear_ticket.call_args[0][0]["fields"]["labels"]
    assert labels == [f"huella-{resultado.huella_campaña}"]  # type: ignore[attr-defined]


def test_buscar_por_huella_usa_jql_valido_de_labels(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JIRA_INSTANCE_URL", "https://x.atlassian.net")
    monkeypatch.setenv("JIRA_USER_EMAIL", "u@x.co")
    monkeypatch.setenv("JIRA_API_TOKEN", "t")
    resp = MagicMock()
    resp.json.return_value = {"issues": [{"key": "SCRUM-9"}]}
    with patch("requests.get", return_value=resp) as get:
        assert JiraReal().buscar_por_huella("abc123") == "SCRUM-9"
    url = get.call_args.args[0]
    jql = get.call_args.kwargs["params"]["jql"]
    assert url.endswith("/rest/api/3/search/jql")
    assert 'labels = "huella-abc123"' in jql and "cf[" not in jql


def test_la_descripcion_explica_por_que_es_peligroso(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.api.indicadores import DESCRIPCIONES_INDICADORES

    monkeypatch.setenv("ACCIONES_DRY_RUN", "false")
    entrada = _entrada("b-porque")
    entrada.reporte.justificacion_veredicto = "Pide dinero para reclamar un premio falso"
    entrada.reporte.indicadores_phishing = ["asunto_premio"]
    jira = _jira()
    _ejecutar(entrada, jira)
    descripcion = jira.crear_ticket.call_args[0][0]["fields"]["description"]
    assert "Por qué se considera peligroso" in descripcion
    assert "Pide dinero para reclamar un premio falso" in descripcion
    assert DESCRIPCIONES_INDICADORES["asunto_premio"] in descripcion
    assert "malicioso" in descripcion and "Alto" in descripcion
