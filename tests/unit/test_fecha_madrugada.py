"""R5: la fecha del correo conserva la hora, así que los genes de hora/zona se activan.

Regresión: antes `date_val.split(":", 1)` cortaba "03:00:00" y envio_madrugada
nunca se activaba (el CSV de entrenamiento lo tiene activo en 22 filas).
"""

from __future__ import annotations

import json

from src.level3_logic.genetic_logic import evaluate


def _genes_activos(fecha: str) -> set[str]:
    email = {
        "subject": "Hola",
        "recipient": "victima@gmail.com",
        "textBody": "Texto del correo de prueba para el analisis.",
        "htmlBody": "",
        "headers": json.dumps({"from": "a@b.com", "date": fecha}),
    }
    return {g["caracteristica"] for g in evaluate(email)["genes_implicados"]}


def test_madrugada_se_activa_con_hora_entre_0_y_4() -> None:
    assert "envio_madrugada" in _genes_activos("Mon, 01 Jan 2026 03:00:00 +0000")


def test_madrugada_no_se_activa_de_dia() -> None:
    assert "envio_madrugada" not in _genes_activos("Thu, 19 Jun 2026 10:30:00 +0200")
