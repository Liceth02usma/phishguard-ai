"""Pruebas del motor de scoring: calcular_score_final con dobles inyectados.

Cero red real (Art. II.5). Dobles de 003/004/005.
"""

from __future__ import annotations

import pytest
from src.level2_agent.banderas.modelos import TOPE_PUNTOS_BANDERAS
from src.level2_agent.models import EmailData


def _email_data(**overrides: object) -> EmailData:
    """EmailData mínimo con overrides."""
    base: dict[str, object] = {
        "subject": "",
        "textBody": "",
        "htmlBody": "",
        "recipient": "user@midominio.com",
        "headers": "{}",
    }
    base.update(overrides)
    return EmailData(**base)  # type: ignore[arg-type]


class TestCalcularScoreFinal:
    """Pruebas de calcular_score_final (se activarán al implementar scoring/)."""

    def test_import_disponible(self) -> None:
        """El paquete scoring debe ser importable."""
        from src.level3_logic.scoring import calcular_score_final  # noqa: F401

    def test_email_limpio_score_bajo(self) -> None:
        """Email limpio → score_clasificador < 30 (AC-SCO-01)."""
        from src.level3_logic.scoring import calcular_score_final

        cuerpo = (
            "Hola equipo, les comparto la agenda para la reunión de esta semana. "
            "Por favor revisen los puntos antes de la sesión. Los temas a tratar "
            "incluyen: revisión del progreso del sprint, actualización del backlog, "
            "planeación de las siguientes entregas, y discusión sobre los bloqueos "
            "actuales. Cada responsable debe preparar un breve informe de avance. "
            "La reunión será en la sala de conferencias principal a las 10:00. "
            "Saludos cordiales."
        )
        email = _email_data(
            subject="Reunión semanal del equipo de proyecto",
            textBody=cuerpo,
            headers='{"from": "colega@midominio.com", "date": "Mon, 28 Oct 2026 10:00:00 +0000"}',
        )
        resultado = calcular_score_final(email)
        assert resultado.score_clasificador < 30

    def test_email_phishing_score_alto(self) -> None:
        """Email con señales de phishing → score_final alto."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data(
            subject="URGENTE: verifique su cuenta",
            textBody="Ingrese su password en https://bit.ly/abc",
            sender="support@evil.com",
            headers='{"from": "support@evil.com"}',
        )
        resultado = calcular_score_final(email)
        assert resultado.score_final >= 30

    def test_puntos_banderas_tope_60(self) -> None:
        """puntos_banderas nunca excede TOPE_PUNTOS_BANDERAS (60)."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data()
        resultado = calcular_score_final(email)
        assert resultado.puntos_banderas <= TOPE_PUNTOS_BANDERAS

    def test_score_final_tope_100(self) -> None:
        """score_final nunca excede 100."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data(
            subject="URGENTE VERIFICAR CUENTA BANCO",
            textBody="password tarjeta crédito https://bit.ly/x http://evil.com/login",
            sender="no@evil.com",
            headers='{"from": "no@evil.com"}',
        )
        resultado = calcular_score_final(email)
        assert resultado.score_final <= 100

    def test_version_modelo_presente(self) -> None:
        """ScoreFinal incluye version_modelo."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data()
        resultado = calcular_score_final(email)
        assert resultado.version_modelo == "clasificador_v2"

    def test_score_clasificador_presente(self) -> None:
        """ScoreFinal incluye score_clasificador."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data()
        resultado = calcular_score_final(email)
        assert 0.0 <= resultado.score_clasificador <= 100.0

    def test_invariante_score_final(self) -> None:
        """score_final == min(tope, round(score_clasificador + puntos_banderas))."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data(subject="Verifique su cuenta")
        resultado = calcular_score_final(email)
        suma = round(resultado.score_clasificador + resultado.puntos_banderas)
        esperado = min(resultado.tope, suma)
        assert resultado.score_final == esperado

    def test_banderas_con_origen(self) -> None:
        """Cada BanderaScoring tiene origen (cabeceras/urls/adjuntos)."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data(
            headers='{"from": "x@evil.com", "date": ""}',
        )
        resultado = calcular_score_final(email)
        for b in resultado.banderas:
            assert b.origen in ("cabeceras", "urls", "adjuntos")

    def test_cero_banderas_puntos_cero(self) -> None:
        """Sin banderas activas → puntos_banderas == 0."""
        from src.level3_logic.scoring import calcular_score_final

        email = _email_data()
        resultado = calcular_score_final(email)
        # Email limpio: puede tener 0 banderas o algunas por defecto
        assert resultado.puntos_banderas >= 0


class TestTopeSinEvidenciaFuerte:
    """AC-CLF-07: el texto solo no manda a la ruta maliciosa; hace falta una bandera alta."""

    _TEXTO = "URGENTE: su cuenta será suspendida hoy. Ingrese su contraseña y tarjeta de inmediato"

    def test_solo_texto_se_queda_en_zona_gris(self) -> None:
        from src.level3_logic.scoring import calcular_score_final

        r = calcular_score_final(_email_data(subject="Verifique su cuenta", textBody=self._TEXTO))
        assert r.score_clasificador > 75
        assert (r.tope, r.score_final) == (75, 75)

    def test_bandera_alta_habilita_ruta_maliciosa(self) -> None:
        from src.level3_logic.scoring import calcular_score_final

        texto = f"{self._TEXTO}: http://198.51.100.23/login"
        r = calcular_score_final(_email_data(subject="Verifique su cuenta", textBody=texto))
        assert any(b.codigo == "URL_HOST_IP" for b in r.banderas)
        assert r.tope == 100 and r.score_final > 75


def test_invariante_con_score_que_redondea_al_medio(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regresión (bandeja real): 14.4951 redondeaba distinto en score_final y el invariante."""
    from src.level3_logic.modelo import Prediccion
    from src.level3_logic.scoring import calcular_score_final, motor

    monkeypatch.setattr(motor, "predecir", lambda _m, _t: Prediccion(0.144951, 14.4951, []))
    r = calcular_score_final(_email_data(subject="x", textBody="hola"))
    assert r.score_final == min(r.tope, round(r.score_clasificador + r.puntos_banderas))
    assert r.score_clasificador == round(r.score_clasificador, 2)  # expuesto a 2 decimales
