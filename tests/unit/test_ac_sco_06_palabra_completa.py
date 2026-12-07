"""AC-SCO-06: coincidencia por palabra completa (FR-004), ahora por tokens del TF-IDF.

"urgente" NO coincide en "insurgente"; SÍ con puntuación pegada, mayúsculas o tilde.
"""

from __future__ import annotations

import pytest
from src.level3_logic.modelo import ClasificadorTexto, predecir

_MODELO = ClasificadorTexto(
    version="prueba", fecha="2026-12-06", conjunto_entrenamiento="mano", ngram_max=1,
    hiperparametros={}, metricas_entrenamiento={}, intercepto=0.0,
    vocabulario={"urgente": (1.0, 1.0)},
)


def _terminos(texto: str) -> list[str]:
    return [t for t, _ in predecir(_MODELO, texto).terminos]


@pytest.mark.ac("AC-SCO-06")
def test_urgente_no_en_insurgente() -> None:
    assert _terminos("el grupo insurgente") == []


@pytest.mark.ac("AC-SCO-06")
@pytest.mark.parametrize("texto", ["urgente,", "URGENTE", "¡Urgénte!"])
def test_urgente_si_coincide(texto: str) -> None:
    assert _terminos(texto) == ["urgente"]
