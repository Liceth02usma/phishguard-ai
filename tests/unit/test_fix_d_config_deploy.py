"""Bloque D: configuración de despliegue (Jira, HCTI; demo en dry-run desde 2026-12-07)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]  # PyYAML llega vía langchain, sin stubs

RAIZ = Path(__file__).resolve().parents[2]


def _env_render() -> dict[str, dict[str, Any]]:
    datos = yaml.safe_load((RAIZ / "render.yaml").read_text(encoding="utf-8"))
    return {v["key"]: v for v in datos["services"][0]["envVars"]}


def test_render_declara_jira_y_hcti_como_secretos() -> None:
    env = _env_render()
    for clave in ("JIRA_INSTANCE_URL", "JIRA_USER_EMAIL", "JIRA_API_TOKEN",
                  "HCTI_API_ID", "HCTI_API_KEY"):
        assert env[clave].get("sync") is False, clave


def test_render_declara_proyecto_y_tipo_de_jira() -> None:
    env = _env_render()
    assert "JIRA_PROYECTO" in env and "JIRA_TIPO_TICKET" in env


def test_render_despliega_la_demo_en_dry_run() -> None:
    """Decisión 2026-12-07: la demo analiza sin tocar Gmail ni Jira."""
    assert _env_render()["ACCIONES_DRY_RUN"]["value"] == "true"


def test_render_confia_en_la_autenticacion_de_gmail() -> None:
    assert _env_render()["AUTHSERV_ID"]["value"] == "mx.google.com"


def test_dockerfile_no_fija_el_dry_run() -> None:
    assert "ACCIONES_DRY_RUN" not in (RAIZ / "Dockerfile").read_text(encoding="utf-8")
