"""Cuentas de Gmail conectadas por usuario (MVP): OAuth con Google + poller.

Cada persona inicia sesión con su cuenta de Google. El refresh token se guarda
cifrado (Fernet, TOKEN_CIFRADO_KEY) y el análisis reutiliza process_message.
Sin MongoDB, las cuentas viven en memoria y se pierden al reiniciar.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import requests
from cryptography.fernet import Fernet, InvalidToken
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.id_token import verify_oauth2_token
from google_auth_oauthlib.flow import Flow
from itsdangerous import URLSafeTimedSerializer

logger = logging.getLogger(__name__)

SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/gmail.modify",
]
TOKEN_URI = "https://oauth2.googleapis.com/token"
REVOCAR_URI = "https://oauth2.googleapis.com/revoke"

_memoria: dict[str, str] = {}
_coleccion: Any = None


class ConfiguracionGoogleError(RuntimeError):
    """Falta una variable de entorno necesaria para OAuth o el cifrado."""


def configurado() -> bool:
    """True si OAuth y la clave de cifrado están definidos."""
    claves = (
        "GOOGLE_OAUTH_CLIENT_ID",
        "GOOGLE_OAUTH_CLIENT_SECRET",
        "GOOGLE_OAUTH_REDIRECT_URI",
        "TOKEN_CIFRADO_KEY",
    )
    return all(os.environ.get(c) for c in claves)


def _env(nombre: str) -> str:
    valor = os.environ.get(nombre, "")
    if not valor:
        raise ConfiguracionGoogleError(f"Falta {nombre}")
    return valor


def _fernet() -> Fernet:
    return Fernet(_env("TOKEN_CIFRADO_KEY").encode())


def _serializador(sal: str) -> URLSafeTimedSerializer:
    # La clave de cifrado sirve también de secreto de firma; las sales separan usos.
    return URLSafeTimedSerializer(_env("TOKEN_CIFRADO_KEY"), salt=sal)


def firmar(sal: str, valor: dict[str, str]) -> str:
    return _serializador(sal).dumps(valor)


def verificar(sal: str, token: str, max_edad: int = 600) -> dict[str, str] | None:
    """Devuelve el payload firmado o None si está manipulado o caducó."""
    from itsdangerous import BadData

    try:
        return _serializador(sal).loads(token, max_age=max_edad)  # type: ignore[no-any-return]
    except BadData:
        return None


# --- Almacén de refresh tokens (cifrados) ---


def _coleccion_mongo() -> Any:
    global _coleccion
    uri = os.environ.get("MONGODB_ATLAS_CLUSTER_URI", "")
    if not uri:
        return None
    if _coleccion is None:
        from pymongo import MongoClient

        client: Any = MongoClient(uri, serverSelectionTimeoutMS=3000)
        _coleccion = client["phishguard"]["cuentas_gmail"]
    return _coleccion


def guardar_cuenta(email: str, refresh_token: str) -> None:
    cifrado = _fernet().encrypt(refresh_token.encode()).decode()
    col = _coleccion_mongo()
    if col is not None:
        col.update_one({"email": email}, {"$set": {"refresh_token": cifrado}}, upsert=True)
    else:
        logger.warning("MONGODB_ATLAS_CLUSTER_URI ausente: cuenta Gmail solo en memoria")
        _memoria[email] = cifrado


def obtener_refresh_token(email: str) -> str | None:
    col = _coleccion_mongo()
    if col is not None:
        doc = col.find_one({"email": email})
        cifrado = doc["refresh_token"] if doc else None
    else:
        cifrado = _memoria.get(email)
    if cifrado is None:
        return None
    try:
        return _fernet().decrypt(cifrado.encode()).decode()
    except InvalidToken:
        logger.error("No se pudo descifrar el token de una cuenta: revisar TOKEN_CIFRADO_KEY")
        return None


def borrar_cuenta(email: str) -> None:
    col = _coleccion_mongo()
    if col is not None:
        col.delete_one({"email": email})
    _memoria.pop(email, None)


def reiniciar_almacen_memoria() -> None:
    """Solo tests: vacía el almacén en memoria."""
    _memoria.clear()


# --- OAuth ---


def _flow() -> Flow:
    config = {
        "web": {
            "client_id": _env("GOOGLE_OAUTH_CLIENT_ID"),
            "client_secret": _env("GOOGLE_OAUTH_CLIENT_SECRET"),
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": TOKEN_URI,
        }
    }
    # PKCE desactivado: el flujo es confidencial (con client_secret) y cada
    # petición crea su propio Flow, así que no hay verifier que conservar.
    return Flow.from_client_config(
        config,
        scopes=SCOPES,
        redirect_uri=_env("GOOGLE_OAUTH_REDIRECT_URI"),
        autogenerate_code_verifier=False,
    )


def url_autorizacion(state: str) -> str:
    url, _ = _flow().authorization_url(
        state=state, access_type="offline", prompt="consent", include_granted_scopes="true"
    )
    return url


def intercambiar_codigo(code: str) -> str:
    """Canjea el código por tokens, guarda el refresh token y devuelve el email."""
    flow = _flow()
    flow.fetch_token(code=code)
    creds = flow.credentials
    if not creds.refresh_token or not creds.id_token:
        raise ConfiguracionGoogleError("Google no devolvió refresh_token/id_token")
    info = verify_oauth2_token(creds.id_token, Request(), _env("GOOGLE_OAUTH_CLIENT_ID"))
    if not info.get("email_verified"):
        raise ConfiguracionGoogleError("El correo de la cuenta no está verificado")
    email = str(info["email"])
    guardar_cuenta(email, creds.refresh_token)
    return email


def credenciales_de(email: str) -> Credentials | None:
    refresh = obtener_refresh_token(email)
    if refresh is None:
        return None
    creds = Credentials(
        token=None,
        refresh_token=refresh,
        token_uri=TOKEN_URI,
        client_id=_env("GOOGLE_OAUTH_CLIENT_ID"),
        client_secret=_env("GOOGLE_OAUTH_CLIENT_SECRET"),
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return creds


def revocar_y_borrar(email: str) -> None:
    """Revoca el acceso en Google (si se puede) y borra el token local."""
    refresh = obtener_refresh_token(email)
    if refresh:
        try:
            requests.post(REVOCAR_URI, params={"token": refresh}, timeout=5)
        except requests.RequestException as exc:
            logger.warning("No se pudo revocar el token en Google: %s", exc)
    borrar_cuenta(email)


def analizar_cuenta(email: str) -> int:
    """Analiza los correos no leídos de la cuenta con el pipeline del poller."""
    from src.gmail_integration.gmail_poller import process_message
    from src.gmail_integration.gmail_reader import get_gmail_service, list_unread_messages

    creds = credenciales_de(email)
    if creds is None:
        return 0
    service = get_gmail_service(creds)
    ids = list_unread_messages(service, max_results=5)
    for msg_id in ids:
        process_message(service, msg_id)
    return len(ids)
