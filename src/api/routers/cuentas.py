"""Router de cuentas Gmail por usuario (MVP): /api/cuentas/google/*.

Login e inicio de sesión con Google; la sesión es una cookie firmada con el
email de la cuenta. Las rutas de usuario no piden X-API-Key: la identidad es la
cookie de sesión.
"""

from __future__ import annotations

import logging
import os
import secrets
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from src.api.errors import NoAutenticadoError, ServicioNoDisponibleError
from src.gmail_integration import cuentas_google as gg

router = APIRouter(prefix="/cuentas/google", tags=["Cuentas Gmail"])
logger = logging.getLogger(__name__)

COOKIE_ESTADO = "pg_estado"
COOKIE_SESION = "pg_cuenta"


def _front() -> str:
    return os.environ.get("FRONT_URL", "/")


def _cookie_sesion(response: Response, email: str) -> None:
    # SameSite=None + Secure: el front (pages.dev) llama a la API (onrender) en otro sitio.
    response.set_cookie(
        COOKIE_SESION, gg.firmar("sesion", {"email": email}),
        httponly=True, secure=True, samesite="none", max_age=60 * 60 * 24 * 30,
    )


def _email_sesion(request: Request) -> str:
    token = request.cookies.get(COOKIE_SESION)
    datos = gg.verificar("sesion", token, max_edad=60 * 60 * 24 * 30) if token else None
    if not datos:
        raise NoAutenticadoError()
    return datos["email"]


@router.get("/demo", include_in_schema=False)
async def demo() -> FileResponse:
    """Página mínima con el botón de conexión (mismo origen que la API, sin CORS)."""
    return FileResponse(Path(__file__).resolve().parents[1] / "static" / "cuenta_gmail.html")


@router.get("/login")
async def login() -> RedirectResponse:
    """Redirige a la pantalla de consentimiento de Google."""
    if not gg.configurado():
        raise ServicioNoDisponibleError("gmail")
    nonce = secrets.token_urlsafe(16)
    respuesta = RedirectResponse(gg.url_autorizacion(gg.firmar("estado", {"n": nonce})))
    # El nonce va también en cookie: el callback comprueba que es el mismo navegador.
    respuesta.set_cookie(COOKIE_ESTADO, nonce, httponly=True, secure=True,
                         samesite="lax", max_age=600)
    return respuesta


@router.get("/callback")
async def callback(request: Request, code: str = "", state: str = "") -> RedirectResponse:
    """Google devuelve aquí: guarda la cuenta y abre el front."""
    nonce_cookie = request.cookies.get(COOKIE_ESTADO, "")
    datos = gg.verificar("estado", state) if state else None
    if not code or not datos or not nonce_cookie or datos.get("n") != nonce_cookie:
        return RedirectResponse(f"{_front()}?gmail=error")
    try:
        email = gg.intercambiar_codigo(code)
    except Exception as exc:
        logger.warning("Fallo al conectar Gmail: %s", exc)
        return RedirectResponse(f"{_front()}?gmail=error")
    respuesta = RedirectResponse(f"{_front()}?gmail=conectado")
    _cookie_sesion(respuesta, email)
    respuesta.delete_cookie(COOKIE_ESTADO)
    return respuesta


@router.get("/yo")
async def yo(request: Request) -> dict[str, object]:
    """Cuenta de la sesión y si sigue conectada."""
    token = request.cookies.get(COOKIE_SESION)
    datos = gg.verificar("sesion", token, max_edad=60 * 60 * 24 * 30) if token else None
    if not datos:
        return {"conectada": False, "email": None}
    conectada = gg.obtener_refresh_token(datos["email"]) is not None
    return {"conectada": conectada, "email": datos["email"]}


def _analizar_en_background(email: str) -> None:
    try:
        n = gg.analizar_cuenta(email)
        logger.info("Ciclo de cuenta Gmail: %s correos procesados", n)
    except Exception as exc:
        logger.warning("Ciclo de cuenta Gmail fallido: %s", exc)


@router.post("/analizar", status_code=202)
async def analizar(request: Request, background: BackgroundTasks) -> dict[str, str]:
    """Analiza los correos no leídos de la cuenta de la sesión, en background."""
    email = _email_sesion(request)
    if gg.obtener_refresh_token(email) is None:
        raise NoAutenticadoError()
    background.add_task(_analizar_en_background, email)
    return {"estado": "iniciado"}


@router.delete("")
async def desconectar(request: Request) -> Response:
    """Revoca el acceso en Google, borra el token y cierra la sesión."""
    email = _email_sesion(request)
    gg.revocar_y_borrar(email)
    respuesta = Response(status_code=204)
    respuesta.delete_cookie(COOKIE_SESION, secure=True, samesite="none")
    return respuesta
