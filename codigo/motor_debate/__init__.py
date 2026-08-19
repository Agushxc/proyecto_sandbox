# -*- coding: utf-8 -*-
"""Motor de debate deliberativo para 3 IAs.

Sistema de deliberación donde ChatGPT, Claude y OpenCode analizan
un problema como programadores/analistas independientes, proponen
puntos, discuten diferencias y convergen progresivamente hacia una
solución revisada.

Uso:
    from motor_debate import MotorDebate
    from orquestador import Orquestador

    orquestador = Orquestador()
    # ... registrar integraciones ...

    motor = MotorDebate(orquestador)
    debate = motor.crear_debate("Quiero una ventana de Tkinter...")
    resultado = motor.ejecutar_debate_completo()
"""

from .punto_debate import EstadoPunto, PosicionIA, PuntoDebate
from .ronda import RespuestaRonda, RondaResultado, ParserRespuestas
from .contexto import ConstructorContexto
from .finalizacion import EvaluadorFinalizacion, ResultadoFinalizacion
from .motor_debate import MotorDebate
from .persistencia import GuardadorDebate

__all__ = [
    "EstadoPunto",
    "PosicionIA",
    "PuntoDebate",
    "RespuestaRonda",
    "RondaResultado",
    "ParserRespuestas",
    "ConstructorContexto",
    "EvaluadorFinalizacion",
    "ResultadoFinalizacion",
    "MotorDebate",
    "GuardadorDebate",
]
