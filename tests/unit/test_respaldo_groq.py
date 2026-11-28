"""Respaldo LLM: si Gemini falla, responde Groq; si Gemini responde, Groq no se llama."""

from __future__ import annotations

import pytest
from src.level2_agent.agente.factory import crear_modelo
from src.level2_agent.agente.gemini_adapter import GeminiAdapter
from src.level2_agent.agente.respaldo_adapter import RespaldoAdapter


class _Doble:
    def __init__(self, respuesta: str | None = None, error: Exception | None = None) -> None:
        self.respuesta = respuesta
        self.error = error
        self.llamadas = 0

    def invocar(self, prompt: str, *, herramientas: list[object] | None = None) -> str:
        self.llamadas += 1
        if self.error is not None:
            raise self.error
        return self.respuesta or ""


def test_gemini_falla_usa_groq() -> None:
    principal = _Doble(error=TimeoutError("sin respuesta"))
    respaldo = _Doble(respuesta="salida-groq")
    assert RespaldoAdapter(principal, respaldo).invocar("p") == "salida-groq"
    assert principal.llamadas == 1 and respaldo.llamadas == 1


def test_gemini_responde_no_llama_groq() -> None:
    principal = _Doble(respuesta="salida-gemini")
    respaldo = _Doble(respuesta="salida-groq")
    assert RespaldoAdapter(principal, respaldo).invocar("p") == "salida-gemini"
    assert respaldo.llamadas == 0


def test_factory_con_clave_groq_devuelve_respaldo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "clave-de-prueba")
    modelo = crear_modelo("gemini")
    assert isinstance(modelo, RespaldoAdapter)


def test_factory_sin_clave_groq_devuelve_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert isinstance(crear_modelo("gemini"), GeminiAdapter)
