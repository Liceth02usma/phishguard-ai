"""Conversores y utilidades del endpoint de análisis (spec 012).

Viven fuera de ``routers/analisis.py`` porque la compuerta
``longitud_archivos`` (Art. VI) limita cada fichero de ``src/`` a
:data:`scripts._comunes.LIMITE_LINEAS` (500) líneas.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Literal, cast

from fastapi.exceptions import RequestValidationError
from src.api.config import PEGAR_MAX_ASUNTO, PEGAR_MAX_CUERPO
from src.api.eml_parser import extraer_adjuntos_eml
from src.api.errors import EntradaGrandeError
from src.api.schemas.analisis import (
    AdjuntoResponse,
    AnalisisPegarRequest,
    AnalisisResponse,
    ResultadoResponse,
)
from src.level2_agent.decision.modelos import Ruta
from src.level2_agent.models import SCORE_UMBRAL_ALTO, SCORE_UMBRAL_BAJO
from src.level2_agent.normalizacion.enmascarado import enmascarar_texto

_CAMPOS_TEXTO_DETALLE = ("resumen", "analisis_tecnico", "justificacion_veredicto")


def ruta_desde_score(score: int) -> Ruta:
    """Ruta de decisión derivada del score (A4).

    Antes estaba hardcodeada a ``"ia"``, por lo que toda respuesta decía
    ``ruta=ia`` aunque el correo fuera benigno o bloqueado por reglas.

    - score < 30  -> ``heuristica`` (ruta benigna, solo scoring)
    - 30..75      -> ``ia`` (zona gris: agente IA + motor de decisión)
    - score > 75  -> ``reglas`` (bloqueo directo del pipeline)
    """
    if score < SCORE_UMBRAL_BAJO:
        return "heuristica"
    if score > SCORE_UMBRAL_ALTO:
        return "reglas"
    return "ia"


def headers_como_dict(raw: object) -> dict[str, str]:
    """Normaliza ``headers`` (dict o JSON string) a ``dict[str, str]``.

    Los fixtures de ``tests/fixtures/*.json`` guardan ``headers`` como cadena
    JSON; el endpoint acepta dict. Se normaliza una sola vez aquí.
    """
    if isinstance(raw, dict):
        return {str(k): str(v) for k, v in raw.items()}
    if isinstance(raw, str) and raw.strip():
        try:
            datos = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        if isinstance(datos, dict):
            return {str(k): str(v) for k, v in datos.items()}
    return {}


def _detalle_persistible(resultado: ResultadoResponse) -> dict[str, object]:
    """Detalle del resultado listo para guardar: texto enmascarado (PII).

    Sin htmlBody ni contenido de adjuntos (invariantes I1/I2 de la persistencia).
    """
    datos: dict[str, Any] = resultado.model_dump(mode="json")
    for campo in _CAMPOS_TEXTO_DETALLE:
        datos[campo] = enmascarar_texto(str(datos[campo]))
    for url in datos["urls"]:
        url["url"] = enmascarar_texto(str(url["url"]))
    return datos


def _extraer_remitente_correo(correo: dict[str, Any]) -> str:
    """Obtiene el remitente desde formato API ('remitente') o Gmail ('headers'/'cabeceras')."""
    directo = correo.get("remitente")
    if isinstance(directo, str) and directo.strip():
        return directo.strip()

    headers = headers_como_dict(correo.get("headers"))
    for clave, valor in headers.items():
        if clave.lower() == "from" and valor.strip():
            return valor.strip()

    cabeceras = correo.get("cabeceras")
    if isinstance(cabeceras, list):
        for cab in cabeceras:
            if (
                isinstance(cab, dict)
                and str(cab.get("nombre", "")).lower() == "from"
                and str(cab.get("valor", "")).strip()
            ):
                return str(cab["valor"]).strip()
    return ""


def persistido_a_response(doc: dict[str, Any]) -> AnalisisResponse:
    """Convierte un documento persistido en :class:`AnalisisResponse`.

    Si el documento trae ``resultado`` (detalle guardado), sus campos
    sobrescriben la base; los documentos anteriores solo traen la base.
    """
    from src.api.schemas.analisis import (
        AccionResponse,
        CorreoResponse,
    )

    correo = doc.get("correo_enmascarado", {})
    if not isinstance(correo, dict):
        correo = {}
    detalle: dict[str, Any] = doc.get("resultado") or {}

    # Mapear modo de persistencia a modo de API
    modo_raw = doc.get("modo", "produccion")
    modo_api = cast(
        Literal["pegar", "eml", "muestra", "gmail"],
        correo.get("modo_api")
        or ("pegar" if modo_raw in ("produccion", "dry_run") else modo_raw),
    )

    base: dict[str, Any] = {
        "score": doc.get("score_final", 0),
        "ruta": doc.get("ruta", "heuristica"),
        "es_phishing": doc.get("veredicto") in ("malicioso", "sospechoso", "revision_manual"),
        "veredicto": doc.get("veredicto", "sin_indicadores"),
        "nivel_severidad": doc.get("nivel_severidad", "Bajo"),
        "resumen": "",
    }

    asunto_correo = str(correo.get("asunto") or correo.get("subject") or "")
    cuerpo_correo = str(correo.get("texto_limpio") or correo.get("textBody") or "")

    return AnalisisResponse(
        id=str(doc.get("message_id", "")),
        origen=doc.get("origen", "api"),
        modo=modo_api,
        creado_en=doc.get("fecha", datetime.now(tz=UTC)),
        duracion_ms=doc.get("duracion_ms", 0),
        correo=CorreoResponse(
            remitente=_extraer_remitente_correo(correo),
            asunto=asunto_correo,
            cuerpo_enmascarado=cuerpo_correo,
        ),
        resultado=ResultadoResponse(**{**base, **detalle}),
        accion=AccionResponse(
            ejecutada=doc.get("accion"),
            simulada=modo_raw == "dry_run",
        ),
        retroalimentacion=doc.get("retroalimentacion"),
    )


def analizar_adjuntos_eml(contenido: bytes) -> list[AdjuntoResponse]:
    """Extrae adjuntos del EML y los analiza con spec 005 (AC-API-02).

    Devuelve lista de :class:`AdjuntoResponse` con SHA-256 y reputación.
    Los errores de análisis se ignoran (degradación graceful).
    """
    from src.level2_agent.adjuntos import analizar_adjunto

    resultado: list[AdjuntoResponse] = []
    for adj in extraer_adjuntos_eml(contenido):
        try:
            analisis = analizar_adjunto(
                nombre=adj.nombre,
                tipo_declarado=adj.tipo_declarado,
                payload=adj.payload,
            )
            resultado.append(
                AdjuntoResponse(
                    nombre=analisis.nombre,
                    tipo_real=analisis.tipo_real,
                    sha256=analisis.sha256,
                    tamano=analisis.tamano_bytes,
                    reputacion="desconocida",
                )
            )
        except Exception:
            # Degradación: adjunto no analizable → omitir
            pass
    return resultado


def _verificar_tamano_pegar(body: AnalisisPegarRequest) -> None:
    """413 si el asunto o el cuerpo exceden los topes de modo pegar (contrato front)."""
    if len(body.subject or "") > PEGAR_MAX_ASUNTO:
        raise RequestValidationError(
            [
                {
                    "loc": ["body", "subject"],
                    "msg": f"Máximo {PEGAR_MAX_ASUNTO} caracteres.",
                    "type": "string_too_long",
                }
            ]
        )
    cuerpo = sum(len(x or "") for x in (body.raw, body.text, body.html))
    if cuerpo > PEGAR_MAX_CUERPO:
        raise EntradaGrandeError(f"El cuerpo supera {PEGAR_MAX_CUERPO} caracteres.")
