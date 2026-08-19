# -*- coding: utf-8 -*-
"""Evaluador de condiciones de finalización del debate.

Determina cuándo un debate puede terminar de forma legítima,
sin fingir consenso cuando no lo hay.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from .punto_debate import EstadoPunto, PuntoDebate
from .ronda import RondaResultado, RespuestaRonda


class MotivoFin(Enum):
    """Razón por la cual el debate finaliza."""

    CONSENSO_TOTAL = "consensus_total"
    PUNTOS_RESUELTOS = "points_resolved"
    SENAL_IA = "ai_signal"
    SIN_PROGRESO = "no_progress"
    LIMITE_RONDAS = "round_limit"
    LIMITE_PUNTOS = "point_limit"


@dataclass
class ResultadoFinalizacion:
    """Resultado de la evaluación de finalización."""

    debe_terminar: bool = False
    motivo: MotivoFin = MotivoFin.SENAL_IA
    razon: str = ""
    puntos_resueltos: int = 0
    puntos_pendientes: int = 0
    puntos_totales: int = 0

    def __str__(self) -> str:
        estado = "TERMINAR" if self.debe_terminar else "CONTINUAR"
        return (
            f"[{estado}] Motivo: {self.motivo.value}. "
            f"Razón: {self.razon}. "
            f"Puntos: {self.puntos_resueltos}/{self.puntos_totales} resueltos, "
            f"{self.puntos_pendientes} pendientes."
        )


class EvaluadorFinalizacion:
    """Evalúa si el debate debe continuar o finalizar.

    Criterios de finalización (en orden de prioridad):
    1. Todos los puntos están resueltos (consenso total).
    2. Una IA señala que no hay nada nuevo que agregar.
    3. No hubo progreso en la última ronda (mismos puntos, mismas posiciones).
    4. Se alcanzó el límite máximo de rondas.
    """

    def __init__(
        self,
        max_rondas: int = 15,
        max_rondas_sin_progreso: int = 3,
    ):
        self._max_rondas = max_rondas
        self._max_rondas_sin_progreso = max_rondas_sin_progreso
        self._historial_progreso: list[int] = []

    def evaluar(
        self,
        puntos: list[PuntoDebate],
        num_ronda: int,
        ronda_resultado: Optional[RondaResultado] = None,
    ) -> ResultadoFinalizacion:
        """Evalúa si el debate debe terminar.

        Args:
            puntos: Todos los puntos del debate.
            num_ronda: Número de la ronda actual.
            ronda_resultado: Resultado de la ronda más reciente (si existe).

        Returns:
            ResultadoFinalizacion con la evaluación.
        """
        total = len(puntos)
        resueltos = sum(
            1 for p in puntos
            if p.estado in (EstadoPunto.ACEPTADO, EstadoPunto.RECHAZADO)
        )
        pendientes = total - resueltos

        if total > 0 and resueltos == total:
            return ResultadoFinalizacion(
                debe_terminar=True,
                motivo=MotivoFin.CONSENSO_TOTAL,
                razon="Todos los puntos del debate están resueltos.",
                puntos_resueltos=resueltos,
                puntos_pendientes=pendientes,
                puntos_totales=total,
            )

        if ronda_resultado:
            senales = ronda_resultado.ias_que_senalan_fin
            if len(senales) >= 2:
                return ResultadoFinalizacion(
                    debe_terminar=True,
                    motivo=MotivoFin.SENAL_IA,
                    razon=(
                        f"Dos o más IAs señalan que el debate puede finalizar: "
                        f"{', '.join(senales)}."
                    ),
                    puntos_resueltos=resueltos,
                    puntos_pendientes=pendientes,
                    puntos_totales=total,
                )

        if ronda_resultado:
            nuevos = len(ronda_resultado.nuevos_puntos)
            cambios_posicion = self._contar_cambios_posicion(
                puntos, ronda_resultado
            )
            total_progreso = nuevos + cambios_posicion
            self._historial_progreso.append(total_progreso)
        else:
            self._historial_progreso.append(0)

        if len(self._historial_progreso) >= self._max_rondas_sin_progreso:
            recientes = self._historial_progreso[-self._max_rondas_sin_progreso :]
            if all(n == 0 for n in recientes):
                return ResultadoFinalizacion(
                    debe_terminar=True,
                    motivo=MotivoFin.SIN_PROGRESO,
                    razon=(
                        f"No se introdujeron nuevos puntos en las últimas "
                        f"{self._max_rondas_sin_progreso} rondas. "
                        f"El debate no está avanzando."
                    ),
                    puntos_resueltos=resueltos,
                    puntos_pendientes=pendientes,
                    puntos_totales=total,
                )

        if num_ronda >= self._max_rondas:
            return ResultadoFinalizacion(
                debe_terminar=True,
                motivo=MotivoFin.LIMITE_RONDAS,
                razon=(
                    f"Se alcanzó el límite de {self._max_rondas} rondas "
                    f"con {pendientes} puntos pendientes."
                ),
                puntos_resueltos=resueltos,
                puntos_pendientes=pendientes,
                puntos_totales=total,
            )

        return ResultadoFinalizacion(
            debe_terminar=False,
            motivo=MotivoFin.PUNTOS_RESUELTOS,
            razon="Hay puntos pendientes de resolver. El debate continúa.",
            puntos_resueltos=resueltos,
            puntos_pendientes=pendientes,
            puntos_totales=total,
        )

    def _contar_cambios_posicion(
        self,
        puntos: list[PuntoDebate],
        ronda_resultado: RondaResultado,
    ) -> int:
        """Cuenta cuántas posiciones cambiaron en esta ronda."""
        cambios = 0
        for ia, resp in ronda_resultado.respuestas.items():
            if not resp.exito:
                continue
            for pos in resp.parsed_positions:
                if pos.posicion not in ("acepta", "rechaza", "modifica"):
                    continue
                for punto in puntos:
                    if ia in punto.posiciones:
                        pos_anterior = punto.posiciones[ia].posicion
                        if pos_anterior != pos.posicion:
                            cambios += 1
                            break
        return cambios

    def reiniciar(self):
        """Reinicia el historial de progreso para un nuevo debate."""
        self._historial_progreso.clear()
