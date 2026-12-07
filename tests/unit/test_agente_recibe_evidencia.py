"""Regresión (poller real, 2026-12-06): el agente de zona gris debe recibir la evidencia.

Sin banderas ni autenticación el LLM veía SPF/DKIM "desconocido" y confirmaba
phishing en correos legítimos de la universidad (DKIM pass).
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from src.level2_agent import agent
from src.level2_agent.banderas.modelos import EstadosAutenticacion, fabricar_bandera
from src.level2_agent.models import EmailData


def test_agente_zona_gris_recibe_banderas_y_autenticacion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.level2_agent.agente as mod_agente

    recibido: dict[str, Any] = {}

    def _agente(entrada: Any, **_kw: Any) -> None:
        recibido["entrada"] = entrada
        raise RuntimeError("sin LLM en tests")  # el pipeline debe seguir sin agente

    monkeypatch.setattr(mod_agente, "consultar_agente", _agente)
    estados = EstadosAutenticacion(spf="softfail", dkim="pass", dmarc="desconocido")
    bandera = fabricar_bandera("MESSAGE_ID_DISTINTO", "d")
    band = SimpleNamespace(banderas=[bandera], estados_autenticacion=estados)
    ed = EmailData(subject="Entrega vencida", textBody="Recuerda tu entrega", htmlBody="",
                   recipient="yo@ucaldas.edu.co", headers="{}")

    agent._agente_zona_gris(ed, 45, [], 40.0, "clasificador_v2", resultado_band=band)

    entrada = recibido["entrada"]
    assert entrada.estados_autenticacion.dkim == "pass"
    assert [b.codigo for b in entrada.banderas_cabeceras] == ["MESSAGE_ID_DISTINTO"]


def test_justificacion_larga_se_recorta_y_no_descarta_la_opinion() -> None:
    """Salida real de Gemini: justificación de 1072 chars (límite 1000) anulaba al agente."""
    import json

    from src.level2_agent.agente.modelos import LIMITE_JUSTIFICACION
    from src.level2_agent.agente.validador import validar_salida

    datos = {"resumen": "r", "analisis_tecnico": "a", "es_phishing": False,
             "indicadores_phishing": [], "nivel_severidad": "Medio",
             "justificacion_veredicto": "x" * 1072}
    salida = validar_salida(f"```json\n{json.dumps(datos)}\n```")
    assert salida is not None
    assert len(salida.justificacion_veredicto) == LIMITE_JUSTIFICACION


def test_contenido_en_partes_se_une_como_texto() -> None:
    """Gemini puede devolver content como lista; str(lista) no se podía parsear."""
    from src.level2_agent.agente.invocacion import _texto

    respuesta = SimpleNamespace(content=["Aquí va:\n", {"type": "text", "text": '{"a": 1}'}])
    assert _texto(respuesta) == 'Aquí va:\n{"a": 1}'


@pytest.mark.parametrize(
    ("crudo", "esperado"),
    [
        ("=?utf-8?B?VmVuY2lkYTogRW50cmVnYQ==?=", "Vencida: Entrega"),
        ("\r\n =?utf-8?q?Te_has_registrado?=", "Te has registrado"),  # plegado
        ("Asunto normal", "Asunto normal"),
        ("=?x-desconocida?B?YQ==?=", "=?x-desconocida?B?YQ==?="),  # charset roto: crudo
    ],
)
def test_asunto_rfc2047_se_decodifica(crudo: str, esperado: str) -> None:
    """Bandeja real: los asuntos llegaban como =?utf-8?B?...?= al clasificador y al LLM."""
    from src.level2_agent.normalizacion import normalizar_desde_api

    assert normalizar_desde_api({"subject": crudo, "text": "hola"}).subject == esperado


def test_prompt_incluye_remitente_asunto_dominios_y_criterio() -> None:
    from src.level2_agent.agente import EntradaAgente
    from src.level2_agent.agente.prompt import construir_prompt
    from src.level2_agent.normalizacion import normalizar_desde_api
    from src.level3_logic.scoring import calcular_score_final
    ed = normalizar_desde_api({"subject": "Entrega vencida", "from": "Aula <aula@ucaldas.edu.co>",
                               "text": "Ver https://conecta.ucaldas.edu.co/x y http://[::1"})
    prompt = construir_prompt(EntradaAgente(email_data=ed, score_final=calcular_score_final(ed)))
    assert "ucaldas.edu.co" in prompt.split("REMITENTE:")[1].splitlines()[0]
    assert "aula@" not in prompt  # el remitente va enmascarado
    assert "ASUNTO: Entrega vencida" in prompt
    assert "conecta.ucaldas.edu.co" in prompt.split("DOMINIOS EN ENLACES:")[1].splitlines()[0]
    assert "CRITERIO DE DECISIÓN" in prompt


def test_descarte_del_agente_usa_su_explicacion_y_no_el_umbral_30() -> None:
    from src.level2_agent.agente.modelos import SalidaAgente

    salida = SalidaAgente(resumen="Notificación académica legítima", analisis_tecnico="DKIM pass",
                          es_phishing=False, indicadores_phishing=[], nivel_severidad="Bajo",
                          justificacion_veredicto="Remitente y enlaces de la universidad")
    r = agent._veredicto_a_report("sin_indicadores", 52, [], SimpleNamespace(salida=salida))
    assert (r.veredicto, r.resumen) == ("sin_indicadores", "Notificación académica legítima")
    assert "umbral" not in r.analisis_tecnico
