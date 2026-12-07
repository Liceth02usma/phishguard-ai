"""AC-CLF-07: matriz de rutas — no dejar pasar phishing SIN volverse paranoico.

Set de validación: data/evaluacion/correos_validacion_rutas.json (45 correos
corporativos: 15 malignos, 15 legítimos ambiguos "zona_gris", 15 legítimos claros
"zona_segura"). Nunca se entrena con él. Score final real (clasificador + banderas)
con red simulada (dobles): sin cabeceras reales, todos llevan AUTH_NO_EVALUABLE.

Metas (aprobadas 2026-12-06):
- phishing → ruta benigna: 0
- legítimos claros → ruta maliciosa: ≤ 5 %
- legítimos ambiguos → ruta maliciosa: ≤ 20 %
- legítimos ambiguos → zona gris (agente): ≥ 60 %
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest
from src.level2_agent.models import SCORE_UMBRAL_ALTO, SCORE_UMBRAL_BAJO
from src.level2_agent.normalizacion import normalizar_desde_api
from src.level3_logic.scoring import calcular_score_final
from src.level3_logic.scoring.motor import DependenciasScoring

from conftest import _ClienteRDAPNulo
from dobles_red import deps_de_prueba

RUTA_SET = (
    Path(__file__).resolve().parents[2] / "data" / "evaluacion" / "correos_validacion_rutas.json"
)


def _ruta(score: int) -> str:
    if score < SCORE_UMBRAL_BAJO:
        return "benigna"
    return "maliciosa" if score > SCORE_UMBRAL_ALTO else "agente"


@pytest.fixture(scope="module")
def matriz() -> dict[str, Counter[str]]:
    deps = DependenciasScoring(
        cliente_rdap=_ClienteRDAPNulo(), deps_urls=deps_de_prueba(),
        ahora=datetime(2026, 12, 6, tzinfo=UTC),
    )
    resultado: dict[str, Counter[str]] = {}
    for c in json.loads(RUTA_SET.read_text(encoding="utf-8"))["correos"]:
        ed = normalizar_desde_api({"subject": c["asunto"], "from": c["remitente"],
                                   "to": c["destinatario"], "text": c["cuerpo"]})
        score = calcular_score_final(ed, deps=deps).score_final
        resultado.setdefault(c["categoria"], Counter())[_ruta(score)] += 1
    return resultado


def _tasa(conteo: Counter[str], ruta: str) -> float:
    return conteo[ruta] / sum(conteo.values())


@pytest.mark.ac("AC-CLF-07")
def test_ningun_phishing_va_a_benigna(matriz: dict[str, Counter[str]]) -> None:
    assert matriz["maligno"]["benigna"] == 0, matriz


@pytest.mark.ac("AC-CLF-07")
def test_no_paranoico_con_legitimos_claros(matriz: dict[str, Counter[str]]) -> None:
    assert _tasa(matriz["zona_segura"], "maliciosa") <= 0.05, matriz


@pytest.mark.ac("AC-CLF-07")
def test_no_paranoico_con_legitimos_ambiguos(matriz: dict[str, Counter[str]]) -> None:
    assert _tasa(matriz["zona_gris"], "maliciosa") <= 0.20, matriz


@pytest.mark.ac("AC-CLF-07")
def test_zona_gris_recibe_los_ambiguos(matriz: dict[str, Counter[str]]) -> None:
    assert _tasa(matriz["zona_gris"], "agente") >= 0.60, matriz
