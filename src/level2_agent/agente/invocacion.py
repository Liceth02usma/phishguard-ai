"""Invocación de un chat model con ciclo de herramientas (spec 009, FR-002).

Con `bind_tools`, el modelo puede responder solo con `tool_calls` y contenido
vacío. Antes los adaptadores devolvían ese texto vacío: la validación fallaba y
el agente nunca opinaba (la zona gris quedaba siempre en «sospechoso»).
"""

from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage, ToolMessage

MAX_RONDAS_HERRAMIENTAS = 3
"""Rondas de herramienta antes de exigir la respuesta final."""


def invocar_con_herramientas(llm: Any, prompt: str, herramientas: list[Any] | None) -> str:
    """Invoca el modelo; si pide herramientas, las ejecuta y vuelve a preguntar."""
    if not herramientas:
        return _texto(llm.invoke(prompt))

    por_nombre = {getattr(h, "name", ""): h for h in herramientas}
    mensajes: list[Any] = [HumanMessage(content=prompt)]
    con_herramientas = llm.bind_tools(herramientas)
    for _ in range(MAX_RONDAS_HERRAMIENTAS):
        try:
            respuesta = con_herramientas.invoke(mensajes)
        except Exception as e:
            # Groq rechaza (400) si el modelo inventa una herramienta ('JSON', 'busqueda_vectoral'):
            # se responde sin herramientas. Otros errores (cuota, red) suben al respaldo.
            if "tool call validation failed" not in str(e).lower():
                raise
            return _texto(llm.invoke(mensajes))
        llamadas = getattr(respuesta, "tool_calls", None) or []
        if not llamadas:
            return _texto(respuesta)
        mensajes.append(respuesta)
        for llamada in llamadas:
            herramienta = por_nombre.get(llamada["name"])
            try:
                salida = (
                    herramienta.invoke(llamada["args"])
                    if herramienta
                    else f"Herramienta desconocida: {llamada['name']}"
                )
            except Exception as e:  # un RAG caído no debe dejar al agente sin opinión
                salida = f"La herramienta falló: {e}"
            mensajes.append(ToolMessage(content=str(salida), tool_call_id=llamada["id"]))
    # Agotadas las rondas: se pide la respuesta final sin herramientas.
    return _texto(llm.invoke(mensajes))


def _texto(respuesta: Any) -> str:
    contenido = getattr(respuesta, "content", respuesta)
    if isinstance(contenido, list):  # Gemini puede devolver partes: str o {"type": "text", ...}
        return "".join(p if isinstance(p, str) else str(p.get("text", "")) for p in contenido)
    return str(contenido)
