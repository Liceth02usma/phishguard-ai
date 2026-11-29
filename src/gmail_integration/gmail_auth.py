import os
import json
import logging
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly",
          "https://www.googleapis.com/auth/gmail.modify"]


_RAIZ = os.path.join(os.path.dirname(__file__), "..", "..")


def ruta_secreto(nombre: str) -> str:
    """Ruta del archivo: raíz del proyecto o /etc/secrets (Secret Files de Render en Docker)."""
    for base in (_RAIZ, "/etc/secrets"):
        ruta = os.path.join(base, nombre)
        if os.path.exists(ruta):
            return ruta
    return os.path.join(_RAIZ, nombre)


def authenticate_gmail() -> Credentials:
    creds = None
    token_path = ruta_secreto("token.json")
    creds_path = ruta_secreto("credenciales.json")

    if os.path.exists(token_path):
        with open(token_path, "r") as f:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(creds_path):
                raise FileNotFoundError(
                    "No se encuentra credenciales.json. "
                    "Descárgalo desde Google Cloud Console y colócalo en la raíz del proyecto."
                )
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)

        try:
            with open(token_path, "w") as f:
                f.write(creds.to_json())
            logger.info("Token guardado en %s", token_path)
        except OSError as exc:  # Secret Files de Render son de solo lectura
            logger.warning("No se pudo guardar el token (se usa en memoria): %s", exc)

    return creds
