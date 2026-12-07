"""Motor de scoring: calcular_score_final (spec 007, contrato §3).

Orquesta clasificador lineal + banderas (003/004/005) en 8 pasos.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from src.level2_agent.adjuntos.modelos import AnalisisAdjunto
from src.level2_agent.analisis_urls import (
    DependenciasURLs,
    ResultadoURLs,
    analizar_urls,
    dependencias_por_defecto,
)
from src.level2_agent.banderas import ResultadoBanderas
from src.level2_agent.banderas.modelos import TOPE_PUNTOS_BANDERAS
from src.level2_agent.models import SCORE_UMBRAL_ALTO, EmailData
from src.level3_logic.modelo import PREFIJO_TERMINO, cargar_modelo, predecir
from src.level3_logic.reenvio import desenvolver_reenvio, html_a_texto

from .configuracion import ConfigScoring
from .modelos import BanderaScoring, GenImplicado, ScoreFinal

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DependenciasScoring:
    """Dependencias inyectables para el scoring (Art. II.5: cero red en tests).

    Defaults de producción: cliente_rdap real, deps_urls reales, ahora actual.
    """

    cliente_rdap: Any = None
    deps_urls: DependenciasURLs = field(default_factory=dependencias_por_defecto)
    ahora: datetime = field(default_factory=lambda: datetime.now(UTC))


def calcular_score_final(
    email_data: EmailData,
    config: ConfigScoring | None = None,
    deps: DependenciasScoring | None = None,
    adjuntos_analizados: Sequence[AnalisisAdjunto] = (),
) -> ScoreFinal:
    """Calcula el score final del email (contrato §3, 8 pasos).

    1. Cargar modelo → version_modelo.
    2. predecir() sobre asunto + cuerpo + URLs → score_clasificador + términos implicados.
    3. evaluar_banderas() → puntos_totales.
    4. analizar_urls() → Σ banderas[].puntos.
    5. Σ adjuntos_analizados[].banderas[].puntos.
    6. puntos_banderas = min(TOPE_PUNTOS_BANDERAS, suma).
    7. score_final = min(tope, round(score_clasificador + puntos_banderas)), tope = 100 con
       alguna bandera de severidad alta y SCORE_UMBRAL_ALTO sin ella.
    8. BanderaScoring agregadas en orden estable.

    Args:
        email_data: correo normalizado.
        config: configuración (default: desde entorno).
        deps: dependencias inyectables (default: producción).
        adjuntos_analizados: análisis de adjuntos (inyectados, D7).

    Returns:
        ScoreFinal validado.

    Raises:
        ModeloError: si el modelo no se puede cargar.
        ScoringError: si la configuración es inválida.
    """
    if config is None:
        config = ConfigScoring()
    if deps is None:
        deps = DependenciasScoring()

    # Paso 1: Cargar modelo
    modelo = cargar_modelo(config.ruta_modelo)
    version_modelo = modelo.version

    # Paso 2: Clasificador de texto (TF-IDF + regresión logística)
    prediccion = predecir(modelo, texto_para_clasificador(email_data))
    # Redondeado aquí: el invariante de ScoreFinal se valida con este mismo valor.
    score_clasificador = round(prediccion.score, 2)
    genes_implicados = [
        GenImplicado(caracteristica=f"{PREFIJO_TERMINO}{termino}", peso=round(peso, 6))
        for termino, peso in prediccion.terminos
    ]

    # Paso 3: Banderas de cabeceras (spec 003)
    banderas_lista: list[BanderaScoring] = []
    severidades: list[str] = []
    puntos_cabeceras = 0
    try:
        from src.level2_agent.banderas import evaluar_banderas as _eval_banderas
        from src.level2_agent.banderas.configuracion import ConfigBanderas
        config_band = ConfigBanderas.desde_entorno()
        resultado_band: ResultadoBanderas = _eval_banderas(
            email_data, config=config_band, ahora=deps.ahora, cliente_rdap=deps.cliente_rdap,
        )
        puntos_cabeceras = resultado_band.puntos_totales
        for band in resultado_band.banderas:
            severidades.append(band.severidad)
            banderas_lista.append(BanderaScoring(
                origen="cabeceras", codigo=band.codigo, puntos=band.puntos,
            ))
    except Exception as exc:
        logger.warning("Banderas degradadas: %s", exc)

    # Paso 4: URLs (spec 004)
    puntos_urls = 0
    try:
        resultado_urls: ResultadoURLs = analizar_urls(email_data, deps=deps.deps_urls)
        for band_url in resultado_urls.banderas:
            puntos_urls += band_url.puntos
            severidades.append(band_url.severidad)
            banderas_lista.append(BanderaScoring(
                origen="urls", codigo=band_url.codigo, puntos=band_url.puntos,
            ))
    except Exception as exc:
        logger.warning("URLs degradadas: %s", exc)

    # Paso 5: Adjuntos (spec 005, inyectados)
    puntos_adjuntos = 0
    for adj in adjuntos_analizados:
        for band_adj in adj.banderas:
            puntos_adjuntos += band_adj.puntos
            severidades.append(band_adj.severidad)
            banderas_lista.append(BanderaScoring(
                origen="adjuntos", codigo=band_adj.codigo, puntos=band_adj.puntos,
            ))

    # Paso 6: Tope de puntos_banderas
    puntos_banderas = min(TOPE_PUNTOS_BANDERAS, puntos_cabeceras + puntos_urls + puntos_adjuntos)

    # Paso 7: Score final. Sin evidencia técnica fuerte (severidad alta) el texto solo
    # no alcanza la ruta maliciosa: el correo va a la zona gris y lo decide el agente.
    tope = 100 if "alta" in severidades else SCORE_UMBRAL_ALTO
    score_final = min(tope, round(score_clasificador + puntos_banderas))

    # Paso 8: Retornar ScoreFinal validado
    return ScoreFinal(
        score_final=score_final,
        score_clasificador=score_clasificador,
        puntos_banderas=puntos_banderas,
        version_modelo=version_modelo,
        tope=tope,
        genes_implicados=genes_implicados,
        banderas=sorted(banderas_lista),
    )


def texto_para_clasificador(email_data: EmailData) -> str:
    """Asunto + cuerpo visible + URLs: el mismo formato con el que se entrenó el modelo.

    Si el correo es un reenvío, se usa el asunto original. Las URLs que no aparecen en el
    cuerpo (p. ej. enlaces del HTML) se agregan al final, como en el dataset SpaPhish.
    """
    cuerpo = (
        email_data.textBody.strip()
        or email_data.texto_limpio.strip()
        or html_a_texto(email_data.htmlBody)
    )
    asunto = email_data.subject
    reenvio = desenvolver_reenvio(asunto, email_data.textBody, email_data.htmlBody)
    if reenvio.es_reenviado and reenvio.asunto_original:
        asunto = reenvio.asunto_original
    urls_extra = [u for u in email_data.urls if u not in cuerpo]
    return "\n".join((asunto, cuerpo, " ".join(urls_extra)))
