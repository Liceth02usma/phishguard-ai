"""AC-API-11: extracción estructurada de correo desde captura con Visión IA."""

from __future__ import annotations

import json
import os
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.imagen_extractor import (
    detectar_mime_imagen,
    extraer_correo_desde_imagen,
    parsear_respuesta_vision,
)
from src.api.persistence_repos import CacheVTDoble, RepositorioAnalisisDoble
from src.api.schemas.analisis import ExtraccionImagenResponse

_PNG_HEADER = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
_JPEG_HEADER = b"\xff\xd8\xff\xe0" + b"\x00" * 24
_WEBP_HEADER = b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 20


def _cliente_test() -> TestClient:
    os.environ["API_KEY"] = "test-key"
    app = create_app()
    app.state.repo = RepositorioAnalisisDoble()
    app.state.cache_vt = CacheVTDoble()
    return TestClient(app)


@pytest.mark.ac("AC-API-11")
def test_detectar_mime_por_firma_magica() -> None:
    """Identifica PNG, JPEG y WEBP por bytes mágicos y rechaza otros."""
    assert detectar_mime_imagen(_PNG_HEADER) == "image/png"
    assert detectar_mime_imagen(_JPEG_HEADER) == "image/jpeg"
    assert detectar_mime_imagen(_WEBP_HEADER) == "image/webp"
    assert detectar_mime_imagen(b"GIF89a...") is None
    assert detectar_mime_imagen(b"") is None


@pytest.mark.ac("AC-API-11")
def test_parsear_respuesta_vision_limpia_markdown_y_correos() -> None:
    """Limpia bloques markdown, espacios en correos y genera advertencias si faltan datos."""
    texto = (
        "```json\n"
        + json.dumps(
            {
                "remitente": "Dirección <direccion.ingesistemas @ucaldas.edu.co>",
                "destinatario": "gestudiantes.ingenieriasistemas.d @ ucaldas.edu.co",
                "asunto": "Cupo en la opcional:   Territorio",
                "cuerpo": "PARA: TODOS LOS ESTUDIANTES\r\nVisita https://ejemplo.edu",
                "urls_detectadas": ["https://ejemplo.edu", "", 123],
                "confianza": 94,
            }
        )
        + "\n```"
    )
    resp = parsear_respuesta_vision(
        texto, proveedor="gemini", modelo="gemini-2.5-flash-lite"
    )
    assert resp.remitente == "direccion.ingesistemas@ucaldas.edu.co"
    assert resp.destinatario == "gestudiantes.ingenieriasistemas.d@ucaldas.edu.co"
    assert resp.asunto == "Cupo en la opcional: Territorio"
    assert "PARA: TODOS LOS ESTUDIANTES\n" in resp.cuerpo
    assert resp.urls_detectadas == ["https://ejemplo.edu"]
    assert resp.confianza == 94
    assert resp.advertencias == []

    # Caso incompleto con JSON embebido y advertencias
    incompleto = parsear_respuesta_vision(
        'Texto previo {"remitente": "no-es-correo", "asunto": "", "cuerpo": "corto"} fin',
        proveedor="groq",
        modelo="llama-4",
    )
    assert incompleto.remitente == ""
    assert incompleto.confianza == 0
    assert len(incompleto.advertencias) == 3

    # Sin confianza explícita pero con contenido suficiente → default 85
    sin_confianza = parsear_respuesta_vision(
        json.dumps({"remitente": "a@b.co", "asunto": "Hola", "cuerpo": "Texto suficiente."}),
        proveedor="gemini",
        modelo="gemini-2.5-flash-lite",
    )
    assert sin_confianza.confianza == 85

    with pytest.raises(ValueError):
        parsear_respuesta_vision("texto sin llaves", proveedor="gemini", modelo="m")

    with pytest.raises(ValueError):
        parsear_respuesta_vision("[1, 2, 3]", proveedor="gemini", modelo="m")


@pytest.mark.ac("AC-API-11")
def test_gemini_exitoso_usa_header_api_key_y_no_query() -> None:
    """Invoca Gemini enviando x-goog-api-key en header e inline_data base64."""
    captura_req: dict[str, object] = {}

    dest_real = (
        "gestudiantes.ingenieriasistemas" ".d@ucaldas.edu.co"
    )
    payload_gemini = {
        "remitente": "direccion.ingesistemas@ucaldas.edu.co",
        "destinatario": dest_real,
        "asunto": "Cupo en la opcional: Territorio",
        "cuerpo": "PARA: TODOS LOS ESTUDIANTES SEMESTRE 2027-1",
        "urls_detectadas": [],
        "confianza": 97,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        captura_req["url"] = str(request.url)
        captura_req["headers"] = dict(request.headers)
        captura_req["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": json.dumps(payload_gemini)}]
                        }
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    with patch.dict(
        os.environ,
        {"GOOGLE_API_KEY": "secreto-gemini-test", "LLM_PROVEEDOR": "gemini"},
        clear=False,
    ):
        os.environ.pop("GROQ_API_KEY", None)
        res = extraer_correo_desde_imagen(_JPEG_HEADER, "image/jpeg", transport=transport)

    assert "key=" not in str(captura_req["url"])
    headers = captura_req["headers"]
    assert isinstance(headers, dict)
    assert headers.get("x-goog-api-key") == "secreto-gemini-test"
    assert res.remitente == "direccion.ingesistemas@ucaldas.edu.co"
    assert res.destinatario == "gestudiantes.ingenieriasistemas.d@ucaldas.edu.co"
    assert res.proveedor == "gemini"
    assert res.confianza == 97


@pytest.mark.ac("AC-API-11")
def test_respaldo_a_groq_si_gemini_falla_y_prioridad_groq() -> None:
    """Hace fallback a Groq si Gemini devuelve 500; respeta LLM_PROVEEDOR=groq."""
    llamadas: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        llamadas.append(url)
        if "generativelanguage.googleapis.com" in url:
            return httpx.Response(500, json={"error": "boom"})
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "remitente": "alerta@banco.example",
                                    "destinatario": "victima@empresa.example",
                                    "asunto": "Verifica tu cuenta",
                                    "cuerpo": "Ingresa en https://phish.example",
                                    "urls_detectadas": ["https://phish.example"],
                                    "confianza": 91,
                                }
                            )
                        }
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    with patch.dict(
        os.environ,
        {
            "GOOGLE_API_KEY": "gemini-key",
            "GROQ_API_KEY": "groq-key",
            "LLM_PROVEEDOR": "gemini",
        },
        clear=False,
    ):
        res = extraer_correo_desde_imagen(_PNG_HEADER, "image/png", transport=transport)

    assert any("generativelanguage.googleapis.com" in u for u in llamadas)
    assert any("api.groq.com" in u for u in llamadas)
    assert res.proveedor == "groq"
    assert res.remitente == "alerta@banco.example"

    # Ahora con LLM_PROVEEDOR=groq va directo a Groq sin tocar Gemini
    llamadas.clear()
    with patch.dict(
        os.environ,
        {
            "GOOGLE_API_KEY": "gemini-key",
            "GROQ_API_KEY": "groq-key",
            "LLM_PROVEEDOR": "groq",
        },
        clear=False,
    ):
        res2 = extraer_correo_desde_imagen(_WEBP_HEADER, "image/webp", transport=transport)
    assert len(llamadas) == 1
    assert "api.groq.com" in llamadas[0]
    assert res2.proveedor == "groq"


@pytest.mark.ac("AC-API-11")
def test_endpoint_extract_image_validaciones_auth_y_exito() -> None:
    """Valida 401, 422, 413, 503 y 200 en POST /api/analyses/extract-image."""
    c = _cliente_test()
    headers = {"X-API-Key": "test-key"}

    try:
        # 401 sin X-API-Key
        r_unauth = c.post(
            "/api/analyses/extract-image",
            files={"archivo": ("cap.png", _PNG_HEADER, "image/png")},
        )
        assert r_unauth.status_code == 401

        # 422 sin archivo
        r_missing = c.post("/api/analyses/extract-image", data={}, headers=headers)
        assert r_missing.status_code == 422
        assert r_missing.json()["error"]["codigo"] == "VALIDACION"

        # 422 archivo vacío
        r_empty = c.post(
            "/api/analyses/extract-image",
            files={"archivo": ("empty.png", b"", "image/png")},
            headers=headers,
        )
        assert r_empty.status_code == 422

        # 422 MIME inválido
        r_bad_mime = c.post(
            "/api/analyses/extract-image",
            files={"archivo": ("malo.txt", b"no es una imagen", "text/plain")},
            headers=headers,
        )
        assert r_bad_mime.status_code == 422

        # 413 excede 10 MB
        with patch("src.api.routers.imagen.IMAGEN_MAX_BYTES", 10):
            r_big = c.post(
                "/api/analyses/extract-image",
                files={"archivo": ("grande.png", _PNG_HEADER, "image/png")},
                headers=headers,
            )
        assert r_big.status_code == 413
        assert r_big.json()["error"]["codigo"] == "ENTRADA_GRANDE"

        # 503 sin claves IA configuradas
        with patch.dict(
            os.environ,
            {"GOOGLE_API_KEY": "", "GEMINI_API_KEY": "", "GROQ_API_KEY": ""},
            clear=False,
        ):
            r_503 = c.post(
                "/api/analyses/extract-image",
                files={"archivo": ("cap.jpg", _JPEG_HEADER, "image/jpeg")},
                headers=headers,
            )
        assert r_503.status_code == 503
        assert r_503.json()["error"]["codigo"] == "SERVICIO_NO_DISPONIBLE"

        # 200 éxito con extractor mockeado
        esperado = ExtraccionImagenResponse(
            remitente="soporte@ucaldas.edu.co",
            destinatario="estudiante@ucaldas.edu.co",
            asunto="Aviso importante",
            cuerpo="Contenido completo del mensaje.",
            urls_detectadas=[],
            advertencias=[],
            confianza=96,
            proveedor="gemini",
            modelo="gemini-2.5-flash-lite",
        )
        with patch(
            "src.api.routers.imagen.extraer_correo_desde_imagen",
            return_value=esperado,
        ) as mock_ext:
            r_ok = c.post(
                "/api/analyses/extract-image",
                files={"archivo": ("cap.jpg", _JPEG_HEADER, "image/jpeg")},
                headers=headers,
            )
        assert r_ok.status_code == 200
        mock_ext.assert_called_once()
        body = r_ok.json()
        assert body["remitente"] == "soporte@ucaldas.edu.co"
        assert body["destinatario"] == "estudiante@ucaldas.edu.co"
        assert body["proveedor"] == "gemini"
        assert body["confianza"] == 96
    finally:
        os.environ.pop("API_KEY", None)


@pytest.mark.ac("AC-API-11")
def test_persistido_a_response_extrae_asunto_y_remitente_desde_formato_gmail() -> None:
    """Los correos persistidos desde Gmail (subject/headers) muestran asunto y remitente reales."""
    from src.api.analisis_conversor import persistido_a_response

    doc = {
        "message_id": "1a22995a36d2d8be",
        "origen": "gmail",
        "modo": "produccion",
        "fecha": "2026-11-29T23:17:55.658527Z",
        "duracion_ms": 1200,
        "correo_enmascarado": {
            "subject": "Invitación de GitHub",
            "headers": json.dumps({"From": "n***@github.com", "To": "u***@ucaldas.edu.co"}),
            "textBody": "Te invitaron al repositorio.",
        },
        "score_final": 47,
        "ruta": "heuristica",
        "veredicto": "sospechoso",
        "nivel_severidad": "Medio",
    }
    resp = persistido_a_response(doc)
    assert resp.correo.asunto == "Invitación de GitHub"
    assert resp.correo.remitente == "n***@github.com"
    assert resp.correo.cuerpo_enmascarado == "Te invitaron al repositorio."
