"""E2E de cuentas Gmail: levanta uvicorn real y recorre el flujo por HTTP.

Uso:  python scripts/e2e_cuentas_gmail.py

Cubre todo lo que no sale de este equipo: página del botón, redirección a Google,
estado de sesión, análisis sin sesión y el retorno de Google con estado inválido.
NO cubre el consentimiento real de Google ni el intercambio del código; eso
requiere credenciales OAuth reales (ver docs/contratos_frontend.md).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
from cryptography.fernet import Fernet

RAIZ = Path(__file__).resolve().parent.parent
PUERTO = 8765
BASE = f"http://127.0.0.1:{PUERTO}"


def _entorno() -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        GOOGLE_OAUTH_CLIENT_ID="e2e-cid",
        GOOGLE_OAUTH_CLIENT_SECRET="e2e-secreto",
        GOOGLE_OAUTH_REDIRECT_URI=f"{BASE}/api/cuentas/google/callback",
        FRONT_URL=f"{BASE}/api/cuentas/google/demo",
        TOKEN_CIFRADO_KEY=Fernet.generate_key().decode(),
        MONGODB_ATLAS_CLUSTER_URI="",  # almacén en memoria, nunca la base real
        API_KEY="",
    )
    return env


def _esperar_servidor(proc: subprocess.Popen[bytes]) -> None:
    for _ in range(60):
        if proc.poll() is not None:
            raise SystemExit("uvicorn terminó antes de arrancar")
        try:
            if httpx.get(f"{BASE}/api/health", timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise SystemExit("uvicorn no respondió en 30 s")


def _comprobar(nombre: str, condicion: bool, detalle: str = "") -> bool:
    marca = "OK  " if condicion else "FALLO"
    print(f"[{marca}] {nombre}" + (f" — {detalle}" if detalle and not condicion else ""))
    return condicion


def main() -> int:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.api.app:create_app", "--factory",
         "--host", "127.0.0.1", "--port", str(PUERTO)],
        cwd=RAIZ, env=_entorno(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    resultados: list[bool] = []
    try:
        _esperar_servidor(proc)
        with httpx.Client(base_url=BASE, timeout=10, follow_redirects=False) as c:
            demo = c.get("/api/cuentas/google/demo")
            resultados.append(_comprobar(
                "página del botón responde 200",
                demo.status_code == 200 and "Conectar mi cuenta de Google" in demo.text,
                f"status={demo.status_code}",
            ))

            login = c.get("/api/cuentas/google/login")
            loc = login.headers.get("location", "")
            resultados.append(_comprobar(
                "login redirige a Google con estado",
                login.status_code in (302, 307)
                and loc.startswith("https://accounts.google.com/")
                and "state=" in loc and "client_id=e2e-cid" in loc,
                f"status={login.status_code} location={loc[:80]}",
            ))

            yo = c.get("/api/cuentas/google/yo").json()
            resultados.append(_comprobar(
                "sin sesión: yo dice no conectada",
                yo == {"conectada": False, "email": None}, str(yo),
            ))

            analizar = c.post("/api/cuentas/google/analizar")
            resultados.append(_comprobar(
                "analizar sin sesión da 401",
                analizar.status_code == 401, f"status={analizar.status_code}",
            ))

            cb = c.get("/api/cuentas/google/callback?code=x&state=falso")
            resultados.append(_comprobar(
                "callback con estado falso vuelve con gmail=error",
                cb.headers.get("location", "").endswith("?gmail=error"),
                cb.headers.get("location", ""),
            ))

            sin_cuenta = c.delete("/api/cuentas/google")
            resultados.append(_comprobar(
                "desconectar sin sesión da 401",
                sin_cuenta.status_code == 401, f"status={sin_cuenta.status_code}",
            ))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        if proc.returncode not in (0, None, -15) and proc.stderr:
            print("stderr de uvicorn:", proc.stderr.read().decode(errors="replace")[-1500:])

    ok = all(resultados)
    print(f"\n{sum(resultados)}/{len(resultados)} comprobaciones OK")
    print("NO probado aquí: consentimiento real de Google, intercambio del código, "
          "análisis con Gmail real.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
