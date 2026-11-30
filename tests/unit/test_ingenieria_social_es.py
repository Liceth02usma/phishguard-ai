# ruff: noqa: E501  (corpus de correos en español: líneas largas intencionales)
"""Ingeniería social en español (genes 32 y 33): 10 correos clásicos, sin URL.

Phishing (P1–P5): premios/sorteos y datos financieros deben superar el umbral
de 30 (zona del Agente IA o malicioso directo).
Benignos (B1–B5): no deben superar 30, salvo B5 (felicitación que menciona un
premio), que es un falso positivo conocido: el Agente IA lo resuelve.
"""

from __future__ import annotations

import pytest
from src.level3_logic.genetic_logic import evaluate

UMBRAL_BAJO = 30

CORREOS: list[tuple[str, str, str, str]] = [
    ("P1 iPhone premio", "phishing", "¡Ganaste un iPhone 15!",
     "Felicidades, ha ganado un sorteo exclusivo. Reclame su premio hoy. "
     "Para enviarlo necesitamos su número de tarjeta y el CVV."),
    ("P2 premio 500 euros", "phishing", "Premio especial para usted",
     "Reclame hoy su premio de 500 euros. Responda este correo con sus datos."),
    ("P3 sorteo fin de año", "phishing", "Sorteo exclusivo de fin de año",
     "Participe en el sorteo y gane un iPhone. Solo necesita confirmar sus datos."),
    ("P4 tarjeta y CVV", "phishing", "Actualización de facturación",
     "Por favor envíenos su número de tarjeta de crédito y el CVV para reembolsarle $320."),
    ("P6 obvio: banco con IP y clave dinámica", "phishing", "URGENTE: Su cuenta bancaria a sido SUSPENDIDA!!! Verifique ahora",
     "Estimado cliente, detectamos un inicio de sesion no autorizado. Tiene 24 horas para confirmar su identidad "
     "o su cuenta sera cerrada. Haga clic en el siguiente enlace e ingrese su usuario, contraseña y clave dinámica de inmediato: "
     "http://198.51.100.42/login-banco/verificar-datos.php"),
    ("P7 intermedio: factura y portal sin URL", "phishing", "Re: Actualización de tarifario Q4 y factura pendiente #4082",
     "Te comparto la versión corregida de la factura #4082. Puedes revisarlo y aprobarlo directamente desde aquí: "
     "Ver documento en Portal Corporativo. Por favor confírmame antes del cierre de hoy si los montos coinciden con tu orden de compra para proceder con el despacho."),
    ("P5 transferencia", "phishing", "Reembolso pendiente",
     "Necesitamos que realice una transferencia a nuestra cuenta bancaria para liberar su pago."),
    ("B1 reunion equipo", "benigno", "Reunión de equipo mañana",
     "Hola Ana, nos vemos mañana a las 10 en la sala 3 para revisar el informe trimestral. "
     "Saludos, Carlos."),
    ("B2 factura disponible", "benigno", "Su factura de marzo está disponible",
     "Hola, le informamos que su factura de marzo ya está disponible en el portal. "
     "Gracias por confiar en nosotros."),
    ("B3 pedido enviado", "benigno", "Tu pedido #48213 fue enviado",
     "Hola Marta, tu pedido salió hoy de nuestro almacén y llegará en 3 días hábiles. "
     "Gracias por tu compra."),
    ("B4 informe adjunto", "benigno", "Informe de ventas adjunto",
     "Te comparto el informe de ventas del mes. Cualquier duda me avisas. Saludos."),
    ("B6 cambio de contraseña notificado", "benigno", "Confirmación de cambio de contraseña en tu cuenta",
     "Hola, Carlos: te confirmamos que la contraseña de tu cuenta se actualizó correctamente hoy a las 10:42 a. m. "
     "Si realizaste este cambio, no necesitas hacer nada más. Si no reconoces esta actividad, revisa "
     "https://www.empresa-ejemplo.com/ayuda/seguridad-cuenta"),
    ("B5 felicitacion con premio (falso positivo conocido)", "benigno_dificil",
     "Felicitaciones al equipo",
     "El equipo recibió el premio a la innovación de la feria de este año. "
     "¡Gran trabajo a todos!"),
]


def _score(asunto: str, cuerpo: str) -> tuple[float, list[str]]:
    resultado = evaluate({
        "subject": asunto,
        "textBody": cuerpo,
        "htmlBody": "",
        "recipient": "victima@gmail.com",
        "headers": "{}",
    })
    genes = [g["caracteristica"] for g in resultado["genes_implicados"]]
    return float(resultado["score"]), genes


@pytest.mark.parametrize(
    ("nombre", "tipo", "asunto", "cuerpo"),
    [c for c in CORREOS if c[1] == "phishing"],
    ids=[c[0] for c in CORREOS if c[1] == "phishing"],
)
def test_phishing_supera_umbral_bajo(nombre: str, tipo: str, asunto: str, cuerpo: str) -> None:
    score, genes = _score(asunto, cuerpo)
    assert score >= UMBRAL_BAJO, f"{nombre}: score {score} < {UMBRAL_BAJO} (genes {genes})"


@pytest.mark.parametrize(
    ("nombre", "tipo", "asunto", "cuerpo"),
    [c for c in CORREOS if c[1] == "benigno"],
    ids=[c[0] for c in CORREOS if c[1] == "benigno"],
)
def test_benigno_bajo_umbral(nombre: str, tipo: str, asunto: str, cuerpo: str) -> None:
    score, genes = _score(asunto, cuerpo)
    assert score < UMBRAL_BAJO, f"{nombre}: score {score} >= {UMBRAL_BAJO} (genes {genes})"


def test_falso_positivo_conocido_queda_en_zona_agente() -> None:
    """B5 sube por la palabra 'premio'; debe quedar en zona del Agente IA, no malicioso."""
    nombre, _, asunto, cuerpo = CORREOS[-1]
    score, genes = _score(asunto, cuerpo)
    assert UMBRAL_BAJO <= score < 76, f"{nombre}: score {score} fuera de zona agente"
    assert "premio_sorteo_es" in genes


def test_iphone_con_datos_bancarios_activa_ambos_genes() -> None:
    """El caso reportado: sin URL, premio + tarjeta/CVV deben activar los genes 32 y 33."""
    _, genes = _score(CORREOS[0][2], CORREOS[0][3])
    assert "premio_sorteo_es" in genes
    assert "solicita_datos_financieros_es" in genes


def test_phishing_obvio_es_malicioso_directo() -> None:
    """P6 (banco con URL en IP y clave dinámica) debe superar 76: malicioso sin agente."""
    nombre, _, asunto, cuerpo = next(c for c in CORREOS if c[0].startswith("P6"))
    score, genes = _score(asunto, cuerpo)
    assert score >= 76, f"{nombre}: score {score} < 76 (genes {genes})"
