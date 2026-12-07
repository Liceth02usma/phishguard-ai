"""Descripción humana de los indicadores de un análisis (R4).

Los indicadores llegan de dos fuentes:
- el clasificador de texto: "termino:<palabra>" (PREFIJO_TERMINO), p. ej. "termino:premio";
- el agente de IA: frases libres que ya son legibles y se muestran tal cual.
"""

from __future__ import annotations

from src.level3_logic.modelo import PREFIJO_TERMINO


def describir_indicador(indicador: str) -> str:
    """Texto para el usuario/analista SOC; los indicadores desconocidos se devuelven igual."""
    if indicador.startswith(PREFIJO_TERMINO):
        termino = indicador.removeprefix(PREFIJO_TERMINO)
        return f'El texto contiene "{termino}", un término frecuente en correos de phishing.'
    return indicador
