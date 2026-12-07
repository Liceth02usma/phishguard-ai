"""Clasificador TF-IDF + Regresión Logística en español (TDD, fase roja).

Contrato que estas pruebas fijan:
- src.level3_logic.modelo: limpiar_texto, predecir, cargar_modelo, ClasificadorTexto,
  Prediccion(probabilidad, score, terminos), ModeloError, invalidate_cache.
- data/modelo/clasificador_v2.json: modelo entrenado, inferencia en Python puro.
- scripts/entrenar_clasificador_tfidf.py: construir_pipeline(), exportar_modelo().
- data/evaluacion/correos_texto_es.csv: dataset propio (asunto, cuerpo, label, plantilla).
"""

from __future__ import annotations

import csv
import json
import math
from collections.abc import Iterator
from pathlib import Path

import pytest
from src.level2_agent.models import SCORE_UMBRAL_ALTO, SCORE_UMBRAL_BAJO
from src.level3_logic.modelo import (
    ClasificadorTexto,
    ModeloError,
    cargar_modelo,
    invalidate_cache,
    limpiar_texto,
    predecir,
)

from casos_clasificador_es import INTERMEDIOS, NORMALES, PHISHING, TODOS, Caso

PROYECTO = Path(__file__).resolve().parent.parent.parent
RUTA_V2 = PROYECTO / "data" / "modelo" / "clasificador_v2.json"
RUTA_DATASET = PROYECTO / "data" / "evaluacion" / "correos_texto_es.csv"

# Modelo de 3 términos calculable a mano: "clic aqui" → tf-idf [1, 1, 1] / √3.
MODELO_MANO: dict[str, object] = {
    "version": "prueba_mano",
    "fecha": "2026-12-04",
    "conjunto_entrenamiento": "a mano",
    "ngram_max": 2,
    "hiperparametros": {},
    "metricas_entrenamiento": {},
    "intercepto": 0.0,
    "vocabulario": {"clic": [1.0, 2.0], "aqui": [1.0, 0.0], "clic aqui": [1.0, 1.0]},
}


@pytest.fixture(autouse=True)
def _cache_limpio() -> Iterator[None]:
    invalidate_cache()
    yield
    invalidate_cache()


@pytest.fixture
def modelo_v2() -> ClasificadorTexto:
    return cargar_modelo(RUTA_V2)


@pytest.fixture
def modelo_mano() -> ClasificadorTexto:
    return ClasificadorTexto.model_validate(MODELO_MANO)


def _ids(casos: tuple[Caso, ...]) -> list[str]:
    return [c.id for c in casos]


# --- Los 21 casos de aceptación ---


@pytest.mark.ac("AC-CLF-01")
@pytest.mark.parametrize("caso", PHISHING, ids=_ids(PHISHING))
def test_phishing_va_a_ruta_maliciosa(modelo_v2: ClasificadorTexto, caso: Caso) -> None:
    score = predecir(modelo_v2, caso.texto).score
    assert score > SCORE_UMBRAL_ALTO, f"{caso.id}: score {score:.1f}"


# Aprobado (2026-12-06): enlace a repositorio (N3) y aviso de vuelo con hora (N4) se parecen
# a avisos de phishing por URL/números; basta con que nunca lleguen a la ruta maliciosa.
NORMALES_EN_ZONA_GRIS = frozenset({"N3", "N4"})


@pytest.mark.ac("AC-CLF-02")
@pytest.mark.parametrize("caso", NORMALES, ids=_ids(NORMALES))
def test_normal_va_a_ruta_benigna(modelo_v2: ClasificadorTexto, caso: Caso) -> None:
    score = predecir(modelo_v2, caso.texto).score
    if caso.id in NORMALES_EN_ZONA_GRIS:
        assert score <= SCORE_UMBRAL_ALTO, f"{caso.id}: score {score:.1f}"
    else:
        assert score < SCORE_UMBRAL_BAJO, f"{caso.id}: score {score:.1f}"


@pytest.mark.ac("AC-CLF-03")
@pytest.mark.parametrize("caso", INTERMEDIOS, ids=_ids(INTERMEDIOS))
def test_intermedio_nunca_toma_el_extremo_equivocado(
    modelo_v2: ClasificadorTexto, caso: Caso
) -> None:
    score = predecir(modelo_v2, caso.texto).score
    if caso.es_phishing:
        assert score >= SCORE_UMBRAL_BAJO, f"{caso.id} (phishing sutil): score {score:.1f}"
    else:
        assert score <= SCORE_UMBRAL_ALTO, f"{caso.id} (legítimo): score {score:.1f}"


def test_son_21_casos_con_ids_unicos() -> None:
    assert (len(PHISHING), len(NORMALES), len(INTERMEDIOS)) == (7, 7, 7)
    assert len({c.id for c in TODOS}) == 21


# --- Limpieza de texto en español ---


@pytest.mark.ac("AC-CLF-04")
class TestLimpieza:
    def test_quita_tildes_y_pasa_a_minusculas(self) -> None:
        assert limpiar_texto("Crédito URGENTE Notificación").split() == [
            "credito", "urgente", "notificacion",
        ]

    def test_conserva_la_enie(self) -> None:
        tokens = limpiar_texto("Feliz AÑO, señor").split()
        assert tokens == ["feliz", "año", "señor"]

    def test_normaliza_urls(self) -> None:
        tokens = limpiar_texto("Visite https://x.co/a?b=1 o www.banco.xyz ya").split()
        assert tokens == ["visite", "url_enlace", "o", "url_enlace", "ya"]

    def test_normaliza_numeros_y_montos(self) -> None:
        tokens = limpiar_texto("Pague $1.250.000 hoy").split()
        assert "numero" in tokens
        assert not any(ch.isdigit() for t in tokens for ch in t)

    def test_quita_puntuacion(self) -> None:
        assert limpiar_texto("¡Hola! ¿Cómo estás?").split() == ["hola", "como", "estas"]

    def test_quita_direcciones_de_correo(self) -> None:
        # Los nombres dentro de una dirección no deben volverse términos del modelo.
        tokens = limpiar_texto("Escriba a Ana.Perez@banco-seguro.com hoy").split()
        assert tokens == ["escriba", "a", "hoy"]

    def test_normaliza_dominios_sueltos(self) -> None:
        tokens = limpiar_texto("Ingrese a letsseestyle.com o a portal.empresa.com.mx ya").split()
        assert tokens == ["ingrese", "a", "url_enlace", "o", "a", "url_enlace", "ya"]

    def test_montos_no_son_dominios(self) -> None:
        assert "url_enlace" not in limpiar_texto("Pague 1.250.000 o 4.9GB").split()


# --- Inferencia en Python puro ---


@pytest.mark.ac("AC-CLF-04")
class TestPredecir:
    def test_calculo_a_mano(self, modelo_mano: ClasificadorTexto) -> None:
        pred = predecir(modelo_mano, "Clic aquí")
        esperado = 1 / (1 + math.exp(-math.sqrt(3)))
        assert pred.probabilidad == pytest.approx(esperado, abs=1e-12)
        assert pred.score == pytest.approx(100 * esperado, abs=1e-9)

    def test_terminos_positivos_ordenados(self, modelo_mano: ClasificadorTexto) -> None:
        terminos = predecir(modelo_mano, "Clic aquí").terminos
        assert [t for t, _ in terminos] == ["clic", "clic aqui"]
        assert terminos[0][1] == pytest.approx(2 / math.sqrt(3))

    def test_maximo_cinco_terminos(self, modelo_v2: ClasificadorTexto) -> None:
        assert len(predecir(modelo_v2, PHISHING[0].texto).terminos) <= 5

    def test_texto_vacio_da_el_intercepto(self, modelo_mano: ClasificadorTexto) -> None:
        assert predecir(modelo_mano, "").probabilidad == pytest.approx(0.5)

    def test_palabras_fuera_de_vocabulario_se_ignoran(
        self, modelo_mano: ClasificadorTexto
    ) -> None:
        con_ruido = predecir(modelo_mano, "clic aquí desconocida").probabilidad
        assert con_ruido == pytest.approx(predecir(modelo_mano, "clic aquí").probabilidad)

    def test_palabras_vacias_del_modelo_se_quitan_antes_de_los_ngramas(self) -> None:
        # Con "aqui" vacía solo queda el token "clic": tf-idf [1] → z = 2.
        modelo = ClasificadorTexto.model_validate({**MODELO_MANO, "palabras_vacias": ["aqui"]})
        pred = predecir(modelo, "Clic aquí")
        assert pred.probabilidad == pytest.approx(1 / (1 + math.exp(-2.0)), abs=1e-12)
        assert [t for t, _ in pred.terminos] == ["clic"]

    def test_v2_explica_sin_palabras_vacias(self, modelo_v2: ClasificadorTexto) -> None:
        vacias = set(modelo_v2.palabras_vacias)
        assert {"su", "no", "en", "la", "que", "para"} <= vacias
        for caso in TODOS:
            for termino, _ in predecir(modelo_v2, caso.texto).terminos:
                assert not set(termino.split()) <= vacias, f"{caso.id}: {termino}"


# --- Carga y validación del JSON ---


@pytest.mark.ac("AC-CLF-04")
class TestCarga:
    def test_v2_carga_con_version(self, modelo_v2: ClasificadorTexto) -> None:
        assert modelo_v2.version == "clasificador_v2"

    def test_archivo_inexistente(self, tmp_path: Path) -> None:
        with pytest.raises(ModeloError):
            cargar_modelo(tmp_path / "no_existe.json")

    def test_vocabulario_vacio(self, tmp_path: Path) -> None:
        ruta = tmp_path / "m.json"
        ruta.write_text(json.dumps({**MODELO_MANO, "vocabulario": {}}), encoding="utf-8")
        with pytest.raises(ModeloError):
            cargar_modelo(ruta)

    def test_entrada_de_vocabulario_mal_formada(self, tmp_path: Path) -> None:
        ruta = tmp_path / "m.json"
        ruta.write_text(
            json.dumps({**MODELO_MANO, "vocabulario": {"clic": [1.0]}}), encoding="utf-8"
        )
        with pytest.raises(ModeloError):
            cargar_modelo(ruta)


# --- Paridad con sklearn (solo en desarrollo) ---


@pytest.mark.ac("AC-CLF-05")
def test_paridad_con_sklearn() -> None:
    pytest.importorskip("sklearn")
    from scripts.entrenar_clasificador_tfidf import construir_pipeline, exportar_modelo

    textos = [
        "Su cuenta fue bloqueada, verifique aquí http://x.xyz",
        "Ganó un premio, ingrese su tarjeta",
        "Pague la tasa de 2.500 para su envío",
        "Hola equipo, mañana es la reunión",
        "Adjunto el informe del mes",
        "¿Almorzamos el domingo?",
    ]
    etiquetas = [1, 1, 1, 0, 0, 0]
    pipeline = construir_pipeline()
    pipeline.fit(textos, etiquetas)
    modelo = ClasificadorTexto.model_validate(exportar_modelo(pipeline, version="paridad"))

    nuevos = textos + ["Verifique su tarjeta bloqueada", "Informe de la reunión del domingo"]
    for texto in nuevos:
        esperado = pipeline.predict_proba([texto])[0][1]
        assert predecir(modelo, texto).probabilidad == pytest.approx(esperado, abs=1e-9)


# --- Dataset propio ---


def _filas_dataset() -> list[dict[str, str]]:
    with RUTA_DATASET.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.mark.ac("AC-CLF-06")
def test_dataset_balanceado_y_suficiente() -> None:
    filas = _filas_dataset()
    etiquetas = [f["label"] for f in filas]
    assert len(filas) >= 400
    assert set(etiquetas) == {"0", "1"}
    assert abs(etiquetas.count("1") - etiquetas.count("0")) <= len(filas) * 0.1


@pytest.mark.ac("AC-CLF-06")
def test_casos_de_aceptacion_fuera_del_dataset() -> None:
    filas = _filas_dataset()
    asuntos = {limpiar_texto(f["asunto"]).strip() for f in filas}
    cuerpos = [limpiar_texto(f["cuerpo"]) for f in filas]
    for caso in TODOS:
        assert limpiar_texto(caso.asunto).strip() not in asuntos, f"{caso.id}: asunto filtrado"
        cuerpo = limpiar_texto(caso.cuerpo)
        assert not any(cuerpo in c for c in cuerpos), f"{caso.id}: cuerpo filtrado"


@pytest.mark.ac("AC-CLF-06")
def test_generador_reproduce_el_csv_del_repo() -> None:
    from scripts.generar_dataset_texto import generar_filas

    assert generar_filas() == _filas_dataset()
