"""Descripciones humanas de los genes del clasificador (R4).

Claves = nombres de MAPEO_INDICES (genetic_logic.py). Un test garantiza que
ninguno falte, así que agregar un gen sin descripción rompe la suite.
"""

from __future__ import annotations

DESCRIPCIONES_INDICADORES: dict[str, str] = {
    "dominio_externo": "El remitente pertenece a un dominio externo a la organización.",
    "nombre_display_sospechoso": "El nombre visible del remitente no coincide con su dirección.",
    "dominio_gratuito": "El remitente usa un servicio de correo gratuito.",
    "suplantacion_marca": "Se menciona una marca conocida desde un remitente no oficial.",
    "destinatario_undisclosed": "El destinatario no aparece explícitamente (lista oculta).",
    "asunto_urgencia": "El asunto transmite urgencia para forzar una acción rápida.",
    "asunto_financiero": "El asunto hace referencia a dinero o pagos.",
    "asunto_premio": "El asunto ofrece un premio o recompensa.",
    "asunto_amenaza": "El asunto contiene una amenaza o consecuencia negativa.",
    "asunto_verificacion": "El asunto pide verificar o confirmar datos.",
    "asunto_corto": "El asunto es demasiado corto para ser un mensaje legítimo.",
    "envio_madrugada": "El correo fue enviado en horas de madrugada (0–4 h).",
    "zona_horaria_inconsistente": "La zona horaria del envío no es coherente con el remitente.",
    "solicita_credenciales": "El correo solicita contraseñas o credenciales.",
    "solicita_datos_bancarios": "El correo solicita datos bancarios.",
    "errores_ortograficos": "El texto contiene errores ortográficos frecuentes en fraudes.",
    "mezcla_idiomas": "El texto mezcla idiomas de forma inusual.",
    "fecha_limite": "El correo impone una fecha límite para actuar.",
    "apelacion_miedo": "El correo apela al miedo o a la alarma.",
    "telefono_detectado": "El correo incluye un número de teléfono.",
    "cuerpo_corto": "El cuerpo del correo es demasiado breve.",
    "solo_enlace_sin_texto": "El correo contiene solo un enlace, sin texto explicativo.",
    "promesa_beneficio": "El correo promete un beneficio económico o personal.",
    "accion_legal": "El correo amenaza con acciones legales.",
    "instruccion_confidencialidad": "El correo pide mantener el mensaje en secreto.",
    "ip_en_cuerpo": "El cuerpo del correo contiene una dirección IP.",
    "url_acortada": "El correo contiene una URL acortada, que oculta el destino.",
    "url_con_ip": "Un enlace apunta directamente a una dirección IP.",
    "mismatch_dominio_url": "El texto del enlace no coincide con su destino real.",
    "protocolo_http_inseguro": "Un enlace usa HTTP sin cifrado.",
    "palabras_clave_url": "Una URL contiene palabras típicas de phishing (login, verify...).",
    "multiples_urls": "El correo contiene varias URLs.",
    "premio_sorteo_es": "Ofrece un premio, sorteo o regalo (ganaste, reclama, iPhone...).",
    "solicita_datos_financieros_es": "Pide datos financieros: tarjeta, CVV, transferencia o cuenta bancaria.",
    "urgencia_es": "Presiona con un plazo inmediato (antes del cierre de hoy, de inmediato).",
    "documento_compartido_es": "Pide revisar o aprobar un documento en un portal externo.",
    "factura_pago_es": "Menciona una factura pendiente, orden de compra o despacho.",
}
