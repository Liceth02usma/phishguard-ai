"""Bloque F: los correos ya analizados no deben ocupar las plazas del ciclo del poller."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest


def _servicio(ids: list[str]) -> MagicMock:
    svc = MagicMock()
    svc.users.return_value.messages.return_value.list.return_value.execute.return_value = {
        "messages": [{"id": i} for i in ids]
    }
    return svc


def test_listar_pendientes_salta_los_ya_analizados(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.gmail_integration import gmail_poller

    analizados = {f"v{i}" for i in range(6)}
    monkeypatch.setattr(gmail_poller, "_ya_analizado", lambda m: m in analizados)
    ids = [f"v{i}" for i in range(6)] + ["n1", "n2", "n3"]
    assert gmail_poller.listar_pendientes(_servicio(ids), limite=2) == ["n1", "n2"]


def test_listar_pendientes_pide_una_ventana_mayor_que_el_limite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.gmail_integration import gmail_poller

    monkeypatch.setattr(gmail_poller, "_ya_analizado", lambda m: False)
    svc = _servicio(["a"])
    gmail_poller.listar_pendientes(svc, limite=5)
    lista = svc.users.return_value.messages.return_value.list
    assert lista.call_args.kwargs["maxResults"] > 5
