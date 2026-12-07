"""Configuración del scoring (spec 007): ConfigScoring + env vars."""

from __future__ import annotations

import os
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent.parent.parent
RUTA_MODELO_POR_DEFECTO = PROYECTO / "data" / "modelo" / "clasificador_v2.json"


class ConfigScoring:
    """Configuración inyectable para el scoring. Lee de entorno: RUTA_MODELO."""

    def __init__(self, ruta_modelo: Path = RUTA_MODELO_POR_DEFECTO) -> None:
        self.ruta_modelo = ruta_modelo

    @classmethod
    def desde_entorno(cls) -> ConfigScoring:
        """Crea ConfigScoring desde RUTA_MODELO (ruta al JSON del modelo; vacía = defecto)."""
        ruta_str = os.environ.get("RUTA_MODELO", "").strip()
        return cls(ruta_modelo=Path(ruta_str) if ruta_str else RUTA_MODELO_POR_DEFECTO)
