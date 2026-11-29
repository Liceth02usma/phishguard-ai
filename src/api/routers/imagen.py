"""Router para extracción de correos desde capturas con Visión IA."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from src.api.config import IMAGEN_MAX_BYTES
from src.api.deps import APIKeyDep
from src.api.errors import EntradaGrandeError
from src.api.imagen_extractor import detectar_mime_imagen, extraer_correo_desde_imagen
from src.api.schemas.analisis import ExtraccionImagenResponse
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/analyses", tags=["Analisis"])


@router.post("/extract-image", status_code=200, response_model=ExtraccionImagenResponse)
async def post_extract_image(
    request: Request,
    _: APIKeyDep,
) -> ExtraccionImagenResponse:
    """Extrae remitente, destinatario, asunto y cuerpo desde una imagen de correo."""
    form = await request.form()
    archivo = form.get("archivo")
    if archivo is None or not hasattr(archivo, "read"):
        raise RequestValidationError(
            [
                {
                    "loc": ["body", "archivo"],
                    "msg": "Se requiere el archivo de imagen en el campo 'archivo'.",
                    "type": "value_error",
                }
            ]
        )

    contenido = await archivo.read()
    if len(contenido) == 0:
        raise RequestValidationError(
            [
                {
                    "loc": ["body", "archivo"],
                    "msg": "La imagen seleccionada está vacía.",
                    "type": "value_error",
                }
            ]
        )

    if len(contenido) > IMAGEN_MAX_BYTES:
        raise EntradaGrandeError("La imagen excede el límite de 10 MB.")

    mime_real = detectar_mime_imagen(contenido)
    if mime_real is None:
        raise RequestValidationError(
            [
                {
                    "loc": ["body", "archivo"],
                    "msg": "Formato de imagen no soportado. Use PNG, JPG o WEBP.",
                    "type": "value_error",
                }
            ]
        )

    return await run_in_threadpool(extraer_correo_desde_imagen, contenido, mime_real)
