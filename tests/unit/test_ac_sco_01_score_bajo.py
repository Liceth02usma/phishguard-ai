"""AC-SCO-01: un correo limpio da score_clasificador < 30 (clasificador de texto v2)."""

from __future__ import annotations

import pytest
from src.level3_logic.modelo import cargar_modelo, predecir


@pytest.mark.ac("AC-SCO-01")
def test_correo_limpio_score_bajo() -> None:
    texto = (
        "Reunión semanal del equipo\n"
        "Hola a todos, les comparto la agenda de la reunión del jueves en la sala de juntas. "
        "Revisaremos el avance del sprint y los pendientes del backlog. Saludos."
    )
    assert predecir(cargar_modelo(), texto).score < 30
