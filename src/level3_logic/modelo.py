"""Módulo modelo: clasificador de texto TF-IDF + regresión logística (spec 007, v2).

Lee data/modelo/clasificador_v2.json (entrenado offline con
scripts/entrenar_clasificador_tfidf.py) y predice en Python puro (0 deps runtime).
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, model_validator

PROYECTO = Path(__file__).resolve().parent.parent.parent
RUTA_POR_DEFECTO = PROYECTO / "data" / "modelo" / "clasificador_v2.json"
# Los términos del texto viajan como indicadores "termino:<palabra>" (API, Jira, historial).
PREFIJO_TERMINO = "termino:"

# --- Excepciones ---


class ModeloError(Exception):
    """Error al cargar o validar el modelo del clasificador."""


# --- Modelos Pydantic ---


class ClasificadorTexto(BaseModel):
    """Schema de data/modelo/clasificador_v2.json (TF-IDF + regresión logística).

    vocabulario: término → [idf, coeficiente]. Se replica el TfidfVectorizer de
    sklearn (token_pattern por defecto, n-gramas 1..ngram_max, tf sublineal, norma L2).
    """

    version: str
    fecha: str
    conjunto_entrenamiento: str
    ngram_max: int = Field(ge=1)
    hiperparametros: dict[str, Any]
    metricas_entrenamiento: dict[str, float]
    intercepto: float
    vocabulario: dict[str, tuple[float, float]]
    palabras_vacias: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validar_vocabulario(self) -> ClasificadorTexto:
        if not self.vocabulario:
            raise ValueError("vocabulario vacío")
        return self


@dataclass(frozen=True)
class Prediccion:
    """probabilidad ∈ [0, 1], score = 100·probabilidad, terminos = top 5 contribuciones > 0."""

    probabilidad: float
    score: float
    terminos: list[tuple[str, float]] = field(default_factory=list)


_RE_CORREO = re.compile(r"\S+@\S+")
_RE_URL = re.compile(r"http\S+|www\S+")
# Dominio suelto sin http/www (p. ej. "letsseestyle.com"): la parte final es un TLD en letras.
_RE_DOMINIO = re.compile(
    r"\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|info|biz|io|me|co|mx|es|xyz|top|online|site|"
    r"click|live|app|link|shop)(?:\.[a-z]{2})?\b"
)
_RE_NUMERO = re.compile(r"\d+")
_RE_PUNTUACION = re.compile(r"[^\w\s]")
_RE_TOKEN = re.compile(r"(?u)\b\w\w+\b")  # token_pattern por defecto de sklearn
_MAX_TERMINOS = 5

# Palabras funcionales del español (ya sin tildes, como las deja limpiar_texto).
# Se guardan en el JSON del modelo; el entrenamiento y predecir() las quitan igual.
PALABRAS_VACIAS_ES: tuple[str, ...] = tuple(sorted(set("""
a al algo algunas algunos ante antes aqui asi aun cada como con contra cual cuales cuando
de del desde donde durante e el ella ellas ellos en entre era eran eres es esa esas ese eso
esos esta estaba estamos estan estar estas este esto estos estoy fue fueron ha habia han has
hasta hay he hemos la las le les lo los me mi mia mio mis mucho muchos muy nada ni no nos
nosotras nosotros nuestra nuestras nuestro nuestros o os otra otras otro otros para pero poco
por porque que quien quienes se sea ser si sido sin sobre son su sus suya suyo tambien tanto
te tengo ti tiene tienen todo todos tu tus tuya tuyo un una uno unos unas usted ustedes vosotros
y ya yo
""".split())))  # noqa: SIM905 (lista larga: más legible como texto)


def limpiar_texto(texto: str) -> str:
    """Minúsculas, sin correos, URL/dominio→url_enlace, números→numero, sin tildes ni puntuación."""
    texto = texto.lower()
    texto = _RE_CORREO.sub(" ", texto)
    texto = _RE_URL.sub(" url_enlace ", texto)
    texto = _RE_DOMINIO.sub(" url_enlace ", texto)
    texto = _RE_NUMERO.sub(" numero ", texto)
    texto = texto.replace("ñ", "\x00")  # NFKD separaría la virgulilla de la ñ
    texto = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    texto = texto.replace("\x00", "ñ")
    return _RE_PUNTUACION.sub(" ", texto)


def _ngramas(tokens: list[str], ngram_max: int) -> list[str]:
    return [
        " ".join(tokens[i : i + n])
        for n in range(1, ngram_max + 1)
        for i in range(len(tokens) - n + 1)
    ]


def _sigmoide(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def predecir(modelo: ClasificadorTexto, texto: str) -> Prediccion:
    """Probabilidad de phishing del texto (asunto + cuerpo) en Python puro."""
    vacias = set(modelo.palabras_vacias)
    # Como sklearn: las palabras vacías se quitan ANTES de formar los n-gramas.
    tokens = [t for t in _RE_TOKEN.findall(limpiar_texto(texto)) if t not in vacias]
    conteos = Counter(t for t in _ngramas(tokens, modelo.ngram_max) if t in modelo.vocabulario)
    valores = {t: (1.0 + math.log(n)) * modelo.vocabulario[t][0] for t, n in conteos.items()}
    norma = math.sqrt(sum(v * v for v in valores.values())) or 1.0
    contribuciones = {t: modelo.vocabulario[t][1] * v / norma for t, v in valores.items()}
    probabilidad = _sigmoide(modelo.intercepto + sum(contribuciones.values()))
    positivos = sorted(
        ((t, c) for t, c in contribuciones.items() if c > 0), key=lambda tc: tc[1], reverse=True
    )
    return Prediccion(probabilidad, 100.0 * probabilidad, positivos[:_MAX_TERMINOS])


# --- Cache de proceso ---

_cache_modelo: ClasificadorTexto | None = None
_cache_ruta: Path | None = None


# --- API pública ---


def cargar_modelo(ruta: Path | None = None) -> ClasificadorTexto:
    """Carga el modelo desde JSON con cache de proceso.

    Args:
        ruta: ruta al archivo JSON. Default: data/modelo/clasificador_v2.json.

    Returns:
        ClasificadorTexto validado.

    Raises:
        ModeloError: si el archivo no existe, es ilegible o no valida.
    """
    global _cache_modelo, _cache_ruta  # noqa: PLW0603
    ruta_resuelta = ruta or RUTA_POR_DEFECTO
    if _cache_modelo is not None and _cache_ruta == ruta_resuelta:
        return _cache_modelo

    if not ruta_resuelta.exists():
        raise ModeloError(f"Archivo de modelo no encontrado: {ruta_resuelta}")

    try:
        texto = ruta_resuelta.read_text(encoding="utf-8")
    except OSError as exc:
        raise ModeloError(f"No se pudo leer el archivo de modelo: {exc}") from exc

    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise ModeloError(f"JSON inválido en archivo de modelo: {exc}") from exc

    try:
        modelo = ClasificadorTexto.model_validate(datos)
    except Exception as exc:
        raise ModeloError(f"Schema inválido en archivo de modelo: {exc}") from exc

    _cache_modelo = modelo
    _cache_ruta = ruta_resuelta
    return modelo


def invalidate_cache() -> None:
    """Invalida el cache de modelo (para pruebas)."""
    global _cache_modelo, _cache_ruta  # noqa: PLW0603
    _cache_modelo = None
    _cache_ruta = None
