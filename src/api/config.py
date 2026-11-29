"""Configuración de la API REST (spec 012, M14).

Settings cargadas desde variables de entorno.
Constantes de rate limit, CSV, paginación, etc.
"""

from __future__ import annotations

import os
from typing import Final

# --- API Key ---
API_KEY_ENV: str = "API_KEY"
"""Variable de entorno para la clave de la API (Art. V.8)."""

# --- Rate limiting ---
RATE_LIMIT_POR_MINUTO: Final[int] = 30

RATE_LIMIT_MAX_CLAVES: Final[int] = 10_000
"""Tope de claves (API key + IP) en memoria; se podan las inactivas al alcanzarlo."""
"""FR-003: 30 análisis por minuto por clave e IP."""

# --- CSV ---
CSV_MAX_FILAS: Final[int] = 5000
"""FR-004: máximo filas en exportación CSV."""

CSV_BOM: Final[str] = "\ufeff"
"""BOM UTF-8 para CSV."""

CSV_PREFIJOS_PELIGROSOS: Final[tuple[str, ...]] = ("=", "+", "-", "@")
"""Prefijos que indican inyección de fórmula (CWE-1236)."""

# --- Multipart ---
MULTIPART_MAX_MB: Final[int] = 25
"""FR-001: máximo tamaño de archivo EML."""

MULTIPART_MAX_BYTES: Final[int] = MULTIPART_MAX_MB * 1024 * 1024

IMAGEN_MAX_MB: Final[int] = 10
"""Máximo tamaño de imagen para extracción desde captura."""

IMAGEN_MAX_BYTES: Final[int] = IMAGEN_MAX_MB * 1024 * 1024

IMAGEN_MIME_PERMITIDOS: Final[frozenset[str]] = frozenset(
    {"image/png", "image/jpeg", "image/webp"}
)
"""Formatos de imagen soportados para extracción con Visión IA."""

# --- Pegar (JSON) ---
PEGAR_MAX_BYTES: Final[int] = 1_000_000
"""Tope del cuerpo JSON crudo de POST /api/analyses (antes de parsear)."""

PEGAR_MAX_ASUNTO: Final[int] = 998
"""Máximo de caracteres del asunto en modo pegar (límite RFC 5322 de EmailData)."""

PEGAR_MAX_CUERPO: Final[int] = 20_000
"""Máximo de caracteres de raw + text + html en modo pegar (el enmascarado es O(n))."""

# --- Paginación ---
LIMITE_PAGINACION_MAX: Final[int] = 50
"""FR-001: máximo por página."""

LIMITE_PAGINACION_DEFAULT: Final[int] = 50
"""Default por página."""

PAGINA_MAX: Final[int] = 10_000
"""Página máxima (evita números absurdos sin resultado)."""

# --- API ---
API_PREFIX: Final[str] = "/api"
"""Prefijo de rutas."""

# --- CORS ---
CORS_ORIGINS_DEFAULT: Final[list[str]] = []
"""Orígenes CORS por defecto (vacío = sin CORS)."""


def get_api_key() -> str:
    """Lee la API key desde el entorno."""
    return os.environ.get(API_KEY_ENV, "")


def get_cors_origins() -> list[str]:
    """Lee orígenes CORS desde el entorno (comma-separated)."""
    val = os.environ.get("CORS_ORIGINS", "")
    if not val:
        return list(CORS_ORIGINS_DEFAULT)
    return [o.strip() for o in val.split(",") if o.strip()]
