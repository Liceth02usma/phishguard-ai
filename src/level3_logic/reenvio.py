"""Utilidades para correos reenviados y verificación de dominios confiables.

Permite desenvolver encabezados de reenvío (Gmail, Outlook, Apple Mail)
cuando un usuario reenvía un mensaje a la bandeja de análisis, para que el
evaluador genético analice el remitente original en lugar de penalizar la
cuenta que reenvió el correo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_PREFIJO_REENVIO = re.compile(r"^\s*(?:fwd?|rv)\s*:\s*", re.IGNORECASE)
_MARCADOR_REENVIO = re.compile(
    r"(?:"
    r"-{2,}\s*(?:forwarded\s+message|mensaje\s+reenviado)\s*-{2,}"
    r"|begin\s+forwarded\s+message\s*:"
    r"|inicio\s+del\s+mensaje\s+reenviado\s*:"
    r")",
    re.IGNORECASE,
)
_LINEA_FROM = re.compile(
    r"^\s*(?:from|de)\s*:\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
_LINEA_SUBJECT = re.compile(
    r"^\s*(?:subject|asunto)\s*:\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
_ETIQUETA_HTML = re.compile(r"<[^>]+>")
_EMAIL_RE = re.compile(r"([a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,})", re.IGNORECASE)


@dataclass(frozen=True)
class InfoReenvio:
    """Metadatos originales extraídos de un correo reenviado."""

    es_reenviado: bool = False
    remitente_display: str = ""
    remitente_email: str = ""
    remitente_dominio: str = ""
    asunto_original: str = ""


def _html_plano_basico(html: str) -> str:
    """Convierte saltos de bloque HTML a líneas y elimina etiquetas."""
    if not html:
        return ""
    con_saltos = re.sub(r"</?(?:br|p|div|tr|li|h[1-6])[^>]*>", "\n", html, flags=re.IGNORECASE)
    sin_tags = _ETIQUETA_HTML.sub(" ", con_saltos)
    return (
        sin_tags.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .replace("&nbsp;", " ")
    )


def _parsear_remitente_linea(valor: str) -> tuple[str, str, str]:
    """Extrae (display, email, dominio) desde una línea From/De."""
    limpio = valor.strip()
    display = ""
    email = ""

    if "<" in limpio and ">" in limpio:
        display = limpio.split("<", 1)[0].strip().strip('"').strip("'").lower()
        candidato = limpio.split("<", 1)[1].split(">", 1)[0].strip().lower()
        if "@" in candidato:
            email = candidato
    if not email:
        match = _EMAIL_RE.search(limpio)
        if match:
            email = match.group(1).strip().lower()
            prefijo = limpio[: match.start()].strip().strip('"').strip("'").strip("<>()")
            if prefijo:
                display = prefijo.lower()

    dominio = email.split("@", 1)[-1].strip() if "@" in email else ""
    return display, email, dominio


def desenvolver_reenvio(subject: str, text_body: str, html_body: str) -> InfoReenvio:
    """Detecta si el correo fue reenviado y extrae remitente/asunto original.

    Solo se activa cuando existe prefijo de reenvío en el asunto (Fwd:/RV:/FW:)
    o un marcador explícito de mensaje reenviado en el cuerpo.
    """
    tiene_prefijo = bool(_PREFIJO_REENVIO.match(subject or ""))
    cuerpo = text_body if text_body and text_body.strip() else _html_plano_basico(html_body)
    marcador = _MARCADOR_REENVIO.search(cuerpo)

    if not tiene_prefijo and not marcador:
        return InfoReenvio(es_reenviado=False)

    bloque = cuerpo[marcador.end() : marcador.end() + 900] if marcador else cuerpo[:900]

    display = email = dominio = ""
    m_from = _LINEA_FROM.search(bloque)
    if m_from:
        display, email, dominio = _parsear_remitente_linea(m_from.group(1))

    asunto_orig = ""
    m_subj = _LINEA_SUBJECT.search(bloque)
    if m_subj:
        asunto_orig = m_subj.group(1).strip()
    elif tiene_prefijo:
        asunto_orig = _PREFIJO_REENVIO.sub("", subject).strip()

    return InfoReenvio(
        es_reenviado=True,
        remitente_display=display,
        remitente_email=email,
        remitente_dominio=dominio,
        asunto_original=asunto_orig,
    )


def es_dominio_confiable(dominio: str, dominios_conocidos: set[str]) -> bool:
    """True si `dominio` coincide exactamente o es subdominio de alguno en la lista."""
    d = dominio.strip().lower().rstrip(".")
    if not d:
        return False
    for base in dominios_conocidos:
        b = base.strip().lower().rstrip(".")
        if not b:
            continue
        if d == b or d.endswith("." + b):
            return True
    return False


def es_host_acortador(host: str, shorteners: list[str] | tuple[str, ...]) -> bool:
    """True si el host de la URL es exactamente un acortador conocido o subdominio suyo."""
    h = host.strip().lower().rstrip(".")
    if not h:
        return False
    return any(h == sh or h.endswith("." + sh) for sh in shorteners)
