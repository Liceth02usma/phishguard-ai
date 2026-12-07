"""Prepara SpaPhish (Bustio-Martínez et al., 2026, Mendeley Data, DOI 10.17632/hz2d6gz7pc.5,
CC BY 4.0) para el clasificador TF-IDF.

SpaPhish son correos reales en español etiquetados phishing/legítimo por 3 expertos (voto de
mayoría + 4.º experto en desacuerdos). Es la fuente con etiquetas más fiables: SpearPhishMX
reutiliza ~745 de estos correos con otra semántica de etiqueta (spear vs. resto), por eso el
entrenamiento descarta los correos de SpearPhishMX que se repiten aquí.

En SpaPhish las URLs del phishing casi nunca están en el cuerpo (van en la columna `urls`):
se agregan al final del cuerpo para que el texto se parezca al de producción.

Uso:
    python scripts/preparar_spaphish.py "<ruta a Spaphish dataset - DiB.csv>"
Salida: data/evaluacion/spaphish_limpio.csv (asunto, cuerpo, label, plantilla).
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent
RUTA_SALIDA = PROYECTO / "data" / "evaluacion" / "spaphish_limpio.csv"


def normalizar_asunto(asunto: str) -> str:
    """Clave de grupo/duplicado compartida por todos los datasets reales."""
    return re.sub(r"[^a-záéíóúñ]+", " ", asunto.lower()).strip() or "sin_asunto"


def preparar(ruta: Path) -> list[dict[str, str]]:
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    salida: list[dict[str, str]] = []
    for fila in filas:
        asunto = fila["subject"] or ""
        urls = " ".join(re.findall(r"\[([^\]]+)\]", fila["urls"] or ""))
        salida.append({
            "asunto": asunto,
            "cuerpo": f"{fila['body'] or ''}\n{urls}".strip(),
            "label": fila["Label"],
            "plantilla": normalizar_asunto(asunto),
        })
    return salida


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit('Uso: python scripts/preparar_spaphish.py "<Spaphish dataset - DiB.csv>"')
    filas = preparar(Path(sys.argv[1]))
    with RUTA_SALIDA.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=["asunto", "cuerpo", "label", "plantilla"])
        escritor.writeheader()
        escritor.writerows(filas)
    unos = sum(f["label"] == "1" for f in filas)
    print(f"{len(filas)} correos ({unos} phishing, {len(filas) - unos} legítimos) en {RUTA_SALIDA}")


if __name__ == "__main__":
    main()
