"""Preprocesa SpearPhishMX (Díaz Zeferino, 2026, Mendeley Data) para el clasificador TF-IDF.

Problemas encontrados en la revisión y cómo se tratan:
1. Duplicados (hash / asunto+cuerpo) → se eliminan.
2. Fuga por saludo: ~97 % de las etiquetas 0 empiezan con un "Hola Nombre Apellido," insertado
   y las 1 con "Estimado/a" → se quita la línea de saludo inicial y el nombre del destinatario.
3. Marcadores de anonimización (<EMAIL>, <TELEFONO>, <RFC>, <CLABE>) que no existen en correos
   reales → se quitan o se vuelven un número.
4. URLs desactivadas (hxxp://, [.]) → se reactivan como texto para que limpiar_texto las
   normalice igual que en producción (url_enlace).
5. La etiqueta 0 es "no spear-phishing", NO "legítimo": ~38 % son estafas masivas (premios,
   Netflix, "tus fotos serán borradas") → se descartan las 0 con vocabulario de estafa.
6. Ruido de etiqueta en ambos sentidos (Zoom falso etiquetado 0, comunicados institucionales
   etiquetados 1) → se descartan las filas que la validación cruzada contradice con mucha
   confianza (0 con p ≥ 0.85, 1 con p ≤ 0.05).

Uso:
    python scripts/preparar_spearphishmx.py <ruta a SpearPhishMX_dataset_publico.csv>
Salida: data/evaluacion/spearphishmx_limpio.csv (asunto, cuerpo, label, plantilla).
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROYECTO))

from scripts.entrenar_clasificador_tfidf import construir_pipeline  # noqa: E402

RUTA_SALIDA = PROYECTO / "data" / "evaluacion" / "spearphishmx_limpio.csv"
UMBRAL_RUIDO_0, UMBRAL_RUIDO_1 = 0.85, 0.05

_SALUDO = re.compile(
    r"^\s*(¡?hola|estimad[oa](/o)?|atenci[oó]n|buen(os)? d[ií]as?|buenas tardes)\b[^\n]*\n",
    re.IGNORECASE,
)
_ESTAFA = re.compile(
    r"ganador|premio|sorteo|felicidades|ser[aá] eliminad|ser[aá]n borrad|vencer[aá] hoy|"
    r"renueve|suscripci[oó]n|paquete pendiente|herencia|negocio multimillonario|bitcoin|"
    r"cripto|haga clic|click below|prime|netflix|mcafee|icloud|shein|pedido detenido|"
    r"tus fotos|caducad|membres[ií]a|pago fall|almacenamiento",
    re.IGNORECASE,
)


def reactivar_urls(texto: str) -> str:
    """hxxp://x[.]com → http://x.com (solo texto, nada se visita)."""
    texto = re.sub(r"hxxp", "http", texto, flags=re.IGNORECASE).replace("[.]", ".")
    return re.sub(r"\[(https?://|www\.)", r"\1", texto)


def limpiar_correo(asunto: str, cuerpo: str, destinatario: str) -> tuple[str, str]:
    """Quita los artefactos del dataset que delatan la etiqueta (puntos 2-4 del docstring)."""
    cuerpo = _SALUDO.sub("", cuerpo.replace("_x000D_", " "), count=1)
    for parte in {destinatario, *destinatario.split()}:
        if len(parte) > 2:
            cuerpo = cuerpo.replace(parte, " ")
            asunto = asunto.replace(parte, " ")
    cuerpo = re.sub(r"<TELEFONO>|<RFC>|<CLABE>", " 0 ", cuerpo).replace("<EMAIL>", " ")
    return reactivar_urls(asunto).strip(), reactivar_urls(cuerpo).strip()


def grupo_de(asunto: str) -> str:
    """Asunto normalizado: los correos de una misma plantilla quedan en el mismo pliegue."""
    return re.sub(r"[^a-záéíóúñ ]", "", asunto.lower()).strip() or "sin_asunto"


def leer_y_limpiar(ruta: Path) -> tuple[list[dict[str, str]], dict[str, int]]:
    with ruta.open(encoding="utf-8", newline="") as f:
        crudas = list(csv.DictReader(f, delimiter=";"))
    conteo = {"leidas": len(crudas), "duplicadas": 0, "estafas_en_0": 0}
    vistos: set[str] = set()
    filas: list[dict[str, str]] = []
    for c in crudas:
        llave_texto = (c["asunto"] or "") + "|" + c["cuerpo_sanitizado"]
        if c["hash"] in vistos or llave_texto in vistos:
            conteo["duplicadas"] += 1
            continue
        vistos.update({c["hash"], llave_texto})
        texto_crudo = (c["asunto"] or "") + " " + c["cuerpo_sanitizado"]
        if c["etiqueta"] == "0" and _ESTAFA.search(texto_crudo):
            conteo["estafas_en_0"] += 1
            continue
        asunto, cuerpo = limpiar_correo(
            c["asunto"] or "", c["cuerpo_sanitizado"], c["destinatario_detectado_v2"] or "",
        )
        filas.append({"asunto": asunto, "cuerpo": cuerpo, "label": c["etiqueta"],
                      "plantilla": grupo_de(c["asunto"] or "")})
    return filas, conteo


def quitar_ruido(filas: list[dict[str, str]]) -> tuple[list[dict[str, str]], int, int]:
    """Descarta filas cuya etiqueta contradice con mucha confianza la predicción fuera de pliegue.

    Umbrales: etiqueta 0 con p >= 0.85, etiqueta 1 con p <= 0.05.
    """
    from sklearn.model_selection import (  # type: ignore[import-untyped]
        StratifiedGroupKFold,
        cross_val_predict,
    )

    textos = [f"{f['asunto']}\n{f['cuerpo']}" for f in filas]
    etiquetas = [int(f["label"]) for f in filas]
    proba = cross_val_predict(
        construir_pipeline(10.0), textos, etiquetas, groups=[f["plantilla"] for f in filas],
        cv=StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42),
        method="predict_proba", n_jobs=-1,
    )[:, 1]
    ruido_0 = {i for i, (p, y) in enumerate(zip(proba, etiquetas, strict=True))
               if y == 0 and p >= UMBRAL_RUIDO_0}
    ruido_1 = {i for i, (p, y) in enumerate(zip(proba, etiquetas, strict=True))
               if y == 1 and p <= UMBRAL_RUIDO_1}
    limpias = [f for i, f in enumerate(filas) if i not in ruido_0 | ruido_1]
    return limpias, len(ruido_0), len(ruido_1)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Uso: python scripts/preparar_spearphishmx.py <SpearPhishMX_dataset_publico.csv>")
    filas, conteo = leer_y_limpiar(Path(sys.argv[1]))
    filas, ruido_0, ruido_1 = quitar_ruido(filas)
    with RUTA_SALIDA.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=["asunto", "cuerpo", "label", "plantilla"])
        escritor.writeheader()
        escritor.writerows(filas)
    unos = sum(f["label"] == "1" for f in filas)
    print({**conteo, "ruido_0_descartadas": ruido_0, "ruido_1_descartadas": ruido_1,
           "finales": len(filas), "phishing": unos, "legitimos": len(filas) - unos})


if __name__ == "__main__":
    main()
