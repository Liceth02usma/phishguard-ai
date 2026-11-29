"""Router de jobs: GET/POST /api/jobs/gmail (spec 012)."""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks
from src.api.deps import APIKeyDep
from src.api.errors import ServicioNoDisponibleError
from src.gmail_integration.gmail_auth import ruta_secreto

router = APIRouter(prefix="/jobs/gmail", tags=["Jobs"])
logger = logging.getLogger(__name__)

# R6: estado real del último ciclo (antes el GET devolvía siempre ceros).
_ultimo_ciclo: str | None = None
_fallidos = 0
_procesados_ultimo_ciclo = 0
_en_curso = False


def _run_ciclo_gmail() -> None:
    """Ejecuta un ciclo único de polling de Gmail en background.

    Requiere token.json en la raíz (creado por el primer arranque del poller).
    Falla silenciosamente si las credenciales no están disponibles.
    """
    global _ultimo_ciclo, _fallidos, _procesados_ultimo_ciclo, _en_curso
    _ultimo_ciclo = datetime.now(tz=UTC).isoformat()
    _en_curso = True
    procesados = 0
    try:
        from src.gmail_integration.gmail_auth import authenticate_gmail
        from src.gmail_integration.gmail_poller import process_message
        from src.gmail_integration.gmail_reader import (
            get_gmail_service,
            list_unread_messages,
        )

        creds = authenticate_gmail()
        service = get_gmail_service(creds)
        msg_ids = list_unread_messages(service, max_results=5)
        logger.info("Ciclo manual: %s correos encontrados", len(msg_ids))
        for msg_id in msg_ids:
            process_message(service, msg_id)
            procesados += 1
        _procesados_ultimo_ciclo = procesados
    except Exception as exc:
        _fallidos += 1
        logger.warning("Ciclo de polling fallido: %s", exc)
    finally:
        _en_curso = False


@router.get("")
async def get_jobs_gmail(_: APIKeyDep) -> dict[str, object]:
    """Estado del poller."""
    return {
        "ultimo_ciclo": _ultimo_ciclo,
        "pendientes": 0,
        "fallidos": _fallidos,
        "procesados": _procesados_ultimo_ciclo,
        "en_curso": _en_curso,
    }


@router.post("/run")
async def post_jobs_gmail_run(
    _: APIKeyDep,
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    """Forzar un ciclo del poller en background (Art. V.8: sin roles)."""
    # R6: sin credenciales el ciclo fallaría en silencio; se informa 503.
    if not (
        os.path.exists(ruta_secreto("credenciales.json"))
        or os.path.exists(ruta_secreto("token.json"))
    ):
        raise ServicioNoDisponibleError("gmail")
    background_tasks.add_task(_run_ciclo_gmail)
    return {
        "estado": "iniciado",
        "ultimo_ciclo": _ultimo_ciclo,
        "pendientes": 0,
        "fallidos": _fallidos,
        "procesados": _procesados_ultimo_ciclo,
        "en_curso": True,
    }
