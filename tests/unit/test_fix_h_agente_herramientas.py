"""Bloque H: el agente debe completar el ciclo de herramientas, no devolver texto vacío."""

from __future__ import annotations

from typing import Any

import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from src.level2_agent.agente.gemini_adapter import GeminiAdapter
from src.level2_agent.agente.groq_adapter import GroqAdapter

JSON_FINAL = '{"es_phishing": true}'


class _LLMFalso:
    """Primero pide la herramienta (content vacío, como Groq/Gemini reales); luego responde."""

    def __init__(self) -> None:
        self.mensajes_recibidos: list[Any] = []

    def bind_tools(self, _herramientas: list[object]) -> _LLMFalso:
        return self

    def invoke(self, entrada: Any) -> AIMessage:
        self.mensajes_recibidos.append(entrada)
        if len(self.mensajes_recibidos) == 1:
            return AIMessage(
                content="",
                tool_calls=[{"name": "busqueda_vectorial", "args": {"query": "q"}, "id": "c1"}],
            )
        return AIMessage(content=JSON_FINAL)


@tool("busqueda_vectorial")
def _busqueda(query: str) -> str:
    """Doble de la búsqueda RAG."""
    return f"contexto para {query}"


@pytest.mark.parametrize("adaptador", [GroqAdapter, GeminiAdapter])
def test_ejecuta_la_herramienta_y_devuelve_la_respuesta_final(adaptador: type) -> None:
    a = adaptador(modelo="x")
    falso = _LLMFalso()
    a._llm = falso
    assert a.invocar("prompt", herramientas=[_busqueda]) == JSON_FINAL
    segunda = falso.mensajes_recibidos[1]
    assert any("contexto para q" in str(getattr(m, "content", "")) for m in segunda)


@pytest.mark.parametrize("adaptador", [GroqAdapter, GeminiAdapter])
def test_sin_herramientas_responde_directo(adaptador: type) -> None:
    a = adaptador(modelo="x")
    falso = _LLMFalso()
    falso.mensajes_recibidos.append("ya")  # salta la ronda de herramienta
    a._llm = falso
    assert a.invocar("prompt") == JSON_FINAL


class _ModeloQueFalla:
    def invocar(self, prompt: str, *, herramientas: list[object] | None = None) -> str:
        raise RuntimeError("429 cuota agotada")


def test_un_fallo_del_modelo_queda_registrado(caplog: pytest.LogCaptureFixture) -> None:
    import logging

    from src.level2_agent.agente.agente import consultar_agente

    from dobles_agente import ContadorDoble, entrada_agente_ejemplo

    with caplog.at_level(logging.WARNING):
        r = consultar_agente(
            entrada_agente_ejemplo(score=50), modelo=_ModeloQueFalla(),  # type: ignore[arg-type]
            contador=ContadorDoble(),  # type: ignore[arg-type]
        )
    assert r.razon == "validacion_fallida"
    assert any("429 cuota agotada" in rec.getMessage() for rec in caplog.records)


class _LLMInventaHerramienta:
    """Groq real: 400 'Tool call validation failed' si el modelo inventa una herramienta."""

    def __init__(self, error: str) -> None:
        self.error = error
        self.sin_herramientas = 0

    def bind_tools(self, _herramientas: list[object]) -> _LLMInventaHerramienta:
        return _Atado(self)

    def invoke(self, _entrada: Any) -> AIMessage:
        self.sin_herramientas += 1
        return AIMessage(content=JSON_FINAL)


class _Atado:
    def __init__(self, padre: _LLMInventaHerramienta) -> None:
        self.padre = padre

    def invoke(self, _entrada: Any) -> AIMessage:
        raise RuntimeError(self.padre.error)


def test_herramienta_inventada_reintenta_sin_herramientas() -> None:
    from src.level2_agent.agente.invocacion import invocar_con_herramientas

    llm = _LLMInventaHerramienta(
        "Error code: 400 - Tool call validation failed: attempted to call tool 'JSON'"
    )
    assert invocar_con_herramientas(llm, "p", [_busqueda]) == JSON_FINAL
    assert llm.sin_herramientas == 1


def test_otros_errores_se_propagan_para_el_respaldo() -> None:
    from src.level2_agent.agente.invocacion import invocar_con_herramientas

    llm = _LLMInventaHerramienta("429 RESOURCE_EXHAUSTED")
    with pytest.raises(RuntimeError, match="429"):
        invocar_con_herramientas(llm, "p", [_busqueda])
    assert llm.sin_herramientas == 0
