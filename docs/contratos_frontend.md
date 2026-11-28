# Contratos API — PhishGuard-AI (frontend)

Base URL (deploy): `https://phishguard-ai-vos4.onrender.com`
Prefijo de rutas: `/api`. OpenAPI en vivo: `GET /openapi.json`.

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
| 404 | NO_ENCONTRADO | id de análisis inexistente, o `muestra` que no existe |
| 413 | ENTRADA_GRANDE | EML > 25 MB |
| 422 | VALIDACION | body inválido, JSON malformado, `modo` desconocido, o `pegar` sin contenido |
| 429 | DEMASIADAS_SOLICITUDES | > 30 POST `/api/analyses` por minuto por clave+IP |
| 500 | ERROR_INTERNO | error no controlado |
| 503 | SERVICIO_NO_DISPONIBLE | servicio externo caído, o `POST /api/jobs/gmail/run` sin credenciales de Gmail |

**Excepciones al envelope (el front debe tolerarlas):**
- Una ruta con `..` en el id (p. ej. `/api/analyses/..%2F..`) responde 404 con `{"detail":"Not Found"}` (respuesta de FastAPI, no del envelope).
- JSON anidado a profundidad ~2000 responde 500 `ERROR_INTERNO` (sin filtrar trazas).
- El rechazo por tamaño de cuerpo `413 ENTRADA_GRANDE` solo está documentado para EML; un `pegar` muy grande hoy no se rechaza (ver límites abajo).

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
Query: `veredicto` (repetible), `severidad` (repetible), `q` (≤200, busca en el asunto), `desde`, `hasta` (ISO 8601), `pagina` (≥1, default 1), `limite` (1–50, default 50). `orden` se acepta pero **no tiene efecto** todavía.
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
  id: string;                       // "api_<n>" o id de Gmail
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

Probado contra la app local con repos en memoria. Los puntos marcados **Pendiente** están
en el plan de correcciones; el front debe asumir el comportamiento actual hasta que se corrijan.

| Área | Comportamiento actual | Estado | Qué hace el front |
|---|---|---|---|
| `pegar` con texto grande sin espacios | Tiempo cuadrático: 10 KB 0.27 s, 20 KB 0.73 s, 40 KB 2.7 s (regex `CORREO_PATRON` sin `@`) | Pendiente (alta) | Limitar el texto a **≤ 20 KB** en la UI |
| `pegar` sin tope de tamaño | Un asunto de 2 MB se acepta (201) tras ~4 s | Pendiente (alta) | Igual que arriba |
| EML pequeño con HTML | Un correo de ~200 bytes tardó 42 s en responder (causa no verificada; sospecha: llamada de red sin respuesta) | Pendiente (alta) | Mostrar spinner y timeout de 60 s |
| EML basura o vacío | Responde 201 con `modo: "eml"`, asunto `EML: x.eml` | Pendiente (media) | Validar en el cliente que el archivo sea `.eml` no vacío |
| Rotar `X-API-Key` falsa | Cada clave distinta tiene su propio cupo, así que no aparece 429; el limitador guarda una entrada por clave sin límite de memoria | Pendiente (baja) | Ninguno; con clave válida el límite de 30/min sí aplica |
| Fórmulas en CSV | Un asunto con `=`, `+`, `-` o `@` al inicio se escapa con `'`; con TAB o CR delante no se escapa | Pendiente (media) | No abrir el CSV en Excel sin revisar; no confiar en el escape |
| `message_id` repetido en `pegar` | Devuelve el mismo `id` con 201 (no crea un duplicado) | Observado | Tratar el 201 como idempotente |
| `orden` en listado y CSV | Sin efecto | Pendiente (baja) | No enviarlo |
| `pagina` muy grande | `pagina: 1e30` → 200 con `items: []` | Observado | Ninguno |
| Campos extra en `pegar` (`score_final`, `veredicto`) | Se ignoran: el resultado no cambia | Verificado | Ninguno; no enviarlos |
| Script o HTML en `text`/`html` | Se guarda el texto sin etiquetas (`alert(1)` queda como texto) | Verificado | Escapar siempre al mostrar |

**Límites que el front debe aplicar hoy:**
- `pegar`: asunto ≤ 200 caracteres, cuerpo (`text` o `html`) ≤ 20 KB.
- `q` ≤ 200 caracteres; `orden` ≤ 50 caracteres (y no se envía).
- `limite` 1–50; `pagina` ≥ 1.
- Espera máxima de la petición: 60 s.

## Estado de Gmail

- **El polling NO está conectado** ni en local ni en Render. No hay proceso `gmail_poller.py` corriendo; `GET /api/integraciones` marca `gmail: degradado` y `GET /api/jobs/gmail` tiene `ultimo_ciclo: null`.
- Existe `token.json` local (con refresh token, scopes `gmail.readonly` y `gmail.modify`), pero `ACCIONES_DRY_RUN=true` en `.env`.
- No pude conectarlo ni probar la conexión: el intento de leer Gmail fue bloqueado por el clasificador de permisos.
