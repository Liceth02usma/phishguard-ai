"""Respaldo de proveedor LLM: Gemini primero; si falla la llamada, Groq (FR-008).

Solo cambia de proveedor ante una excepción (timeout, cuota, error de red).
Una salida inválida la reintenta el agente con el mismo proveedor.
"""

from __future__ import annotations

import logging

from src.level2_agent.agente.modelos import ModeloLLM

logger = logging.getLogger(__name__)


class RespaldoAdapter:
    """Implementa ModeloLLM: llama al principal y, si falla, al respaldo."""

    def __init__(self, principal: ModeloLLM, respaldo: ModeloLLM) -> None:
        self._principal = principal
        self._respaldo = respaldo

    def invocar(self, prompt: str, *, herramientas: list[object] | None = None) -> str:
        try:
            return self._principal.invocar(prompt, herramientas=herramientas)
        except Exception as exc:
            logger.warning("Proveedor principal falló (%s); usando respaldo", exc)
            return self._respaldo.invocar(prompt, herramientas=herramientas)
