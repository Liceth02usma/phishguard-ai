"""Regresión: un correo 'Crítico' no debe hacer fallar EntradaAcciones.

Antes, el fallo disparaba el fallback del poller, que movía el correo real
a 'Phishing Alertas' aunque ACCIONES_DRY_RUN=true.
"""

from __future__ import annotations

from src.gmail_integration.gmail_poller import _severidad_para_acciones
from src.level2_agent.acciones.modelos import EntradaAcciones
from src.level2_agent.agent import analyze_email
from src.level2_agent.models import EmailData


def test_critico_con_tilde_se_normaliza() -> None:
    assert _severidad_para_acciones("Crítico") == "Critico"
    assert _severidad_para_acciones("Alto") == "Alto"


def test_entrada_acciones_acepta_reporte_critico() -> None:
    ed = EmailData(
        subject="Verifique su acceso",
        recipient="victim@gmail.com",
        textBody="Su cuenta será suspendida hoy. Verifique su acceso: http://198.51.100.23/login",
        htmlBody="",
        headers='{"from": "attacker@evil.com", "date": "Mon, 01 Jan 2026 03:00:00 +0000"}',
    )
    rep = analyze_email(ed)
    assert rep.nivel_severidad == "Crítico"
    EntradaAcciones(
        veredicto=rep.veredicto,  # type: ignore[arg-type]
        nivel_severidad=_severidad_para_acciones(rep.nivel_severidad),  # type: ignore[arg-type]
        message_id="m1",
        remitente="attacker@evil.com",
        asunto="Verifique su acceso",
        urls=[],
        reporte=rep,
        origen="gmail",
        html_body="",
    )
