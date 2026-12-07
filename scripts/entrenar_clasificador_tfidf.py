"""Entrena el clasificador TF-IDF + Regresión Logística y lo exporta a JSON.

1. Junta los datasets disponibles (CSV asunto,cuerpo,label,plantilla):
   - data/evaluacion/correos_texto_es.csv  (sintético, scripts/generar_dataset_texto.py)
   - data/evaluacion/spaphish_limpio.csv  (real, etiqueta de 3 expertos; preparar_spaphish.py)
   - data/evaluacion/spearphishmx_limpio.csv  (preparar_spearphishmx.py): SOLO su phishing y
     solo los correos que no están en SpaPhish. Su etiqueta 0 significa "no spear-phishing" y
     contradice a los expertos de SpaPhish en ~470 correos repetidos, así que se descarta.
2. Validación cruzada AGRUPADA por asunto normalizado (StratifiedGroupKFold, 5 pliegues):
   un mismo asunto (plantilla o reenvío) nunca cruza pliegues, ni entre datasets.
   HIPERPARAMETROS y PESO_SINTETICO salen del barrido del 2026-12-06 (12 combinaciones):
   mejor F2 en SpaPhish fuera de pliegue y en el set externo, sin phishing directo a benigno.
3. Métricas fuera de pliegue (precision, sensibilidad, especificidad, F1, F2, ROC-AUC, PR-AUC,
   reparto por ruta) y evaluación externa en data/evaluacion/correos_comprobacion.json,
   que NUNCA entra al entrenamiento.
4. Reentrena con todo y exporta data/modelo/clasificador_v2.json.

sklearn solo se usa aquí (requirements-dev.txt); en runtime la inferencia es Python puro.

Uso:
    python scripts/entrenar_clasificador_tfidf.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore[import-untyped]
from sklearn.linear_model import LogisticRegression  # type: ignore[import-untyped]
from sklearn.metrics import average_precision_score, roc_auc_score  # type: ignore[import-untyped]
from sklearn.model_selection import (  # type: ignore[import-untyped]
    StratifiedGroupKFold,
    cross_val_predict,
)
from sklearn.pipeline import Pipeline  # type: ignore[import-untyped]

PROYECTO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROYECTO))

from src.level3_logic.modelo import PALABRAS_VACIAS_ES, limpiar_texto  # noqa: E402

EVALUACION = PROYECTO / "data" / "evaluacion"
SINTETICO = EVALUACION / "correos_texto_es.csv"
SPAPHISH = EVALUACION / "spaphish_limpio.csv"
SPEARPHISHMX = EVALUACION / "spearphishmx_limpio.csv"
RUTA_EXTERNA = EVALUACION / "correos_comprobacion.json"
RUTA_MODELO = PROYECTO / "data" / "modelo" / "clasificador_v2.json"
RUTA_INFORME = EVALUACION / "informe_clasificador_v2.json"
UMBRAL_BAJO, UMBRAL_ALTO = 30.0, 75.0
HIPERPARAMETROS: dict[str, Any] = {
    "tfidf__ngram_range": (1, 2),
    "tfidf__min_df": 2,
    "clasificador__C": 30.0,
}
# El sintético (español de Colombia, 446 correos) pesaría poco frente a ~3 000 correos
# mexicanos; con peso 3 el modelo conserva el vocabulario local (DIAN, Nequi, Servientrega...).
PESO_SINTETICO = 3.0


def construir_pipeline(c: float = 1.0) -> Pipeline:
    """TF-IDF (1-2 gramas, tf sublineal, sin palabras vacías) + regresión logística balanceada.

    Recibe texto crudo: la limpieza va dentro del vectorizador (misma que en runtime).
    """
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            preprocessor=limpiar_texto, ngram_range=(1, 2), max_features=5000,
            sublinear_tf=True, stop_words=list(PALABRAS_VACIAS_ES),
        )),
        ("clasificador", LogisticRegression(C=c, class_weight="balanced", max_iter=3000)),
    ])


def exportar_modelo(
    pipeline: Pipeline,
    *,
    version: str,
    conjunto: str = "",
    metricas: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Pipeline entrenado → dict con el schema ClasificadorTexto."""
    tfidf = pipeline.named_steps["tfidf"]
    clf = pipeline.named_steps["clasificador"]
    coef = clf.coef_[0]
    return {
        "version": version,
        "fecha": date.today().isoformat(),
        "conjunto_entrenamiento": conjunto,
        "ngram_max": int(tfidf.ngram_range[1]),
        "hiperparametros": {"C": float(clf.C), "max_features": tfidf.max_features,
                            "min_df": tfidf.min_df, "sublinear_tf": True,
                            "class_weight": "balanced"},
        "metricas_entrenamiento": metricas or {},
        "intercepto": float(clf.intercept_[0]),
        "palabras_vacias": sorted(tfidf.stop_words or []),
        "vocabulario": {
            termino: [float(tfidf.idf_[i]), float(coef[i])]
            for termino, i in sorted(tfidf.vocabulary_.items())
        },
    }


def _asunto_normalizado(asunto: str) -> str:
    return re.sub(r"[^a-záéíóúñ]+", " ", asunto.lower()).strip() or "sin_asunto"


def _leer_csv(ruta: Path) -> list[dict[str, str]]:
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def leer_datasets() -> tuple[list[str], list[int], list[str], list[str]]:
    """Textos, etiquetas, grupos de CV y origen (nombre del dataset) de cada correo."""
    spaphish = _leer_csv(SPAPHISH)
    asuntos_spaphish = {_asunto_normalizado(f["asunto"]) for f in spaphish}
    spearphishmx = [
        f for f in _leer_csv(SPEARPHISHMX)
        if f["label"] == "1" and _asunto_normalizado(f["asunto"]) not in asuntos_spaphish
    ]
    textos: list[str] = []
    etiquetas: list[int] = []
    grupos: list[str] = []
    origen: list[str] = []
    for nombre, filas in (("sintetico", _leer_csv(SINTETICO)), ("spaphish", spaphish),
                          ("spearphishmx", spearphishmx)):
        for f in filas:
            textos.append(f"{f['asunto']}\n{f['cuerpo']}")
            etiquetas.append(int(f["label"]))
            # Datasets reales comparten la clave de asunto: un correo repetido cae en un pliegue.
            grupos.append(f"sint:{f['plantilla']}" if nombre == "sintetico"
                          else _asunto_normalizado(f["asunto"]))
            origen.append(nombre)
    return textos, etiquetas, grupos, origen


def evaluar_scores(scores: Sequence[float], etiquetas: Sequence[int]) -> dict[str, Any]:
    """Métricas binarias (corte en 50) + AUCs + reparto por ruta (<30 / 30–75 / >75)."""
    pares = list(zip(scores, etiquetas, strict=True))
    tp = sum(s >= 50 and y == 1 for s, y in pares)
    fp = sum(s >= 50 and y == 0 for s, y in pares)
    fn = sum(s < 50 and y == 1 for s, y in pares)
    tn = len(pares) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    def f_beta(beta: float) -> float:
        b2 = beta * beta
        return (1 + b2) * precision * recall / (b2 * precision + recall) if tp else 0.0

    n = len(pares)
    benigna = sum(s < UMBRAL_BAJO for s, _ in pares)
    maliciosa = sum(s > UMBRAL_ALTO for s, _ in pares)
    ambas_clases = len(set(etiquetas)) == 2
    return {
        "n": n,
        "matriz_confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "accuracy": round((tp + tn) / n, 4),
        "precision": round(precision, 4),
        "sensibilidad": round(recall, 4),
        "especificidad": round(tn / (tn + fp), 4) if tn + fp else 0.0,
        "f1": round(f_beta(1.0), 4),
        "f2": round(f_beta(2.0), 4),  # pesa más la sensibilidad: perder phishing cuesta más
        "roc_auc": round(float(roc_auc_score(etiquetas, scores)), 4) if ambas_clases else None,
        "pr_auc": (round(float(average_precision_score(etiquetas, scores)), 4)
                   if ambas_clases else None),
        "rutas_pct": {
            "benigna_<30": round(100 * benigna / n, 2),
            "zona_gris_30_75": round(100 * (n - benigna - maliciosa) / n, 2),
            "maliciosa_>75": round(100 * maliciosa / n, 2),
        },
        # Errores graves: phishing que salta a benigno / legítimo que salta a malicioso.
        "phishing_a_benigna": sum(s < UMBRAL_BAJO and y == 1 for s, y in pares),
        "legitimo_a_maliciosa": sum(s > UMBRAL_ALTO and y == 0 for s, y in pares),
    }


def _evaluar_externo(pipeline: Pipeline) -> dict[str, Any] | None:
    if not RUTA_EXTERNA.exists():
        return None
    correos = json.loads(RUTA_EXTERNA.read_text(encoding="utf-8"))["correos"]
    textos = [f"{c['asunto']}\n{c['cuerpo']}" for c in correos]
    scores = [float(100 * p) for p in pipeline.predict_proba(textos)[:, 1]]
    return {
        **evaluar_scores(scores, [int(c["es_phishing"]) for c in correos]),
        "scores": {f"{c['id']}-{c['etiqueta_detalle']}": round(s, 1)
                   for c, s in zip(correos, scores, strict=True)},
    }


def main() -> None:
    textos, etiquetas, grupos, origen = leer_datasets()
    usados = sorted(set(origen))
    pliegues = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    pesos = [PESO_SINTETICO if o == "sintetico" else 1.0 for o in origen]
    modelo_base = construir_pipeline().set_params(**HIPERPARAMETROS)

    proba_cv = cross_val_predict(
        modelo_base, textos, etiquetas, groups=grupos, cv=pliegues, method="predict_proba",
        n_jobs=-1, params={"clasificador__sample_weight": pesos},
    )[:, 1]
    final = modelo_base.fit(textos, etiquetas, clasificador__sample_weight=pesos)
    informe: dict[str, Any] = {
        "fecha": date.today().isoformat(),
        "datasets": {o: {"n": origen.count(o),
                         "phishing": sum(e for e, oo in zip(etiquetas, origen, strict=True)
                                         if oo == o)} for o in usados},
        "n": len(textos),
        "phishing": sum(etiquetas),
        "legitimos": len(etiquetas) - sum(etiquetas),
        "hiperparametros": {k: str(v) for k, v in HIPERPARAMETROS.items()},
        "peso_sintetico": PESO_SINTETICO,
        "cv_5_pliegues_agrupada": evaluar_scores([float(100 * p) for p in proba_cv], etiquetas),
        # SpaPhish es el único real con etiqueta de experto en ambas clases: métrica de referencia.
        "cv_solo_spaphish": evaluar_scores(
            [float(100 * p) for p, o in zip(proba_cv, origen, strict=True) if o == "spaphish"],
            [e for e, o in zip(etiquetas, origen, strict=True) if o == "spaphish"],
        ),
        "externo_correos_comprobacion": _evaluar_externo(final),
    }
    cv = informe["cv_5_pliegues_agrupada"]
    modelo = exportar_modelo(
        final, version="clasificador_v2",
        conjunto=f"{' + '.join(usados)} ({len(textos)} correos), CV 5 pliegues agrupada",
        metricas={k: cv[k] for k in (
            "accuracy", "precision", "sensibilidad", "f1", "f2", "roc_auc")},
    )
    RUTA_MODELO.write_text(json.dumps(modelo, ensure_ascii=False, indent=1), encoding="utf-8")
    RUTA_INFORME.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(informe, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
