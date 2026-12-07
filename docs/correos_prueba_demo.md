# Correos de prueba — PhishGuard-AI

Generado desde `data/evaluacion/correos_validacion_rutas.json` (45 correos: 15 phishing, 15 legítimos ambiguos, 15 legítimos claros).
Score y ruta calculados con el motor actual (clasificador + banderas, sin red). **Veredicto observado** = resultado con el LLM real el 2026-12-06.

## Cómo usarlos

- **Recomendado para la demo: pegarlos en la API/frontend** (`POST /api/analyses`, modo pegar: asunto, remitente, cuerpo). Así el remitente falso cuenta y el resultado coincide con esta tabla.
- **Enviándolos por Gmail**: el remitente real será tu cuenta (SPF/DKIM pasan), así que se pierden las banderas de remitente (`DOMINIO_PARECIDO`, `NOMBRE_SUPLANTA`…). Los que dependen de una URL con IP siguen funcionando; el resto puede bajar de ruta.
- Rutas: 🟢 <30 benigna · 🟡 30–75 agente IA · 🔴 >75 maliciosa (solo con una bandera de severidad alta).
- Nunca entrenar el modelo con estos correos (AC-CLF-07).

## Set corto sugerido para la demo

| # | Caso | Asunto | Ruta | Veredicto esperado |
|---|---|---|---|---|
| MAL-01 | Phishing con evidencia técnica | URGENTE: Expiración de contraseña de Office 365 en 2 horas | 🔴 Maliciosa (>75) (100) | malicioso |
| MAL-03 | Phishing con evidencia técnica | Paquete retenido en aduana - Pago de arancel pendiente (Guía #992831) | 🔴 Maliciosa (>75) (100) | malicioso |
| MAL-02 | Phishing solo por texto (lo confirma el agente) | Notificación de Embargo Preventivo - Resolución 49201 | 🟡 Zona gris → agente (75) | malicioso |
| MAL-04 | Phishing solo por texto (lo confirma el agente) | Transferencia confidencial urgente - Adquisición en curso | 🟡 Zona gris → agente (75) | malicioso |
| SEG-01 | Legítimo claro | Minuta de reunión de seguimiento - Proyecto Atlas | 🟢 Benigna (<30) (25) | sin_indicadores |
| SEG-02 | Legítimo claro | Recordatorio: Horario laboral viernes previo a festivo | 🟢 Benigna (<30) (14) | sin_indicadores |

Para mostrar la zona gris con un legítimo que el agente deja pasar, usa un correo real de tu bandeja (p. ej. un recordatorio de ATENEA): con el arreglo de ayer sale `sin_indicadores`.

## Phishing (15)

### MAL-01 — URGENTE: Expiración de contraseña de Office 365 en 2 horas

- **Remitente:** `soporte-it@micros0ft-security-update.com`
- **Destinatario:** `empleado@empresa.com`
- **Técnica:** Typosquatting + IP directa en enlace de credenciales
- **Score:** 100 (clasificador 100 + banderas 25) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: URGENTE: Expiración de contraseña de Office 365 en 2 horas

Estimado usuario, su credencial corporativa caduca hoy. Para evitar la suspensión de su buzón, valide su sesión inmediatamente en el portal seguro: http://198.51.100.42/owa/auth/login.aspx?id=884920
```

### MAL-02 — Notificación de Embargo Preventivo - Resolución 49201

- **Remitente:** `facturacion@dian-gov-co-tramites.xyz`
- **Destinatario:** `contabilidad@empresa.com`
- **Técnica:** Suplantación gubernamental + TLD de alto riesgo (.xyz) + descarga de archivo comprimido
- **Score:** 75 (clasificador 93 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Notificación de Embargo Preventivo - Resolución 49201

Se ha emitido una orden de retención sobre sus cuentas bancarias por inconsistencias fiscales. Descargue el expediente adjunto en formato ejecutables comprimido para presentar descargos: https://dian-gov-co-tramites.xyz/descargas/Resolucion_49201.zip
```

### MAL-03 — Paquete retenido en aduana - Pago de arancel pendiente (Guía #992831)

- **Remitente:** `envios@dhl-express-tracking-alert.top`
- **Destinatario:** `recepcion@empresa.com`
- **Técnica:** Puerto no estándar (8080) + IP literal + suplantación logística
- **Score:** 100 (clasificador 100 + banderas 30) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO, URL_PUERTO_NO_ESTANDAR
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: Paquete retenido en aduana - Pago de arancel pendiente (Guía #992831)

Su envío corporativo requiere un pago de $4.50 USD por liberación aduanera. Complete el formulario con tarjeta corporativa aquí: http://203.0.113.88:8080/pay/dhl-customs
```

### MAL-04 — Transferencia confidencial urgente - Adquisición en curso

- **Remitente:** `ceo.office@empresa-corp-exec.net`
- **Destinatario:** `tesoreria@empresa.com`
- **Técnica:** BEC (Business Email Compromise) + acortador de URL ofuscado
- **Score:** 75 (clasificador 100 + banderas 15) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_ACORTADA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Transferencia confidencial urgente - Adquisición en curso

Estoy en reunión con auditores y no puedo atender llamadas. Necesito que proceses una transferencia SPEI/SWIFT hoy mismo a este proveedor. Revisa las instrucciones cifradas en: https://bit.ly/3xFakeMalwareLink99
```

### MAL-05 — Bloqueo preventivo de Token Empresarial

- **Remitente:** `alertas@bancolombia-seguridad-empresas.info`
- **Destinatario:** `finanzas@empresa.com`
- **Técnica:** Phishing bancario corporativo + dominio lookalike
- **Score:** 75 (clasificador 99 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Bloqueo preventivo de Token Empresarial

Detectamos un acceso desde una IP no reconocida (185.220.101.4). Si no fue usted, sincronice su token físico ingresando a: https://bancolombia-seguridad-empresas.info/sucursalvirtual/empresas/
```

### MAL-06 — Documento listo para firma: Contrato_Confidencialidad_2026.pdf.iso

- **Remitente:** `docusign-system@docs-share-cloud.ru`
- **Destinatario:** `legal@empresa.com`
- **Técnica:** Doble extensión (.pdf.iso) + parámetro Base64 sospechoso
- **Score:** 100 (clasificador 98 + banderas 33) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO, URL_PARAMETROS_SENSIBLES
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: Documento listo para firma: Contrato_Confidencialidad_2026.pdf.iso

El departamento jurídico ha compartido un acuerdo para su rúbrica digital. Acceda al visor de documentos: http://192.0.2.155/viewer/doc.php?token=aHR0cDovL21hbHdhcmU=
```

### MAL-07 — Documento escaneado desde HP-LaserJet-04 (IMG_20261206.html)

- **Remitente:** `scanner@empresa.com`
- **Destinatario:** `gerencia@empresa.com`
- **Técnica:** Spoofing interno de impresora + HTML smuggling / phishing
- **Score:** 100 (clasificador 88 + banderas 25) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: Documento escaneado desde HP-LaserJet-04 (IMG_20261206.html)

Adjunto encontrará el escaneo solicitado en formato web interactivo. Para visualizarlo inicie sesión con su cuenta de red en: http://198.51.100.201/scandoc/index.html
```

### MAL-08 — Actualización de tabla salarial y bono navideño

- **Remitente:** `nomina@rrhh-beneficios-2026.tk`
- **Destinatario:** `empleados@empresa.com`
- **Técnica:** TLD gratuito abusado (.tk) + archivo XLSM malicioso
- **Score:** 75 (clasificador 74 + banderas 10) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_TLD_RIESGO
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Actualización de tabla salarial y bono navideño

Consulte el nuevo tabulador salarial aplicable a partir de este mes descargando la hoja de cálculo con macros habilitadas: https://rrhh-beneficios-2026.tk/files/Tabulador_2026.xlsm
```

### MAL-09 — AWS Account Suspended: Overdue Balance $1,420.50

- **Remitente:** `admin@aws-billing-console-alert.com`
- **Destinatario:** `devops@empresa.com`
- **Técnica:** Robo de credenciales cloud + IP directa
- **Score:** 100 (clasificador 100 + banderas 25) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: AWS Account Suspended: Overdue Balance $1,420.50

Su instancia EC2 en us-east-1 será terminada en 4 horas por fallo en el método de pago. Actualice su IAM y facturación en: http://203.0.113.19/aws-signin/console
```

### MAL-10 — Nuevo mensaje de voz recibido (Duración: 00:48s)

- **Remitente:** `voicemail@cisco-unity-msg.xyz`
- **Destinatario:** `ventas@empresa.com`
- **Técnica:** Señuelo de buzón de voz + payload VBS
- **Score:** 75 (clasificador 96 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Nuevo mensaje de voz recibido (Duración: 00:48s)

Tiene una grabación pendiente del número +57 601 555 0199. Escuche el audio en nuestro reproductor web: https://cisco-unity-msg.xyz/play.php?file=msg_991.vbs
```

### MAL-11 — Actualización crítica del cliente Zoom requerida para unirse a la sala

- **Remitente:** `zoom-meetings@us02web-zoom-update.com`
- **Destinatario:** `equipo@empresa.com`
- **Técnica:** Distribución directa de ejecutable (.exe) vía IP
- **Score:** 100 (clasificador 80 + banderas 25) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: Actualización crítica del cliente Zoom requerida para unirse a la sala

Su versión de Zoom es incompatible con el cifrado de la reunión de directorio. Instale el parche oficial aquí: http://192.0.2.88/ZoomInstaller_Patch.exe
```

### MAL-12 — Multa por extemporaneidad en renovación de Registro Mercantil

- **Remitente:** `notificaciones@camara-comercio-renovacion.site`
- **Destinatario:** `administracion@empresa.com`
- **Técnica:** Ejecutable disfrazado (.scr) + dominio fraudulento
- **Score:** 75 (clasificador 93 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Multa por extemporaneidad en renovación de Registro Mercantil

Evite sanciones legales descargando el recibo de pago oficial y el certificado digital en el siguiente enlace seguro: https://camara-comercio-renovacion.site/certificado.scr
```

### MAL-13 — Alerta de inicio de sesión desde dispositivo desconocido (Linux x86_64)

- **Remitente:** `security@google-workspace-verify.org`
- **Destinatario:** `it@empresa.com`
- **Técnica:** Phishing de administrador + IP literal
- **Score:** 100 (clasificador 98 + banderas 25) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: Alerta de inicio de sesión desde dispositivo desconocido (Linux x86_64)

Alguien intentó acceder a su cuenta de administrador desde Moscú, Rusia. Revoque el acceso de inmediato: http://198.51.100.77/accounts/ServiceLogin?continue=workspace
```

### MAL-14 — Orden de Compra #PO-7748291 rechazada - Acción requerida

- **Remitente:** `facturas@sap-ariba-network-portal.com`
- **Destinatario:** `compras@empresa.com`
- **Técnica:** Open redirect encadenado hacia IP maliciosa
- **Score:** 75 (clasificador 100 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Orden de Compra #PO-7748291 rechazada - Acción requerida

El proveedor ha modificado los datos bancarios de la orden #PO-7748291. Apruebe los cambios en Ariba Network: https://sap-ariba-network-portal.com/Supplier/Auth?redirect=http://203.0.113.250
```

### MAL-15 — Agencia Creativa te envió archivos (Artes_Campaña_Q4.zip)

- **Remitente:** `noreply@wetransfer-files-download.click`
- **Destinatario:** `marketing@empresa.com`
- **Técnica:** TLD .click + descarga de script malicioso (.js)
- **Score:** 75 (clasificador 100 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Agencia Creativa te envió archivos (Artes_Campaña_Q4.zip)

Los archivos estarán disponibles por 24 horas. Haga clic para descargar el paquete completo: https://wetransfer-files-download.click/dl/98234712/payload.js
```

## Legítimos ambiguos (parecen phishing) (15)

### GRIS-01 — URGENTE: Tu opinión sobre el servicio ejecutivo es vital hoy

- **Remitente:** `encuestas@medallia-cliente-satisfaccion.com`
- **Destinatario:** `gerente@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 100 + banderas 13) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_PARAMETROS_SENSIBLES
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: URGENTE: Tu opinión sobre el servicio ejecutivo es vital hoy

Hola, como cliente corporativo te pedimos completar esta encuesta de 2 minutos sobre tu última atención bancaria. Haz clic aquí antes de que expire el enlace: https://survey.medallia.com/empresa-feedback?token=99281
```

### GRIS-02 — Restablecimiento de contraseña solicitado para su cuenta en Portal de Proveedores

- **Remitente:** `no-reply@sendgrid-mail-router.net`
- **Destinatario:** `usuario@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 89 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Restablecimiento de contraseña solicitado para su cuenta en Portal de Proveedores

Recibimos una solicitud para cambiar su clave de acceso. Si usted no realizó esta acción, haga clic aquí para cancelar y asegurar su cuenta inmediatamente: https://url7821.proveedor-erp.com/ls/click?upn=u001.xyz123
```

### GRIS-03 — Fwd: Factura pendiente de pago + cambio de cuenta bancaria

- **Remitente:** `carlos.mendoza@consultora-externa.co`
- **Destinatario:** `finanzas@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 88 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Fwd: Factura pendiente de pago + cambio de cuenta bancaria

Hola equipo, reenvío la factura de este mes. Por favor tener en cuenta que cambiamos de banco este trimestre, adjunto el certificado bancario nuevo en el enlace de Drive: https://drive.google.com/file/d/1A2B3C4D5E/view
```

### GRIS-04 — Acción Requerida: Bono de desempeño 2026 disponible para reclamar

- **Remitente:** `alertas-seguridad@knowbe4-training.com`
- **Destinatario:** `analista@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 100 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Acción Requerida: Bono de desempeño 2026 disponible para reclamar

Felicitaciones, has sido seleccionado para un incentivo especial. Ingresa tus credenciales corporativas en el portal de beneficios para validar tu identidad: https://login.empresa-beneficios-internos.com/auth
```

### GRIS-05 — Tu prueba gratuita expira en 24 horas - Actualiza tu tarjeta ahora

- **Remitente:** `soporte@herramienta-saas-nueva.io`
- **Destinatario:** `ventas@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 100 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Tu prueba gratuita expira en 24 horas - Actualiza tu tarjeta ahora

Evita la pérdida de tus datos y contactos comerciales. Ingresa tu método de pago corporativo hoy mismo en: https://app.herramienta-saas-nueva.io/billing/upgrade?utm_source=email
```

### GRIS-06 — Juan Pérez te envió un documento para revisar y firmar

- **Remitente:** `notificaciones@docusign.net`
- **Destinatario:** `director@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 84 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** malicioso

```text
Asunto: Juan Pérez te envió un documento para revisar y firmar

Juan Pérez (juan.perez@gmail.com) te ha enviado 'Acuerdo_Comercial_Final.pdf'. Haz clic en el botón para revisar el documento: https://na4.docusign.net/Member/EmailStart.aspx?a=12345
```

### GRIS-07 — Mantenimiento de VPN: Descargue e instale el nuevo certificado raíz

- **Remitente:** `it-helpdesk@empresa.com`
- **Destinatario:** `todos@empresa.com`
- **Técnica:** legítimo
- **Score:** 100 (clasificador 97 + banderas 25) → 🔴 Maliciosa (>75)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HOST_IP, URL_HTTP_SIN_CIFRADO
- **Veredicto esperado:** malicioso · **observado con LLM:** malicioso

```text
Asunto: Mantenimiento de VPN: Descargue e instale el nuevo certificado raíz

Estimados, hoy a las 18:00 migraremos el servidor VPN. Descarguen el instalador desde nuestro servidor interno http://10.24.12.5/vpn/cert_installer.exe y ejecútenlo como administrador.
```

### GRIS-08 — Segundo aviso prejurídico - Mora en obligación comercial #8821

- **Remitente:** `cobranzas@bufete-abogados-asociados.com`
- **Destinatario:** `legal@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 96 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Segundo aviso prejurídico - Mora en obligación comercial #8821

De no recibir soporte de pago en las próximas 48 horas procederemos con el reporte en centrales de riesgo. Descargue el estado de cuenta detallado aquí: https://portal.bufete-abogados-asociados.com/estado/8821
```

### GRIS-09 — Cómo los atacantes bypassan MFA usando proxies inversos (Evilginx)

- **Remitente:** `newsletter@tech-trends-digest.substack.com`
- **Destinatario:** `ingeniero@empresa.com`
- **Técnica:** legítimo
- **Score:** 53 (clasificador 43 + banderas 10) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_HTTP_SIN_CIFRADO
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Cómo los atacantes bypassan MFA usando proxies inversos (Evilginx)

En esta edición analizamos payloads como http://evil-login-example.com/auth y técnicas de robo de cookies de sesión en entornos Microsoft 365. Lee el artículo completo en Substack.
```

### GRIS-10 — Invitación a licitación privada - Valide su cuenta antes del cierre

- **Remitente:** `acceso@portal-proveedores-cliente.com`
- **Destinatario:** `licitaciones@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 95 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Invitación a licitación privada - Valide su cuenta antes del cierre

Su empresa ha sido invitada a cotizar. Para descargar los pliegos técnicos debe activar su usuario temporal ingresando su correo y contraseña en: https://sso.portal-proveedores-cliente.com/login
```

### GRIS-11 — Beneficio exclusivo empleados: 50% OFF en vuelos solo por hoy

- **Remitente:** `descuentos@alianzas-corporativas-vip.com`
- **Destinatario:** `empleado@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 99 + banderas 15) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA, URL_ACORTADA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Beneficio exclusivo empleados: 50% OFF en vuelos solo por hoy

Por convenio con tu empresa, accede a tarifas preferenciales ingresando tu código de empleado y correo corporativo en este enlace promocional: https://bit.ly/alianza-vuelos-2026
```

### GRIS-12 — Solicitud urgente de balances y declaración de renta (Cierre fiscal)

- **Remitente:** `auditoria-externa@firma-contable-partner.com`
- **Destinatario:** `contador@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 91 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Solicitud urgente de balances y declaración de renta (Cierre fiscal)

Hola, necesitamos que subas hoy los auxiliares contables y extractos bancarios a nuestra carpeta segura antes de las 5 PM: https://firma-contable-partner.sharefile.com/r-99283741
```

### GRIS-13 — [GitHub] A third-party OAuth application has been added to your account

- **Remitente:** `security-noreply@github.com`
- **Destinatario:** `desarrollador@empresa.com`
- **Técnica:** legítimo
- **Score:** 65 (clasificador 60 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: [GitHub] A third-party OAuth application has been added to your account

Hey dev-user, a new OAuth app (CI-Deploy-Bot) was authorized with repo scope. If this was unexpected, revoke access immediately at https://github.com/settings/connections/applications/88291
```

### GRIS-14 — Tiene 1 aprobación pendiente de reembolso de gastos

- **Remitente:** `noreply@workday-hr-notifications.com`
- **Destinatario:** `jefe@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 100 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Tiene 1 aprobación pendiente de reembolso de gastos

Un miembro de su equipo ha cargado un recibo por $1,850.00 USD. Inicie sesión en el módulo financiero para aprobar o rechazar: https://wd5.myworkday.com/empresa/d/home.htmld
```

### GRIS-15 — Acuse de recibo documento electrónico FE-99281 (XML + PDF)

- **Remitente:** `soporte@facturacion-electronica-dian-operador.com`
- **Destinatario:** `recepcion-facturas@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 97 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Acuse de recibo documento electrónico FE-99281 (XML + PDF)

Se ha generado un documento electrónico a su nombre. Puede validar la representación gráfica y descargar el contenedor ZIP en el portal del operador tecnológico: https://catalogo-vpfe.operador-autorizado.co/doc/99281
```

## Legítimos claros (15)

### SEG-01 — Minuta de reunión de seguimiento - Proyecto Atlas

- **Remitente:** `laura.gomez@empresa.com`
- **Destinatario:** `pedro.martinez@empresa.com`
- **Técnica:** legítimo
- **Score:** 25 (clasificador 20 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Minuta de reunión de seguimiento - Proyecto Atlas

Hola Pedro, te comparto los acuerdos de la sesión de hoy: 1. Revisar el cronograma de entregas con logística. 2. Confirmar asistencia al comité del jueves a las 10:00 AM. Quedo atenta a tus comentarios.
```

### SEG-02 — Recordatorio: Horario laboral viernes previo a festivo

- **Remitente:** `recursos.humanos@empresa.com`
- **Destinatario:** `todos@empresa.com`
- **Técnica:** legítimo
- **Score:** 14 (clasificador 9 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Recordatorio: Horario laboral viernes previo a festivo

Estimado equipo, les recordamos que este viernes la jornada laboral finalizará a las 3:00 PM. Les deseamos un excelente descanso en familia. Cordialmente, Gestión Humana.
```

### SEG-03 — Re: Propuesta comercial cliente Grupo Norte

- **Remitente:** `andres.silva@empresa.com`
- **Destinatario:** `mariana.ruiz@empresa.com`
- **Técnica:** legítimo
- **Score:** 7 (clasificador 2 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Re: Propuesta comercial cliente Grupo Norte

Hola Mariana, ya ajusté los márgenes en la pestaña de costos según lo que hablamos ayer. Revisemos la presentación mañana antes de enviársela al cliente. Saludos.
```

### SEG-04 — Confirmación de reserva #44910 - Sr. Ricardo Castro

- **Remitente:** `reservas@hotel-ejecutivo-bogota.com`
- **Destinatario:** `viajes@empresa.com`
- **Técnica:** legítimo
- **Score:** 24 (clasificador 19 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Confirmación de reserva #44910 - Sr. Ricardo Castro

Agradecemos su preferencia. Confirmamos la habitación estándar para el check-in el 14 de diciembre y check-out el 16 de diciembre. El pago ya fue procesado mediante convenio corporativo.
```

### SEG-05 — Reporte semanal de disponibilidad de servidores (99.98%)

- **Remitente:** `sistemas@empresa.com`
- **Destinatario:** `soporte-nivel2@empresa.com`
- **Técnica:** legítimo
- **Score:** 39 (clasificador 34 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Reporte semanal de disponibilidad de servidores (99.98%)

Buenos días, durante la última semana los servicios core operaron sin incidentes críticos. El respaldo nocturno se completó dentro de la ventana programada.
```

### SEG-06 — Solicitud de papelería y suministros para piso 4

- **Remitente:** `camila.ortiz@empresa.com`
- **Destinatario:** `compras@empresa.com`
- **Técnica:** legítimo
- **Score:** 6 (clasificador 1 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Solicitud de papelería y suministros para piso 4

Hola equipo, por favor nos ayudan con el pedido mensual de resmas de papel carta, marcadores borrables y café para la sala de juntas del cuarto piso. Muchas gracias.
```

### SEG-07 — Invitación: Revisión de KPIs Q4 @ Lun 14 Dic 2026 9:00am - 10:00am

- **Remitente:** `calendar-notification@google.com`
- **Destinatario:** `analista@empresa.com`
- **Técnica:** legítimo
- **Score:** 75 (clasificador 91 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Invitación: Revisión de KPIs Q4 @ Lun 14 Dic 2026 9:00am - 10:00am

Has sido invitado al siguiente evento: Revisión de KPIs Q4. Organizador: dario.lopez@empresa.com. Sala de conferencias B.
```

### SEG-08 — Programación de entrega mercancía - Orden 1120

- **Remitente:** `jorge.navarro@proveedor-logistico.com`
- **Destinatario:** `bodega@empresa.com`
- **Técnica:** legítimo
- **Score:** 12 (clasificador 7 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Programación de entrega mercancía - Orden 1120

Buen día, confirmamos que nuestro vehículo con placas WXY-123 estará arribando a su muelle de carga mañana martes entre las 8:00 AM y las 10:00 AM.
```

### SEG-09 — Borrador de comunicado de prensa lanzamiento enero

- **Remitente:** `diana.castillo@empresa.com`
- **Destinatario:** `marketing@empresa.com`
- **Técnica:** legítimo
- **Score:** 22 (clasificador 17 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Borrador de comunicado de prensa lanzamiento enero

Equipo, les dejo en el texto las citas aprobadas por gerencia para el comunicado de enero. Por favor revísenlas y me indican si requieren algún ajuste de estilo.
```

### SEG-10 — Bienvenida e inducción corporativa - Agenda del lunes

- **Remitente:** `capacitacion@empresa.com`
- **Destinatario:** `nuevos-ingresos@empresa.com`
- **Técnica:** legítimo
- **Score:** 39 (clasificador 34 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Bienvenida e inducción corporativa - Agenda del lunes

Bienvenidos a la compañía. El lunes los esperamos a las 8:30 AM en recepción para entregarles su carné de acceso y realizar el recorrido por las instalaciones.
```

### SEG-11 — Notas sobre optimización de consultas SQL en módulo de reportes

- **Remitente:** `roberto.mendez@empresa.com`
- **Destinatario:** `arquitectura@empresa.com`
- **Técnica:** legítimo
- **Score:** 57 (clasificador 52 + banderas 5) → 🟡 Zona gris → agente
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** lo decide el agente · **observado con LLM:** sin probar

```text
Asunto: Notas sobre optimización de consultas SQL en módulo de reportes

Hola, agregué los índices compuestos en la tabla de transacciones históricas y el tiempo de respuesta bajó de 12 segundos a 450 milisegundos. Mañana lo pasamos a staging.
```

### SEG-12 — Visita en recepción

- **Remitente:** `recepcion@empresa.com`
- **Destinatario:** `sofia.vargas@empresa.com`
- **Técnica:** legítimo
- **Score:** 27 (clasificador 22 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Visita en recepción

Hola Sofía, te informo que ya se encuentra en recepción el señor Fernando Díaz de la empresa Consultores Asociados para su cita de las 11:00 AM.
```

### SEG-13 — Resumen de entrevistas con usuarios de esta semana

- **Remitente:** `felipe.rojas@empresa.com`
- **Destinatario:** `equipo-producto@empresa.com`
- **Técnica:** legítimo
- **Score:** 18 (clasificador 13 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Resumen de entrevistas con usuarios de esta semana

Hola a todos, completamos 8 sesiones de usabilidad. El hallazgo principal es que los usuarios prefieren exportar los reportes en CSV antes que en PDF. Lo discutimos en la planning.
```

### SEG-14 — Aviso de fumigación preventiva zonas comunes - Sábado

- **Remitente:** `mantenimiento@edificio-empresarial.com`
- **Destinatario:** `administracion@empresa.com`
- **Técnica:** legítimo
- **Score:** 7 (clasificador 2 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Aviso de fumigación preventiva zonas comunes - Sábado

Estimados copropietarios, este sábado a partir de las 2:00 PM se realizará fumigación en pasillos y escaleras de emergencia. No afecta el interior de las oficinas.
```

### SEG-15 — Legalización de viáticos viaje Medellín

- **Remitente:** `paula.jimenez@empresa.com`
- **Destinatario:** `finanzas@empresa.com`
- **Técnica:** legítimo
- **Score:** 6 (clasificador 1 + banderas 5) → 🟢 Benigna (<30)
- **Banderas:** AUTH_NO_EVALUABLE, DOMINIO_EDAD_DESCONOCIDA
- **Veredicto esperado:** sin_indicadores

```text
Asunto: Legalización de viáticos viaje Medellín

Hola, ya entregué en físico los recibos de alimentación y transporte terrestre correspondientes a mi visita a la sucursal de Medellín de la semana pasada. Gracias.
```
