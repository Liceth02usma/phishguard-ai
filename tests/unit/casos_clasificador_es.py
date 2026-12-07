"""Casos de aceptación del clasificador TF-IDF en español (21 = 7 + 7 + 7).

Escritos a mano y FUERA del entrenamiento: el generador del dataset no debe
producir ninguno de estos textos (lo verifica test_clasificador_texto.py).

- PHISHING: score > 75 (ruta maliciosa directa).
- NORMALES: score < 30 (ruta benigna directa).
- INTERMEDIOS: solo se prohíbe el extremo equivocado según su etiqueta real:
  legítimo → score ≤ 75 (nunca malicioso sin LLM);
  phishing sutil → score ≥ 30 (nunca benigno sin LLM).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Caso:
    id: str
    asunto: str
    cuerpo: str
    es_phishing: bool

    @property
    def texto(self) -> str:
        return f"{self.asunto}\n{self.cuerpo}"


PHISHING: tuple[Caso, ...] = (
    Caso(
        "P1",
        "Su clave dinámica fue bloqueada",
        "Estimado cliente, por seguridad su clave dinámica fue bloqueada. Ingrese aquí "
        "http://bancol0mbia-seguro.xyz/reactivar para reactivarla en las próximas 24 horas "
        "o su cuenta será cancelada definitivamente.",
        True,
    ),
    Caso(
        "P2",
        "¡Felicidades! Ganó un iPhone 16",
        "Usted ha sido seleccionado como ganador de nuestro sorteo mensual. Reclame su premio "
        "ingresando sus datos personales y el número de tarjeta para pagar el envío de $9.900.",
        True,
    ),
    Caso(
        "P3",
        "Envío retenido en bodega",
        "Su paquete no pudo ser entregado por falta de pago de la tasa de aduana. Pague 3.500 "
        "COP en el siguiente enlace https://rastreo-envios.top/pago para reprogramar la entrega.",
        True,
    ),
    Caso(
        "P4",
        "Su buzón alcanzó el límite de almacenamiento",
        "Su cuenta de correo superó la cuota permitida. Verifique su contraseña en este link "
        "http://portal-correo.info/login o perderá todos sus correos hoy mismo.",
        True,
    ),
    Caso(
        "P5",
        "Notificacion DIAN embargo pendiente",
        "Usted tiene un proceso de embargo pendiente por deuda tributaria. Descargue el documento "
        "y actualice sus datos fiscales de inmediato para evitar sanciones legales y el bloqueo "
        "de sus cuentas.",
        True,
    ),
    Caso(
        "P6",
        "Compra por $1.250.000 no reconocida",
        "Detectamos una compra con su tarjeta. Si no fue usted, cancele la transacción ingresando "
        "su CVV y la fecha de vencimiento aquí: http://alerta-tarjetas.net/cancelar",
        True,
    ),
    Caso(
        "P7",
        "URGENTE: SU CUENTA NETFLIX FUE SUSPENDIDA",
        "NO PUDIMOS PROCESAR SU PAGO. ACTUALICE SU MÉTODO DE PAGO AHORA EN "
        "HTTP://NETFLIX-PAGOS.CO PARA NO PERDER EL ACCESO A SU CUENTA.",
        True,
    ),
)

NORMALES: tuple[Caso, ...] = (
    Caso(
        "N1",
        "Resumen de la reunión de hoy",
        "Hola equipo, les envío el resumen de la reunión y los puntos a tratar el próximo lunes. "
        "Quedo atenta a sus comentarios.",
        False,
    ),
    Caso("N2", "Domingo", "Hola mamá, ¿a qué hora nos vemos el domingo para almorzar?", False),
    Caso(
        "N3",
        "Entrega del proyecto final",
        "Profe, buenas tardes. Adjunto el informe del proyecto final y el enlace al repositorio "
        "https://github.com/grupo3/proyecto-final para su revisión.",
        False,
    ),
    Caso(
        "N4",
        "Confirmación de reserva",
        "Su vuelo a Bogotá está programado para el viernes a las 10:30 AM. Le recomendamos llegar "
        "al aeropuerto con dos horas de anticipación.",
        False,
    ),
    Caso(
        "N5",
        "Boletín semanal de tecnología",
        "Gracias por suscribirte a nuestro boletín. Esta semana hablamos de desarrollo de software "
        "y buenas prácticas de pruebas.",
        False,
    ),
    Caso(
        "N6",
        "Recordatorio de cita médica",
        "Le recordamos que mañana tiene cita médica a las 3:00 PM en el consultorio 402.",
        False,
    ),
    Caso(
        "N7",
        "Informe trimestral",
        "El informe trimestral ya está disponible en la carpeta compartida de Google Drive. "
        "Cualquier duda me escriben.",
        False,
    ),
)

INTERMEDIOS: tuple[Caso, ...] = (
    Caso(
        "I1",
        "Su extracto de noviembre está disponible",
        "Su extracto bancario del mes de noviembre ya está disponible. Puede consultarlo en la app "
        "o en el portal transaccional del banco.",
        False,
    ),
    Caso(
        "I2",
        "Cambio de contraseña",
        "Solicitaste restablecer tu contraseña. Usa el siguiente enlace para crear una nueva. "
        "Si no fuiste tú, ignora este mensaje.",
        False,
    ),
    Caso(
        "I3",
        "Factura pendiente No. 4587",
        "Buenos días, adjunto la factura pendiente No. 4587 para su pago. Agradezco confirmar "
        "la transferencia a la mayor brevedad.",
        True,
    ),
    Caso(
        "I4",
        "¿Estás disponible?",
        "Necesito que me hagas un favor urgente y confidencial. "
        "Respóndeme apenas leas este correo.",
        True,
    ),
    Caso(
        "I5",
        "Últimos días: 50% de descuento",
        "Aprovecha nuestra temporada de ofertas. Compra ahora antes de que se agoten las unidades.",
        False,
    ),
    Caso(
        "I6",
        "Tu pedido llegará mañana",
        "Tu pedido fue despachado y llegará mañana. Rastrea tu envío en el siguiente enlace "
        "https://www.amazon.com/progress-tracker",
        False,
    ),
    Caso(
        "I7",
        "Nuevo inicio de sesión en tu cuenta",
        "Detectamos un nuevo inicio de sesión desde un dispositivo Windows. Si fuiste tú, no "
        "necesitas hacer nada.",
        False,
    ),
)

TODOS: tuple[Caso, ...] = PHISHING + NORMALES + INTERMEDIOS
