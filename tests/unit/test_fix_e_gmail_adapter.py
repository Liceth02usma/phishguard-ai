"""Bloque E: GmailReal.archivar y crear_etiqueta usan la API real (users().…)."""

from __future__ import annotations

from unittest.mock import MagicMock

from src.level2_agent.acciones.gmail_adapter import GmailReal


def _servicio() -> MagicMock:
    # spec=["users"]: como el recurso real de Gmail, no expone messages()/labels() directo
    svc = MagicMock(spec=["users"])
    svc.users.return_value.labels.return_value.list.return_value.execute.return_value = {
        "labels": [{"id": "L1", "name": "Phishing Alertas"}]
    }
    return svc


def test_archivar_quita_inbox_via_users() -> None:
    svc = _servicio()
    GmailReal(svc).archivar("m1")
    modify = svc.users.return_value.messages.return_value.modify
    assert modify.call_args.kwargs["body"] == {"removeLabelIds": ["INBOX"]}


def test_crear_etiqueta_reutiliza_la_existente() -> None:
    assert GmailReal(_servicio()).crear_etiqueta("Phishing Alertas") == "L1"


def test_crear_etiqueta_crea_si_no_existe() -> None:
    svc = _servicio()
    svc.users.return_value.labels.return_value.create.return_value.execute.return_value = {
        "id": "L2"
    }
    assert GmailReal(svc).crear_etiqueta("Otra") == "L2"


def test_etiquetar_devuelve_el_id_de_la_etiqueta() -> None:
    svc = _servicio()
    assert GmailReal(svc).etiquetar("m1", "Phishing Alertas") == "L1"
    body = svc.users.return_value.messages.return_value.modify.call_args.kwargs["body"]
    assert body == {"addLabelIds": ["L1"], "removeLabelIds": ["UNREAD"]}
