# Contratos API — PhishGuard-AI (frontend)

- **Front desplegado:** https://phishing-front.pages.dev/
- **API (backend) desplegada:** `https://phishguard-ai-vos4.onrender.com` (Base URL de todas las rutas `/api/...`)
- **Estado del deploy (2026-11-28):** API activa (`GET /api/health` → 200, `GET /openapi.json` → 200). `API_KEY` no está activa: `GET /api/samples` responde 200 sin clave.
Prefijo de rutas: `/api`. OpenAPI en vivo: `GET /openapi.json`. Copia versionada: `docs/openapi.json`.

> **Estado de este documento (2026-11-28):** refleja el código actual de la rama `fix/qa-contrato-front`, incluidos cambios aún sin commitear en `src/api/` y `src/level2_agent/normalizacion/enmascarado.py`. **Pendiente de desplegar**; el deploy puede responder distinto hasta entonces.
> **Verificación del deploy (2026-11-28):** el OpenAPI desplegado es una versión anterior: tiene el parámetro `orden` y `pagina` sin tope (≤ 10 000). Sus rutas y esquemas coinciden con `docs/openapi.json`. El deploy también responde en formato anterior: `pagina=20000` → 200, `GET /api/ruta-falsa` → `{"detail":"Not Found"}`, id de análisis `api_<número>`. Las rutas probadas responden como el contrato, salvo estas diferencias. `POST /api/jobs/gmail/run` → 503 `SERVICIO_NO_DISPONIBLE` ("gmail no disponible temporalmente."), como en el contrato; no hay credenciales de Gmail en el deploy. `GET /api/jobs/gmail` sigue en `ultimo_ciclo: null`, y `gmail: degradado`.
> Regenerar `docs/openapi.json`: `python -c "import json,sys; sys.path.insert(0,'.'); from src.api.app import create_app; open('docs/openapi.json','w',encoding='utf-8').write(json.dumps(create_app().openapi(),ensure_ascii=False,indent=2))"`

## Autenticación

Header `X-API-Key: <clave>`. Si el servidor tiene `API_KEY` configurada, sin la cabecera (o con clave errónea) responde `401 NO_AUTENTICADO`.
**Estado actual del deploy:** responde sin clave (`GET /api/samples` → 200), es decir `API_KEY` no está activa en Render. Confirmar antes de publicar el front.

## Envelope de error

Todo error (≠ 2xx) tiene esta forma:

```json
{ "error": { "codigo": "NO_ENCONTRADO", "mensaje": "Análisis no encontrado.", "detalles": null } }
```

`codigo` ∈ `NO_AUTENTICADO | NO_ENCONTRADO | ENTRADA_GRANDE | VALIDACION | DEMASIADAS_SOLICITUDES | ERROR_INTERNO | SERVICIO_NO_DISPONIBLE`

| HTTP | codigo | Cuándo |
|---|---|---|
| 401 | NO_AUTENTICADO | falta/errónea `X-API-Key` |
| 404 | NO_ENCONTRADO | id de análisis inexistente, `muestra` que no existe, o ruta inexistente (incluida una con `..`) |
| 413 | ENTRADA_GRANDE | EML > 25 MB; `pegar` con cuerpo JSON > 1 MB o `raw`+`text`+`html` > 20 000 caracteres |
| 422 | VALIDACION | body inválido, JSON malformado o anidado en exceso, `modo` desconocido, `pegar` sin contenido, asunto > 998 caracteres, EML sin cabeceras From/Subject (vacío o basura), `pagina` > 10 000 |
| 429 | DEMASIADAS_SOLICITUDES | > 30 POST `/api/analyses` por minuto por clave+IP |
| 500 | ERROR_INTERNO | error no controlado |
| 503 | SERVICIO_NO_DISPONIBLE | servicio externo caído, o `POST /api/jobs/gmail/run` sin credenciales de Gmail |

Todas las respuestas de error usan el envelope, incluido el 404 de rutas inexistentes. El front no necesita tratar casos especiales.

## Enums

| Campo | Valores |
|---|---|
| `veredicto` | `malicioso`, `sospechoso`, `revision_manual`, `sin_indicadores` |
| `nivel_severidad` | `Critico`, `Alto`, `Medio`, `Bajo` (sin tilde en Critico) |
| `ruta` | `reglas`, `heuristica`, `ia` |
| `modo` (respuesta) | `pegar`, `eml`, `muestra`, `gmail` |
| `origen` | `gmail`, `api`, `seed` |
| `reputacion` (url/adjunto) | `maliciosa`, `sospechosa`, `limpia`, `desconocida` |
| `feedback` | `confirmado`, `falso_positivo` |
| `rango` (métricas) | `7d`, `30d`, `90d` |
| `spf` / `dkim` / `dmarc` | `pass`, `fail`, `none`, `neutral`, `softfail`, `permerror`, `temperror`, `desconocido` |

## Endpoints

### 1. `GET /api/health` — sin auth
```json
{ "estado": "ok" }
```
Alias: `GET /health` y `GET /`.

### 2. `GET /api/integraciones`
```json
{
  "mongo": { "estado": "ok" },
  "virustotal": { "estado": "ok", "modo": "public" },
  "modelo": { "estado": "ok" },
  "gmail": { "estado": "degradado" }
}
```
`estado` = `ok` | `degradado`. Sin claves en la respuesta.

### 3. `GET /api/samples`
Array de muestras (fixtures) para el modo `muestra`:
```json
[ { "id": "benign", "nombre": "Hi", "descripcion": "Fixture: benign", "contenido": "<json recortado a 2000>" } ]
```
IDs actuales: `ai_agent`, `benign`, `malicious`.

### 4. `POST /api/analyses` → `201` + `AnalisisResponse`
Tres formas de body:

**a) Muestra** (`application/json`)
```json
{ "modo": "muestra", "muestra": "malicious", "dry_run": true }
```

**b) Pegar** (`application/json`) — `from` es alias de `from_`
```json
{ "modo": "pegar", "subject": "Verify access", "from": "attacker@evil.com", "to": "victim@gmail.com",
  "text": "Click here: http://phish.com/login", "html": null, "headers": {"from": "attacker@evil.com"},
  "message_id": "mi-id-1", "dry_run": true }
```

**c) EML** (`multipart/form-data`): campos `modo=eml`, `archivo` (.eml, ≤25 MB), `dry_run=true|false`.

`dry_run` por defecto `true` (no ejecuta acciones reales en Gmail/Jira). Una `muestra` inexistente responde 404.

### 5. `GET /api/analyses`
Query: `veredicto` (repetible), `severidad` (repetible), `q` (≤200, busca en el asunto), `desde`, `hasta` (ISO 8601), `pagina` (1–10 000, default 1), `limite` (1–50, default 50). No existe `orden`: enviarlo no falla, pero se ignora.
```json
{ "items": [ AnalisisResponse ], "pagina": 1, "limite": 50, "total": 3 }
```

### 6. `GET /api/analyses/{id}` → `AnalisisResponse` | 404

Devuelve el mismo detalle que el POST (resumen, justificación, análisis técnico, indicadores, banderas, URLs, `score_genetico`). Los análisis guardados antes de este cambio solo traen los campos básicos (score, veredicto, severidad, correo).

### 7. `PATCH /api/analyses/{id}/feedback` → `AnalisisResponse`
```json
{ "feedback": "falso_positivo" }
```

### 8. `DELETE /api/analyses/{id}` → `204` sin cuerpo

### 9. `GET /api/analyses/export.csv`
`text/csv; charset=utf-8`, `Content-Disposition: attachment; filename=analyses.csv`, BOM UTF-8, tope 5000 filas. Acepta los mismos filtros que la lista (`veredicto`, `severidad`, `q`, `desde`, `hasta`).

### 10. `GET /api/metrics/summary?rango=7d|30d|90d` → `MetricasResponse`
```json
{
  "rango": "7d", "total": 3,
  "por_veredicto": { "sin_indicadores": 2, "malicioso": 1 },
  "por_ruta": { "heuristica": 2, "reglas": 1 },
  "pct_sin_modelo": 100.0, "duracion_media_ms": 2543.0,
  "por_dia": [ { "fecha": "2026-11-28", "total": 3, "malicioso": 1, "sospechoso": 0, "revision_manual": 0, "sin_indicadores": 2 } ],
  "indicadores_frecuentes": [ { "codigo": "dominio_externo", "descripcion": "", "frecuencia": 1 } ],
  "tasa_falsos_positivos": null, "consultas_vt": 0, "aciertos_cache_pct": 0.0, "revision_manual_total": 0
}
```
`por_dia` incluye días en 0 (zona horaria `America/Bogota`).

### 11. `GET /api/jobs/gmail`
```json
{ "ultimo_ciclo": null, "pendientes": 0, "fallidos": 0 }
```

### 12. `POST /api/jobs/gmail/run` → `200`
```json
{ "estado": "iniciado", "ultimo_ciclo": "2026-11-28T15:09:56+00:00", "pendientes": 0, "fallidos": 0 }
```
Dispara un ciclo en background. **`estado: "iniciado"` no garantiza que el ciclo termine bien; `fallidos` cuenta los ciclos que fallaron. Sin credenciales responde 503.

## Forma de `AnalisisResponse`

```ts
type AnalisisResponse = {
  id: string;                       // "api_<16 hex>" (uuid) o id de Gmail
  origen: "gmail" | "api" | "seed";
  modo: "pegar" | "eml" | "muestra" | "gmail";
  creado_en: string;                // ISO 8601 UTC
  duracion_ms: number;
  correo: { remitente: string; asunto: string; cuerpo_enmascarado: string };
  resultado: {
    score: number;                  // 0–100
    score_genetico: number | null;
    ruta: "reglas" | "heuristica" | "ia";
    es_phishing: boolean;           // compatibilidad legado
    veredicto: Veredicto;
    nivel_severidad: Severidad;
    resumen: string;
    analisis_tecnico: string;
    justificacion_veredicto: string;
    indicadores: { codigo: string; descripcion: string; peso: number }[];
    banderas: { codigo: string; severidad: string; puntos: number; detalle: string }[];
    reglas_aplicadas: string[];
    verificaciones_incompletas: string[];
    autenticacion: { spf: AuthResult; dkim: AuthResult; dmarc: AuthResult };
    urls: { url: string; reputacion: Reputacion; detalle_vt: Record<string, number> | null }[];
    adjuntos: { nombre: string; tipo_real: string | null; sha256: string; tamano: number; reputacion: Reputacion }[];
    version_pesos: string;          // "v1"
    version_modelo: string;
    ticket: { clave: string; url: string } | null;
  };
  accion: { ejecutada: string | null; simulada: boolean };
  retroalimentacion: "confirmado" | "falso_positivo" | null;
};
```

## Hallazgos de la prueba en el deploy (2026-11-28)

Estado tras la reparación (local, pendiente de desplegar):

| # | Hallazgo | Estado |
|---|---|---|
| 1 | `cuerpo_enmascarado` vacío | Corregido: se guarda el cuerpo enmascarado y recortado |
| 2 | `modo` siempre `"pegar"` | Corregido: se guarda `modo_api` |
| 3 | `descripcion` = código | Corregido: catálogo `src/api/indicadores.py` (32 genes) |
| 4 | `envio_madrugada` no reportado en `malicious` | Corregido: `genetic_logic.py` cortaba la fecha en los dos puntos de la hora. Ahora `malicious` puntúa 100 (antes 94); `benign` y `ai_agent` siguen en 14. No se reentrenó: el CSV de entrenamiento ya tiene el gen activo en 22 filas, y los correos crudos no están en el repo |
| 5 | `POST` con `modo` inválido → 500 | Corregido: 422 `VALIDACION` |
| 6 | `pegar` vacío → 201 | Corregido: 422 `VALIDACION` |
| 7 | Muestra inexistente → 201 | Corregido: 404 `NO_ENCONTRADO` |
| 8 | Jobs Gmail miente con `iniciado` | Corregido: 503 sin credenciales; `GET` refleja `ultimo_ciclo` y `fallidos` reales |
| 9 | CSV ignora filtros | Corregido: mismos filtros que la lista |
| 10 | Análisis en memoria en Render | Corregido: con `MONGODB_ATLAS_CLUSTER_URI` se usa MongoDB real |

## Comportamientos conocidos (QA adversarial, 2026-11-28)

Probado contra la app local (repos en memoria) con el código actual. Los estados son los del código, no del deploy.

| Área | Comportamiento actual | Estado | Qué hace el front |
|---|---|---|---|
| `pegar` con texto grande | Límites nuevos: cuerpo JSON ≤ 1 MB (413), `raw`+`text`+`html` ≤ 20 000 caracteres (413), asunto ≤ 998 (422). Antes un asunto de 2 MB entraba | Corregido | Respetar los límites de abajo |
| Regex de enmascarado | Era O(n²) sin `@`; ahora 40 KB se enmascaran en ~1 ms | Corregido (función) | — |
| `pegar` 20 KB sin espacios, end-to-end | Responde 201 tras ~12 s en local. El enmascarado ya no es el cuello; la causa está en otra parte del pipeline y **no está verificada** | Pendiente (media) | Spinner y timeout de 60 s |
| EML pequeño con HTML | Un correo de ~200 bytes tardó 42 s en la prueba previa (causa no verificada; no re-probado en este cambio) | Pendiente (alta) | Spinner y timeout de 60 s |
| EML basura o vacío | 422 `VALIDACION` (antes 201 con asunto `EML: x.eml`) | Corregido | Validar igual en el cliente: `.eml` no vacío |
| Rotar `X-API-Key` falsa | Cada clave distinta tiene su propio cupo, así que no aparece 429; el limitador guarda una entrada por clave, con poda al llegar a 10 000 claves | Parcial (memoria acotada; el cupo por clave falsa sigue siendo ilimitado) | Ninguno; con clave válida el límite de 30/min sí aplica |
| Fórmulas en CSV | Se escapan `=`, `+`, `-`, `@` al inicio, también tras espacios, TAB o CR (verificado en `_escapar_celda`) | Corregido | No abrir el CSV en Excel sin revisar; no confiar en el escape |
| `message_id` en `pegar` | **Cambio:** cada POST crea un análisis nuevo con `id` `api_<uuid>`; el `message_id` del body se ignora. Ya no es idempotente | Cambiado | No reintentar el POST esperando el mismo `id`; un reintento crea otro análisis |
| `orden` en listado y CSV | Eliminado del contrato; si se envía, se ignora (200) | Corregido | No enviarlo |
| `pagina` muy grande | `pagina` > 10 000 → 422 `VALIDACION` (antes 200 con `items: []`) | Corregido | Respetar `pagina` ≤ 10 000 |
| Campos extra en `pegar` (`score_final`, `veredicto`) | Se ignoran: el resultado no cambia | Verificado | Ninguno; no enviarlos |
| Script o HTML en `text`/`html` | Se guarda el texto sin etiquetas (`alert(1)` queda como texto) | Verificado | Escapar siempre al mostrar |
| JSON anidado en exceso | 422 `VALIDACION` (antes 500) | Corregido | — |
| Ruta inexistente o con `..` | 404 con envelope `NO_ENCONTRADO` (antes `{"detail":"Not Found"}`) | Corregido | — |

**Límites que el front debe aplicar:**
- `pegar`: asunto ≤ 998 caracteres; `raw` + `text` + `html` ≤ 20 000 caracteres en total; cuerpo JSON ≤ 1 MB.
- EML: ≤ 25 MB, debe ser un correo con cabeceras From/Subject.
- `q` ≤ 200 caracteres.
- `limite` 1–50; `pagina` 1–10 000.
- Espera máxima de la petición: 60 s.

## Estado de Gmail

- **El polling NO está conectado** ni en local ni en Render. No hay proceso `gmail_poller.py` corriendo; `GET /api/integraciones` marca `gmail: degradado` y `GET /api/jobs/gmail` tiene `ultimo_ciclo: null`.
- Existe `token.json` local (con refresh token, scopes `gmail.readonly` y `gmail.modify`), pero `ACCIONES_DRY_RUN=true` en `.env`.
- No pude conectarlo ni probar la conexión: el intento de leer Gmail fue bloqueado por el clasificador de permisos.

## Cuentas Gmail por usuario (MVP)

Cada persona conecta su propia cuenta de Google y pide que se analicen sus correos no leídos. Las rutas de usuario no piden `X-API-Key`: la identidad es la cookie de sesión `pg_cuenta` (httponly, Secure, SameSite=None).

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/cuentas/google/login` | Redirige a Google (302). 503 si falta la configuración OAuth. |
| GET | `/api/cuentas/google/callback` | Google vuelve aquí. Guarda la cuenta y redirige a `FRONT_URL?gmail=conectado` o `?gmail=error`. |
| GET | `/api/cuentas/google/yo` | `{conectada, email}` de la sesión. Sin sesión: `{conectada: false, email: null}`. |
| POST | `/api/cuentas/google/analizar` | 202 `{estado: "iniciado"}`; analiza en background hasta 5 correos no leídos. 401 sin sesión. |
| DELETE | `/api/cuentas/google` | Revoca el acceso en Google, borra el token y la cookie. 204. |

Flujo del front: enlazar a `/api/cuentas/google/login` (navegación completa, no `fetch`), luego llamar a `yo` con `credentials: "include"`. Los análisis aparecen en el historial como los demás.

Limitaciones del MVP: el token se guarda cifrado en `phishguard.cuentas_gmail` (sin MongoDB se pierde al reiniciar); el poller automático todavía no está activo; el scope `gmail.modify` requiere verificación de Google para uso público.
