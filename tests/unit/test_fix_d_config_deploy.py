"""Bloque D: la configuración de despliegue habilita acciones reales, Jira y HCTI."""

from __future__ import annotations

from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]


def _env_render() -> dict[str, dict]:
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


def test_render_activa_las_acciones_reales() -> None:
    assert _env_render()["ACCIONES_DRY_RUN"]["value"] == "false"


def test_dockerfile_no_fija_el_dry_run() -> None:
    assert "ACCIONES_DRY_RUN" not in (RAIZ / "Dockerfile").read_text(encoding="utf-8")
