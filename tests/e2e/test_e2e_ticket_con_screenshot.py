"""E2E: POST /api/analyses (producción) → pipeline real → HCTI → ticket Jira.

Solo se simulan las fronteras HTTP externas (Jira vía requests, HCTI vía httpx).
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.persistence_repos import CacheVTDoble, RepositorioAnalisisDoble
from src.level2_agent.acciones.ejecutor import _procesados


def test_correo_malicioso_crea_ticket_con_imagen_y_huella(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for k, v in {
        "ACCIONES_DRY_RUN": "false", "JIRA_INSTANCE_URL": "https://x.atlassian.net",
        "JIRA_USER_EMAIL": "u@x.co", "JIRA_API_TOKEN": "t", "JIRA_PROYECTO": "SOC",
        "HCTI_API_ID": "i", "HCTI_API_KEY": "k",
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("MONGODB_ATLAS_CLUSTER_URI", raising=False)
    _procesados.clear()
    os.environ["API_KEY"] = "test-key"
    app = create_app()
    app.state.repo = RepositorioAnalisisDoble()
    app.state.cache_vt = CacheVTDoble()

    hcti = MagicMock(status_code=200)
    hcti.json.return_value = {"url": "https://hcti.io/v1/image/e2e.png"}
    busqueda = MagicMock()
    busqueda.json.return_value = {"issues": []}
    creado = MagicMock()
    creado.json.return_value = {"key": "SOC-7"}

    with (
        patch("src.level2_agent.screenshots.hcti_adapter.httpx.post", return_value=hcti),
        patch("requests.get", return_value=busqueda),
        patch("requests.post", return_value=creado) as jira_post,
    ):
        r = TestClient(app).post(
            "/api/analyses",
            json={"modo": "muestra", "muestra": "malicious", "dry_run": False},
            headers={"X-API-Key": "test-key"},
        )

    assert r.status_code == 201
    assert r.json()["resultado"]["ticket"]["clave"] == "SOC-7"
    campos = jira_post.call_args.kwargs["json"]["fields"]
    assert campos["project"]["key"] == "SOC"
    assert campos["labels"][0].startswith("huella-")
    assert "!https://hcti.io/v1/image/e2e.png!" in campos["description"]
