# -*- coding: utf-8 -*-
"""Tests para las correcciones del bloqueo de Ronda 2."""
import time
from unittest.mock import MagicMock, patch

import pytest


class TestConstruirHistorialPosiciones:
    """Tests para _construir_historial_posiciones."""

    def _make_motor(self):
        from motor_debate.motor_debate import MotorDebate
        mock_orq = MagicMock()
        mock_orq.integraciones_disponibles = ["chatgpt", "claude"]
        return MotorDebate(orquestador=mock_orq)

    def _make_estado(self, rondas, puntos):
        from motor_debate.motor_debate import DebateEstado
        estado = DebateEstado()
        estado.rondas = rondas
        estado.puntos = puntos
        return estado

    def test_historial_vacio(self):
        motor = self._make_motor()
        estado = self._make_estado(rondas=[], puntos=[])
        result = motor._construir_historial_posiciones(estado)
        assert result == {}

    def test_una_ronda_un_punto(self):
        motor = self._make_motor()
        rondas = [
            {"ronda": 1, "ia": "chatgpt", "posiciones": [
                {"titulo": "Arquitectura", "posicion": "acepta"}
            ]}
        ]
        puntos = [{"id": "p1", "titulo": "Arquitectura"}]
        estado = self._make_estado(rondas, puntos)
        result = motor._construir_historial_posiciones(estado)
        assert "p1" in result
        assert len(result["p1"]) == 1
        assert result["p1"][0]["ia"] == "chatgpt"
        assert result["p1"][0]["ronda"] == 1
        assert result["p1"][0]["posicion"] == "acepta"

    def test_dos_rondas_dos_puntos(self):
        motor = self._make_motor()
        rondas = [
            {"ronda": 1, "ia": "chatgpt", "posiciones": [
                {"titulo": "A", "posicion": "acepta"},
                {"titulo": "B", "posicion": "rechaza"},
            ]},
            {"ronda": 2, "ia": "claude", "posiciones": [
                {"titulo": "A", "posicion": "modifica"},
                {"titulo": "B", "posicion": "acepta"},
            ]},
        ]
        puntos = [
            {"id": "pa", "titulo": "A"},
            {"id": "pb", "titulo": "B"},
        ]
        estado = self._make_estado(rondas, puntos)
        result = motor._construir_historial_posiciones(estado)
        assert len(result["pa"]) == 2
        assert result["pa"][0]["ia"] == "chatgpt"
        assert result["pa"][1]["ia"] == "claude"
        assert len(result["pb"]) == 2

    def test_titulo_no_mapeado_se_omite(self):
        motor = self._make_motor()
        rondas = [
            {"ronda": 1, "ia": "chatgpt", "posiciones": [
                {"titulo": "Desconocido", "posicion": "acepta"}
            ]}
        ]
        puntos = [{"id": "p1", "titulo": "Otro"}]
        estado = self._make_estado(rondas, puntos)
        result = motor._construir_historial_posiciones(estado)
        assert result == {}


class TestPestanasDeConTimeout:
    """Tests para _pestanas_de_con_timeout."""

    @patch("chatgpt_integration.win32gui")
    def test_handle_invalid_lanza_runtime_error(self, mock_win32gui):
        mock_win32gui.IsWindow.return_value = False
        from chatgpt_integration import _pestanas_de_con_timeout
        mock_chatgpt = MagicMock()
        with pytest.raises(RuntimeError, match="ya no es válido"):
            _pestanas_de_con_timeout(mock_chatgpt, MagicMock(), 999999, timeout_seg=1)

    @patch("chatgpt_integration.win32gui")
    def test_timeout_cuando_pestanas_de_bloquea(self, mock_win32gui):
        mock_win32gui.IsWindow.return_value = True

        def bloquear_infinitamente(win):
            time.sleep(10)

        mock_chatgpt = MagicMock()
        mock_chatgpt.pestanas_de = bloquear_infinitamente
        from chatgpt_integration import _pestanas_de_con_timeout
        with pytest.raises(TimeoutError, match="bloqueó"):
            _pestanas_de_con_timeout(mock_chatgpt, MagicMock(), 12345, timeout_seg=1)

    @patch("chatgpt_integration.win32gui")
    def test_exito_devuelve_resultado(self, mock_win32gui):
        mock_win32gui.IsWindow.return_value = True
        mock_chatgpt = MagicMock()
        mock_chatgpt.pestanas_de.return_value = ["tab1", "tab2"]
        from chatgpt_integration import _pestanas_de_con_timeout
        result = _pestanas_de_con_timeout(mock_chatgpt, MagicMock(), 12345, timeout_seg=5)
        assert result == ["tab1", "tab2"]


class TestEnfocarConTimeout:
    """Tests para _enfocar_con_timeout."""

    def test_timeout_cuando_enfocar_bloquea(self):
        def bloquear(hwnd):
            time.sleep(10)

        mock_chatgpt = MagicMock()
        mock_chatgpt.enfocar = bloquear
        from chatgpt_integration import _enfocar_con_timeout
        with pytest.raises(TimeoutError, match="enfocar.*bloqueó"):
            _enfocar_con_timeout(mock_chatgpt, 12345, timeout_seg=1)

    def test_exito_devuelve_resultado(self):
        mock_chatgpt = MagicMock()
        mock_chatgpt.enfocar.return_value = True
        from chatgpt_integration import _enfocar_con_timeout
        result = _enfocar_con_timeout(mock_chatgpt, 12345, timeout_seg=5)
        assert result is True


class TestAbrirEnChatgptConTimeout:
    """Tests para _abrir_en_chatgpt_con_timeout."""

    def test_timeout_cuando_abrir_bloquea(self):
        def bloquear(hwnd, url):
            time.sleep(10)

        mock_chatgpt = MagicMock()
        mock_chatgpt.abrir_en_chatgpt = bloquear
        from chatgpt_integration import _abrir_en_chatgpt_con_timeout
        with pytest.raises(TimeoutError, match="abrir_en_chatgpt.*bloqueó"):
            _abrir_en_chatgpt_con_timeout(mock_chatgpt, 12345, "https://chatgpt.com/c/test", timeout_seg=1)

    def test_exito_devuelve_resultado(self):
        mock_chatgpt = MagicMock()
        mock_chatgpt.abrir_en_chatgpt.return_value = True
        from chatgpt_integration import _abrir_en_chatgpt_con_timeout
        result = _abrir_en_chatgpt_con_timeout(mock_chatgpt, 12345, "https://chatgpt.com/c/test", timeout_seg=5)
        assert result is True
