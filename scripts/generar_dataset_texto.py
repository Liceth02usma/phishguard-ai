"""Genera data/evaluacion/correos_texto_es.csv: dataset sintético de correos en español.

Determinista (random.Random(42)). Cada familia tiene varios "núcleos" (frase central);
la columna `plantilla` = familia-núcleo permite separar train/test por plantilla, de modo
que el test tenga redacciones que el modelo no vio.

Los 21 casos de tests/unit/casos_clasificador_es.py NO se generan aquí (lo verifica
test_casos_de_aceptacion_fuera_del_dataset).

Uso:
    python scripts/generar_dataset_texto.py
"""

from __future__ import annotations

import csv
import random
from dataclasses import dataclass
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent
RUTA_CSV = PROYECTO / "data" / "evaluacion" / "correos_texto_es.csv"
SEMILLA = 42

SLOTS: dict[str, list[str]] = {
    "banco": ["Banco de Bogotá", "Davivienda", "BBVA", "Banco Popular", "Nequi", "Daviplata",
              "Scotiabank Colpatria", "Banco de Occidente", "Banco Caja Social"],
    "monto": ["$89.900", "$350.000", "$1.480.000", "$2.150.000", "$45.000", "$720.500",
              "$12.300", "$5.000"],
    "plazo": ["24 horas", "48 horas", "el día de hoy", "las próximas 12 horas", "72 horas"],
    "nombre": ["Andrés", "Camila", "Juan", "Laura", "Felipe", "Valentina", "Diego", "Sofía",
               "Mateo", "Isabela"],
    "envio": ["Servientrega", "Interrapidísimo", "Coordinadora", "4-72", "FedEx", "DHL",
              "Envía"],
    "servicio": ["Spotify", "Disney+", "HBO Max", "Prime Video", "YouTube Premium",
                 "Apple TV", "Crunchyroll"],
    "tienda": ["Falabella", "Éxito", "Mercado Libre", "Alkosto", "Ktronix", "Linio",
               "Homecenter"],
    "entidad": ["la DIAN", "la Fiscalía General", "el SIMIT", "la Registraduría",
                "la Policía Nacional", "la Superintendencia Financiera"],
    "premio": ["un televisor de 65 pulgadas", "una moto 0 km", "un bono de $500.000",
               "un viaje a Cartagena", "un portátil gamer", "una consola de videojuegos"],
    "dia": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado"],
    "hora": ["8:00 AM", "9:30 AM", "11:00 AM", "2:00 PM", "4:30 PM", "6:00 PM"],
    "ciudad": ["Medellín", "Cali", "Cartagena", "Barranquilla", "Pereira", "Manizales",
               "Santa Marta"],
    "mes": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
            "septiembre", "octubre"],
    "n": ["1032", "2219", "3045", "5512", "7781", "9024", "118", "640"],
    "porcentaje": ["30%", "40%", "60%", "70%", "25%"],
    "url_ok": ["https://www.davivienda.com", "https://drive.google.com/drive/folders/abc123",
               "https://github.com/equipo/backend", "https://teams.microsoft.com/l/meetup",
               "https://www.avianca.com/mis-viajes", "https://www.mercadolibre.com.co/compras"],
}
_PREFIJOS = ["seguro", "verificacion", "soporte", "cliente", "acceso", "portal", "alerta"]
_SUFIJOS = ["online", "co", "web", "app", "login", "pagos", "update"]
_TLDS = ["xyz", "top", "info", "click", "online", "site", "live"]


@dataclass(frozen=True)
class Familia:
    nombre: str
    label: int
    cantidad: int
    asuntos: tuple[str, ...]
    aperturas: tuple[str, ...]
    nucleos: tuple[str, ...]
    cierres: tuple[str, ...]


FAMILIAS: tuple[Familia, ...] = (
    # ---------------- Phishing evidente (label 1) ----------------
    Familia(
        "bloqueo_bancario", 1, 26,
        ("Alerta de seguridad {banco}", "Su cuenta {banco} ha sido restringida",
         "Acceso suspendido a su banca virtual", "Bloqueo preventivo de su usuario",
         "Último aviso: cuenta inhabilitada"),
        ("Estimado usuario,", "Apreciado cliente {banco}:", "Señor(a) titular,", "Cliente:"),
        ("hemos restringido el acceso a su banca virtual por actividad inusual. Para "
         "desbloquearla confirme su identidad en {url} antes de {plazo}.",
         "su usuario quedó suspendido por intentos fallidos. Valide sus datos de acceso en "
         "{url} o la cuenta será cerrada.",
         "detectamos movimientos irregulares y su tarjeta débito fue inhabilitada. Ingrese su "
         "usuario y clave en {url} para restablecer el servicio.",
         "por normativa debe actualizar su información o su cuenta será congelada en {plazo}. "
         "Hágalo desde {url}.",
         "su token de seguridad expiró. Sincronícelo ingresando su clave en {url} para evitar "
         "el cierre de la cuenta."),
        ("De no hacerlo perderá el acceso a sus productos.", "Atentamente, Área de Seguridad.",
         "Este proceso es obligatorio.", "No responda a este mensaje."),
    ),
    Familia(
        "premio_sorteo", 1, 24,
        ("Usted fue elegido ganador", "Reclame su premio hoy", "Ganador del sorteo {tienda}",
         "Notificación de premio pendiente", "¡Enhorabuena, resultó favorecido!"),
        ("Felicitaciones,", "Hola {nombre},", "Estimado participante:", "Querido cliente,"),
        ("resultó ganador de {premio} en nuestro sorteo aniversario. Para reclamarlo ingrese "
         "sus datos en {url}.",
         "su correo fue seleccionado para recibir {premio}. Solo debe pagar el envío de "
         "{monto} con su tarjeta en {url}.",
         "ganó {premio}. Confirme su número de cédula y datos bancarios en {url} para hacer "
         "efectivo el premio.",
         "es uno de los 10 favorecidos con {premio}. Complete el formulario en {url} antes de "
         "{plazo} o el premio pasará a otro participante."),
        ("¡No deje pasar esta oportunidad!", "Promoción válida por tiempo limitado.",
         "Equipo de Premios.", "Responda rápido para no perder su premio."),
    ),
    Familia(
        "paquete_retenido", 1, 24,
        ("{envio}: entrega fallida", "Paquete en espera de pago",
         "Su envío no pudo completarse", "Aviso de retención aduanera",
         "Pendiente: confirmar dirección de entrega"),
        ("Hola,", "Estimado cliente {envio}:", "Apreciado destinatario,", "Buenos días,"),
        ("su paquete está retenido en aduana. Cancele el arancel de {monto} en {url} para "
         "liberarlo.",
         "no logramos entregar su pedido porque falta un pago de {monto}. Pague en {url} y "
         "programe una nueva entrega.",
         "su envío será devuelto al remitente si no confirma su dirección y paga {monto} en "
         "{url} antes de {plazo}.",
         "hay un cobro pendiente por manejo de su encomienda. Ingrese los datos de su tarjeta "
         "en {url} para recibirla."),
        ("Gracias por usar nuestros servicios.", "Atentamente, Centro de Distribución.",
         "Pasado el plazo el paquete será destruido.", "No responda este correo."),
    ),
    Familia(
        "credenciales_correo", 1, 24,
        ("Su contraseña vence hoy", "Acción requerida en su cuenta de correo",
         "Mensajes retenidos en su bandeja", "Verificación de cuenta Office",
         "Espacio de almacenamiento agotado"),
        ("Usuario,", "Estimado empleado:", "Hola,", "Atención:"),
        ("su contraseña de correo expira en {plazo}. Conserve la misma clave confirmándola "
         "en {url}.",
         "tiene 7 mensajes retenidos por falta de verificación. Inicie sesión en {url} para "
         "liberarlos.",
         "su cuenta será desactivada por inactividad. Ingrese su usuario y contraseña en {url} "
         "para mantenerla activa.",
         "su almacenamiento está lleno y dejará de recibir correos. Amplíe la cuota gratis "
         "validando su clave en {url}."),
        ("Departamento de TI.", "Soporte técnico.", "Ignorar este aviso causará la "
         "suspensión.", "Mesa de ayuda."),
    ),
    Familia(
        "entidad_gobierno", 1, 24,
        ("Citación oficial de {entidad}", "Proceso de cobro coactivo",
         "Multa pendiente de pago", "Requerimiento urgente", "Orden de comparendo"),
        ("Ciudadano:", "Señor(a) contribuyente,", "Estimado ciudadano,", "Notificación:"),
        ("{entidad} le informa que tiene una sanción pendiente. Descargue el expediente en "
         "{url} y pague para evitar acciones judiciales.",
         "se inició un cobro coactivo en su contra. Consulte el proceso en {url} antes de "
         "{plazo} o se procederá con el embargo de sus bienes.",
         "registra un comparendo sin pagar por {monto}. Pague con descuento en {url} antes de "
         "que se reporte a centrales de riesgo.",
         "debe actualizar su información tributaria de inmediato en {url} para evitar multas "
         "y el congelamiento de sus cuentas."),
        ("Este documento tiene validez legal.", "No ignore esta notificación.",
         "Oficina de Cobranzas.", "Su silencio se tomará como aceptación."),
    ),
    Familia(
        "fraude_tarjeta", 1, 24,
        ("Transacción sospechosa detectada", "¿Reconoce este cargo?",
         "Movimiento inusual en su tarjeta", "Confirme o rechace esta operación",
         "Alerta de consumo internacional"),
        ("Cliente {banco},", "Estimado tarjetahabiente:", "Hola,", "Aviso importante:"),
        ("se registró un consumo de {monto} en una tienda en línea. Si no lo reconoce, "
         "bloquee la operación digitando los datos de su tarjeta en {url}.",
         "se aprobó un retiro de {monto} desde otro país. Para revertirlo confirme el código "
         "de seguridad de su tarjeta en {url}.",
         "detectamos un pago de {monto} no autorizado. Valide su identidad con el número de "
         "tarjeta y la clave en {url} dentro de {plazo}.",
         "su tarjeta fue usada para comprar en el exterior por {monto}. Ingrese los 16 dígitos "
         "y el código de seguridad en {url} para anular la compra."),
        ("Su seguridad es nuestra prioridad.", "Área de Prevención de Fraude.",
         "Si no actúa el cargo quedará en firme.", "Gracias por su atención."),
    ),
    Familia(
        "suscripcion_suspendida", 1, 24,
        ("{servicio}: problema con su pago", "Su membresía fue pausada",
         "No pudimos renovar su plan", "Acción necesaria: datos de facturación",
         "Su suscripción será cancelada"),
        ("Hola,", "Estimado suscriptor:", "Hola {nombre},", "Aviso:"),
        ("no pudimos cobrar su suscripción de {servicio}. Actualice su tarjeta en {url} para "
         "seguir disfrutando del servicio.",
         "su plan quedó pausado por un pago rechazado. Ingrese de nuevo sus datos de pago en "
         "{url} antes de {plazo}.",
         "su membresía será cancelada si no verifica su método de pago en {url}.",
         "detectamos un error en su facturación. Confirme los datos de su tarjeta en {url} "
         "para reactivar su cuenta."),
        ("El equipo de {servicio}.", "Gracias por ser parte de nuestra comunidad.",
         "Evite la interrupción del servicio.", "Este es un mensaje automático."),
    ),
    # ---------------- Phishing sutil (label 1) ----------------
    Familia(
        "bec_favor", 1, 26,
        ("¿Tienes un momento?", "Necesito tu ayuda", "Tarea pendiente", "Urgente y reservado",
         "Favor rápido"),
        ("Hola {nombre},", "{nombre}, buen día.", "Hola,", "Buenas,"),
        ("estoy en una reunión y no puedo atender llamadas. Necesito que compres unas "
         "tarjetas de regalo para un cliente, te explico por aquí.",
         "requiero que gestiones un pago hoy mismo, es confidencial, no lo comentes con nadie "
         "del equipo.",
         "me puedes ayudar con algo urgente? Contéstame por este medio, no estoy disponible "
         "por teléfono.",
         "necesito tu número de celular personal para pedirte una gestión delicada. Escríbeme "
         "en cuanto puedas.",
         "estoy de viaje y necesito que hagas una transferencia a un proveedor nuevo. Te paso "
         "los datos, no comentes nada."),
        ("Gracias.", "Quedo atento.", "Enviado desde mi celular.", "Saludos."),
    ),
    Familia(
        "fraude_factura", 1, 26,
        ("Pago de factura vencida", "Actualización de datos bancarios del proveedor",
         "Soporte de pago requerido", "Cuenta de cobro atrasada",
         "Recordatorio: saldo en mora"),
        ("Buenas tardes,", "Señores contabilidad:", "Estimado cliente,", "Cordial saludo,"),
        ("le informamos que cambiamos nuestra cuenta bancaria. Por favor realice el pago de "
         "la factura vencida por {monto} a la nueva cuenta que adjuntamos.",
         "tenemos una cuenta de cobro atrasada por {monto}. Agradecemos realizar la "
         "transferencia hoy y enviarnos el soporte.",
         "su factura presenta mora. Para evitar recargos transfiera {monto} a la cuenta "
         "indicada y confírmenos el pago de forma inmediata.",
         "adjunto el documento de cobro número {n}. Requerimos que el giro se haga hoy a la "
         "cuenta nueva, la anterior quedó inactiva."),
        ("Quedamos atentos a la confirmación.", "Departamento de Cartera.",
         "Gracias por su pronta gestión.", "Saludos cordiales."),
    ),
    # ---------------- Legítimo evidente (label 0) ----------------
    Familia(
        "trabajo", 0, 18,
        ("Agenda del comité", "Ajustes al cronograma", "Notas de la sesión del {dia}",
         "Propuesta para el cliente", "Seguimiento de tareas"),
        ("Hola a todos,", "Buen día equipo,", "Hola {nombre},", "Compañeros,"),
        ("comparto la agenda del comité del {dia} a las {hora}. Revisen los temas y "
         "agreguen lo que haga falta.",
         "actualicé el cronograma del proyecto con las fechas que acordamos. Me avisan si ven "
         "algún inconveniente.",
         "les dejo las notas de la sesión de ayer y los responsables de cada tarea.",
         "adjunto el borrador de la propuesta para el cliente. Lo revisamos juntos el {dia}."),
        ("Gracias.", "Un saludo.", "Quedo pendiente.", "Feliz día."),
    ),
    Familia(
        "familia_amigos", 0, 18,
        ("Plan del fin de semana", "Fotos del paseo", "Cumpleaños de la abuela",
         "¿Vamos a cine?", "Viaje a {ciudad}"),
        ("Hola {nombre},", "Hola!", "Hey,", "Querida familia,"),
        ("¿qué tal si hacemos un asado el {dia} en la casa? Yo llevo la carne.",
         "te mando las fotos del paseo, quedaron muy lindas.",
         "recuerden que el cumpleaños de la abuela es el {dia}, cada uno lleva algo de comer.",
         "¿vamos a cine el {dia} en la noche? Hay una película nueva que quiero ver."),
        ("Besos.", "Un abrazo.", "Nos vemos.", "Me cuentas."),
    ),
    Familia(
        "academico", 0, 18,
        ("Duda sobre el taller", "Notas del parcial", "Grupo para el laboratorio",
         "Material de la clase del {dia}", "Asesoría de tesis"),
        ("Profesor,", "Buenas tardes profe,", "Hola compañeros,", "Estimada docente:"),
        ("tengo una duda con el punto tres del taller, ¿podría explicarlo en la próxima "
         "clase?",
         "ya están publicadas las notas del parcial en la plataforma del curso.",
         "armemos el grupo para el laboratorio, yo me encargo de la introducción del informe.",
         "subí las diapositivas de la clase y el código de ejemplo a {url_ok}."),
        ("Muchas gracias.", "Saludos.", "Quedo atento.", "Feliz tarde."),
    ),
    Familia(
        "viajes", 0, 18,
        ("Itinerario de su viaje", "Check-in disponible", "Su reserva de hotel",
         "Cambio de puerta de embarque", "Detalles de su alquiler de carro"),
        ("Hola {nombre},", "Estimado pasajero:", "Gracias por elegirnos.", "Buen día,"),
        ("su itinerario a {ciudad} del {dia} a las {hora} está confirmado. Puede ver los "
         "detalles en {url_ok}.",
         "ya puede hacer check-in para su vuelo a {ciudad}. Lleve su documento de identidad.",
         "su reserva en el hotel de {ciudad} está confirmada para dos noches con desayuno.",
         "su carro de alquiler estará listo en el aeropuerto de {ciudad} el {dia}."),
        ("Buen viaje.", "Atentamente, servicio al cliente.", "Gracias por viajar con "
         "nosotros.", "Lo esperamos."),
    ),
    Familia(
        "boletines", 0, 18,
        ("Novedades de {mes}", "Lo más leído de la semana", "Nuevo episodio del podcast",
         "Agenda cultural de {ciudad}", "Resumen mensual del blog"),
        ("Hola,", "Hola {nombre},", "Querido lector:", "Bienvenido,"),
        ("en esta edición hablamos de inteligencia artificial y del futuro del trabajo.",
         "te compartimos los artículos más leídos de la semana sobre ciencia y cultura.",
         "ya está disponible el nuevo episodio de nuestro podcast sobre emprendimiento.",
         "esta es la agenda de conciertos y exposiciones de {ciudad} para este mes."),
        ("Puedes darte de baja cuando quieras.", "Gracias por leernos.", "Hasta la próxima.",
         "Equipo editorial."),
    ),
    Familia(
        "salud_citas", 0, 18,
        ("Confirmación de su cita odontológica", "Resultados de laboratorio",
         "Su cita con medicina general", "Recordatorio de vacunación",
         "Programación de terapia"),
        ("Señor(a) {nombre},", "Estimado paciente:", "Hola,", "Buenos días,"),
        ("su cita odontológica quedó programada para el {dia} a las {hora}.",
         "sus resultados de laboratorio ya están disponibles; su médico los revisará en la "
         "próxima consulta.",
         "le recordamos asistir a su cita de medicina general el {dia} con quince minutos de "
         "anticipación.",
         "la jornada de vacunación será el {dia} en la sede principal de {ciudad}."),
        ("Cordialmente, IPS.", "Si no puede asistir, por favor cancele con tiempo.",
         "Gracias.", "Cuide su salud."),
    ),
    Familia(
        "documentos_compartidos", 0, 18,
        ("Te compartieron un archivo", "Presentación final", "Acta de la reunión",
         "Hoja de cálculo del presupuesto", "Carpeta del proyecto"),
        ("Hola {nombre},", "Hola,", "Equipo,", "Buen día,"),
        ("te compartí la presentación final para que la revises antes del {dia}.",
         "el acta de la reunión quedó en la carpeta del proyecto en {url_ok}.",
         "actualicé la hoja de cálculo del presupuesto con los valores de {mes}.",
         "subí los archivos del proyecto a OneDrive, tienes permisos de edición."),
        ("Saludos.", "Gracias.", "Cualquier cosa me dices.", "Quedo atenta."),
    ),
    # ---------------- Legítimo que parece sospechoso (label 0) ----------------
    Familia(
        "notificacion_bancaria", 0, 18,
        ("Su estado de cuenta de {mes}", "Comprobante de transferencia",
         "Pago recibido", "Información sobre su crédito", "Resumen de movimientos"),
        ("Cliente {banco},", "Estimado cliente:", "Hola {nombre},", "Apreciado usuario,"),
        ("su estado de cuenta de {mes} ya se puede ver en la aplicación móvil.",
         "le confirmamos la transferencia por {monto} realizada desde su cuenta de ahorros.",
         "recibimos el pago de su tarjeta de crédito por {monto}. Gracias por estar al día.",
         "su crédito de vivienda tiene un saldo actualizado que puede revisar en la sucursal "
         "virtual. Nunca le pediremos claves por correo."),
        ("{banco} nunca solicita datos por correo.", "Gracias por su confianza.",
         "Este mensaje es informativo.", "Atentamente, {banco}."),
    ),
    Familia(
        "restablecimiento", 0, 16,
        ("Código de verificación", "Restablecer contraseña",
         "Confirma tu correo electrónico", "Tu contraseña fue actualizada",
         "Verificación en dos pasos activada"),
        ("Hola {nombre},", "Hola,", "Bienvenido,", "Hola de nuevo,"),
        ("pediste un enlace para restablecer tu contraseña. Si no hiciste esta solicitud, "
         "puedes ignorar este correo.",
         "tu código de verificación es {n}. No lo compartas con nadie.",
         "gracias por registrarte. Confirma tu dirección de correo para terminar de crear tu "
         "cuenta.",
         "tu contraseña se actualizó correctamente. Si no realizaste este cambio, contacta a "
         "soporte desde la aplicación."),
        ("El equipo de soporte.", "Gracias.", "Mensaje automático.", "Saludos."),
    ),
    Familia(
        "promociones", 0, 16,
        ("{porcentaje} de descuento este fin de semana", "Ofertas exclusivas para ti",
         "Black Days en {tienda}", "Envío gratis por tiempo limitado",
         "Nueva colección disponible"),
        ("Hola {nombre},", "¡Hola!", "Cliente {tienda}:", "Hola,"),
        ("en {tienda} tenemos hasta {porcentaje} de descuento en tecnología. Aprovecha "
         "mientras haya existencias.",
         "llegó la nueva colección de temporada con envío gratis en compras superiores a "
         "{monto}.",
         "solo por este fin de semana, {porcentaje} de descuento en electrodomésticos.",
         "acumula puntos con cada compra y redímelos en {tienda}."),
        ("Aplican términos y condiciones.", "Si no deseas recibir más correos, darte de baja.",
         "Equipo {tienda}.", "¡Te esperamos!"),
    ),
    Familia(
        "pedidos_envios", 0, 16,
        ("Tu compra fue confirmada", "Tu paquete va en camino", "Pedido entregado",
         "Factura de tu compra en {tienda}", "Actualización de tu envío"),
        ("Hola {nombre},", "Hola,", "Gracias por tu compra.", "Cliente:"),
        ("confirmamos tu compra en {tienda}. Te avisaremos cuando salga de bodega.",
         "tu paquete va en camino con {envio} y llegará el {dia}. Puedes seguirlo en "
         "{url_ok}.",
         "tu pedido fue entregado. Cuéntanos cómo te fue con tu compra.",
         "adjuntamos la factura electrónica de tu compra en {tienda} por {monto}."),
        ("Gracias por comprar con nosotros.", "Equipo {tienda}.", "Saludos.",
         "Mensaje automático, no responder."),
    ),
    Familia(
        "alerta_sesion", 0, 16,
        ("Alerta de seguridad de tu cuenta", "Acceso desde un nuevo dispositivo",
         "Se agregó un método de recuperación", "Actividad reciente en tu cuenta",
         "Inicio de sesión desde {ciudad}"),
        ("Hola {nombre},", "Hola,", "Aviso:", "Hola de nuevo,"),
        ("alguien accedió a tu cuenta desde un teléfono Android en {ciudad}. Si eras tú, "
         "puedes ignorar este aviso.",
         "se agregó un número de recuperación a tu cuenta. Si fuiste tú, no hace falta hacer "
         "nada más.",
         "revisa la actividad reciente de tu cuenta desde la configuración de seguridad de la "
         "aplicación.",
         "se inició sesión en un navegador nuevo. Si reconoces esta actividad, todo está "
         "bien."),
        ("El equipo de seguridad.", "Gracias.", "Mensaje automático.", "Saludos."),
    ),
    Familia(
        "factura_servicio", 0, 16,
        ("Factura electrónica de {mes}", "Su factura de energía", "Documento soporte de pago",
         "Factura de internet y telefonía", "Cuenta de cobro de {mes}"),
        ("Cliente,", "Estimado usuario:", "Hola {nombre},", "Señores:"),
        ("adjuntamos la factura electrónica del mes de {mes}. Puede pagarla en los canales "
         "habituales.",
         "su factura de energía por {monto} vence el {dia}. Puede pagar en bancos o en "
         "la aplicación.",
         "le enviamos la factura de internet y telefonía. El pago automático se debitará en "
         "la fecha de siempre.",
         "adjunto la cuenta de cobro de honorarios de {mes}, tal como quedó en el contrato."),
        ("Gracias por su pago oportuno.", "Atentamente, servicio al cliente.", "Saludos.",
         "Este mensaje es informativo."),
    ),
)


def _url_mala(rng: random.Random) -> str:
    return (f"http://{rng.choice(_PREFIJOS)}-{rng.choice(_SUFIJOS)}.{rng.choice(_TLDS)}"
            f"/{rng.choice(['login', 'verificar', 'pago', 'acceso', 'cuenta'])}")


def generar_filas(semilla: int = SEMILLA) -> list[dict[str, str]]:
    """Filas únicas (asunto, cuerpo, label, plantilla), en orden determinista."""
    rng = random.Random(semilla)
    filas: list[dict[str, str]] = []
    vistos: set[tuple[str, str]] = set()
    for fam in FAMILIAS:
        intentos = 0
        generadas = 0
        while generadas < fam.cantidad and intentos < fam.cantidad * 20:
            intentos += 1
            i = generadas % len(fam.nucleos)
            valores = {k: rng.choice(v) for k, v in SLOTS.items()}
            valores["url"] = _url_mala(rng)
            asunto = rng.choice(fam.asuntos).format(**valores)
            cuerpo = " ".join((
                rng.choice(fam.aperturas), fam.nucleos[i], rng.choice(fam.cierres),
            )).format(**valores)
            if (asunto, cuerpo) in vistos:
                continue
            vistos.add((asunto, cuerpo))
            filas.append({"asunto": asunto, "cuerpo": cuerpo, "label": str(fam.label),
                          "plantilla": f"{fam.nombre}-{i}"})
            generadas += 1
    return filas


def main() -> None:
    filas = generar_filas()
    RUTA_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RUTA_CSV.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=["asunto", "cuerpo", "label", "plantilla"])
        escritor.writeheader()
        escritor.writerows(filas)
    unos = sum(f["label"] == "1" for f in filas)
    print(f"{len(filas)} correos ({unos} phishing, {len(filas) - unos} legítimos) en {RUTA_CSV}")


if __name__ == "__main__":
    main()
