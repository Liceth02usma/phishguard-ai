"""Reenvíos: el clasificador de texto usa el asunto original y no el "Fwd:"."""

from __future__ import annotations

from src.level2_agent.models import EmailData
from src.level3_logic.modelo import cargar_modelo, predecir
from src.level3_logic.reenvio import desenvolver_reenvio
from src.level3_logic.scoring.motor import texto_para_clasificador

_GITHUB_REENVIADO = EmailData(
    subject="Fwd: [GitHub] Invitation to collaborate on phishguard-ai",
    textBody=(
        "---------- Forwarded message ---------\n"
        "De: GitHub <notifications@github.com>\n"
        "Subject: [GitHub] Invitation to collaborate on phishguard-ai\n\n"
        "Hi! You have been invited to collaborate on this repository.\n"
        "https://github.com/org/phishguard-ai/invitations/123456789\n"
    ),
)

_PHISHING_REENVIADO = EmailData(
    subject="Fwd: URGENTE verifique su cuenta",
    textBody=(
        "---------- Forwarded message ---------\n"
        "From: PayPal Security <alert@evil-paypa1.ru>\n"
        "Subject: URGENTE: su cuenta será bloqueada hoy\n\n"
        "Su cuenta será suspendida. Ingrese su password y tarjeta de crédito "
        "inmediatamente en https://bit.ly/robar123\n"
    ),
)


def test_desenvolver_reenvio_gmail_es() -> None:
    info = desenvolver_reenvio(
        "Fwd: Invitación",
        "---------- Forwarded message ---------\n"
        "De: GitHub <notifications@github.com>\nSubject: [GitHub] Invitation\n",
        "",
    )
    assert info.es_reenviado is True
    assert info.remitente_dominio == "github.com"
    assert info.asunto_original == "[GitHub] Invitation"


def test_texto_usa_asunto_original() -> None:
    texto = texto_para_clasificador(_GITHUB_REENVIADO)
    assert texto.startswith("[GitHub] Invitation to collaborate")
    assert "Fwd:" not in texto.splitlines()[0]


def test_texto_agrega_urls_que_no_estan_en_el_cuerpo() -> None:
    ed = EmailData(subject="Aviso", textBody="Ver enlace", urls=["https://x.example/a"])
    assert texto_para_clasificador(ed).endswith("https://x.example/a")


def test_texto_usa_html_si_no_hay_texto_plano() -> None:
    ed = EmailData(subject="Aviso", htmlBody="<p>Hola <b>equipo</b></p>")
    assert "equipo" in texto_para_clasificador(ed)


def test_github_reenviado_no_cae_en_maliciosa() -> None:
    # El modelo se entrenó en español: un correo legítimo en inglés puede ir a la zona gris
    # (lo revisa el agente), pero nunca al extremo malicioso.
    assert predecir(cargar_modelo(), texto_para_clasificador(_GITHUB_REENVIADO)).score <= 75


def test_phishing_reenviado_sigue_detectandose() -> None:
    assert predecir(cargar_modelo(), texto_para_clasificador(_PHISHING_REENVIADO)).score > 75
