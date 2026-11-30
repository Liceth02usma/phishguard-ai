"""Tests unitarios para reenvío de correos, dominios confiables y calibración."""

from __future__ import annotations

from src.level3_logic.genetic_logic import evaluate
from src.level3_logic.reenvio import (
    desenvolver_reenvio,
    es_dominio_confiable,
    es_host_acortador,
)


def _email_github_reenviado() -> dict[str, object]:
    """Simula un correo legítimo de GitHub reenviado desde Gmail a la bandeja."""
    return {
        "subject": "Fwd: [GitHub] Invitation to collaborate on phishguard-ai",
        "recipient": "liceth.usma36173@ucaldas.edu.co",
        "headers": {
            "from": "Usuario Demo <usuario.demo@gmail.com>",
            "date": "Sun, 29 Nov 2026 14:20:00 -0500",
        },
        "textBody": (
            "---------- Forwarded message ---------\n"
            "De: GitHub <notifications@github.com>\n"
            "Date: dom, 29 nov 2026 a la(s) 2:10 p. m.\n"
            "Subject: [GitHub] Invitation to collaborate on phishguard-ai\n"
            "To: usuario.demo@gmail.com\n\n"
            "Hi! You have been invited to collaborate on this repository.\n"
            "This invitation expires in 7 days. Please verify your access at:\n"
            "https://github.com/Liceth02usma/phishguard-ai/invitations/123456789\n"
            "https://github.com/login?return_to=phishguard-ai\n"
            "https://avatars.githubusercontent.com/u/987654321?v=4\n"
            "https://docs.github.com/en/account-and-profile\n"
            "https://github.com/settings/notifications\n"
        ),
        "htmlBody": "",
    }


class TestReenvioYConfianza:
    def test_desenvolver_reenvio_gmail_es(self) -> None:
        info = desenvolver_reenvio(
            "Fwd: Invitación",
            (
                "---------- Forwarded message ---------\n"
                "De: GitHub <notifications@github.com>\n"
                "Subject: [GitHub] Invitation\n"
            ),
            "",
        )
        assert info.es_reenviado is True
        assert info.remitente_email == "notifications@github.com"
        assert info.remitente_dominio == "github.com"
        assert info.asunto_original == "[GitHub] Invitation"

    def test_github_reenviado_no_da_falso_positivo(self) -> None:
        res = evaluate(_email_github_reenviado())
        genes = {g["caracteristica"] for g in res["genes_implicados"]}

        assert "dominio_externo" not in genes
        assert "dominio_gratuito" not in genes
        assert "url_acortada" not in genes
        assert "mismatch_dominio_url" not in genes
        assert "palabras_clave_url" not in genes
        assert "multiples_urls" not in genes
        assert "telefono_detectado" not in genes
        assert res["score"] < 30.0, f"Score esperado < 30, obtenido {res['score']} ({genes})"

    def test_phishing_reenviado_sigue_detectandose(self) -> None:
        correo = {
            "subject": "Fwd: URGENTE verifique su cuenta",
            "recipient": "liceth.usma36173@ucaldas.edu.co",
            "headers": {
                "from": "Usuario Demo <usuario.demo@gmail.com>",
                "date": "Sun, 29 Nov 2026 02:30:00 -0500",
            },
            "textBody": (
                "---------- Forwarded message ---------\n"
                "From: PayPal Security <alert@evil-paypa1.ru>\n"
                "Subject: URGENTE: su cuenta será bloqueada hoy\n\n"
                "Su cuenta será suspendida. Ingrese su password y tarjeta de crédito "
                "inmediatamente en https://bit.ly/robar123 o https://evil-paypa1.ru/login\n"
            ),
            "htmlBody": "",
        }
        res = evaluate(correo)
        genes = {g["caracteristica"] for g in res["genes_implicados"]}

        assert "dominio_externo" in genes
        assert "suplantacion_marca" in genes
        assert "url_acortada" in genes
        assert "palabras_clave_url" in genes
        assert res["score"] >= 30.0

    def test_host_acortador_no_confunde_githubusercontent_ni_microsoft(self) -> None:
        shorteners = ["bit.ly", "tinyurl", "goo.gl", "t.co"]
        assert es_host_acortador("t.co", shorteners) is True
        assert es_host_acortador("bit.ly", shorteners) is True
        assert es_host_acortador("avatars.githubusercontent.com", shorteners) is False
        assert es_host_acortador("account.microsoft.com", shorteners) is False

    def test_subdominios_confiables(self) -> None:
        lista = {"github.com", "ucaldas.edu.co"}
        assert es_dominio_confiable("github.com", lista) is True
        assert es_dominio_confiable("notifications.github.com", lista) is True
        assert es_dominio_confiable("mail.ucaldas.edu.co", lista) is True
        assert es_dominio_confiable("github.com.evil.xyz", lista) is False

    def test_telefono_detectado_ignora_urls_pero_detecta_numero_real(self) -> None:
        solo_url = {
            "subject": "Notificación",
            "recipient": "user@ucaldas.edu.co",
            "headers": {"from": "noreply@ucaldas.edu.co"},
            "textBody": "Ver detalle en https://github.com/org/repo/issues/123456789",
            "htmlBody": "",
        }
        con_telefono = {
            "subject": "Notificación",
            "recipient": "user@ucaldas.edu.co",
            "headers": {"from": "noreply@ucaldas.edu.co"},
            "textBody": "Por favor llame al 3101234567 para validar sus datos.",
            "htmlBody": "",
        }
        genes_url = {g["caracteristica"] for g in evaluate(solo_url)["genes_implicados"]}
        genes_tel = {g["caracteristica"] for g in evaluate(con_telefono)["genes_implicados"]}

        assert "telefono_detectado" not in genes_url
        assert "telefono_detectado" in genes_tel
