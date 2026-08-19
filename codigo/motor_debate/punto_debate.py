# -*- coding: utf-8 -*-
"""Modelos de datos para puntos de debate.

Un PuntoDebate representa una idea, decision o aspecto concreto
del problema que esta siendo discutido. Cada IA puede tener una
posicion diferente sobre cada punto (aceptar, rechazar, proponer
modificacion, o no haberlo considerado aun).

El sistema NO reduce el debate a votaciones. Un punto con 2 IAs
a favor y 1 en contra no se descarta: se analiza el argumento
de la IA disidente.
"""

import uuid
from dataclasses import dataclass, field
from enum import Enum


class EstadoPunto(Enum):
    """Estado de un punto de debate a lo largo de las rondas."""

    NUEVO = "nuevo"
    EN_DISCUSION = "en_discusion"
    ACEPTADO = "aceptado"
    RECHAZADO = "rechazado"
    MODIFICADO = "modificado"
    PENDIENTE = "pendiente"


@dataclass
class PosicionIA:
    """Posicion de una IA sobre un punto concreto.

    Registra no solo que piensa la IA, sino su razonamiento
    y como evoluciona su posicion a lo largo de las rondas.
    """

    ia: str
    posicion: str = ""
    titulo: str = ""
    texto_completo: str = ""
    ronda: int = 0
    punto_referencia: str = ""
    accepta_puntos: list = field(default_factory=list)
    rechaza_puntos: list = field(default_factory=list)

    def __post_init__(self):
        if not self.posicion:
            self.posicion = "indefinido"


@dataclass
class PuntoDebate:
    """Un punto concreto siendo discutido en el debate.

    Cada punto tiene:
    - Un identificador unico
    - Un titulo breve
    - Una descripcion detallada
    - Quien lo propuso originalmente
    - Todas las posiciones de las IAs sobre el
    - Su estado actual (que se actualiza con cada ronda)
    """

    id: str = ""
    titulo: str = ""
    descripcion: str = ""
    propuesto_por: str = ""
    estado: EstadoPunto = EstadoPunto.NUEVO
    posiciones: dict = field(default_factory=dict)
    ronda_creacion: int = 0
    tags: list = field(default_factory=list)

    def __post_init__(self):
        if not self.id:
            self.id = f"punto:{uuid.uuid4().hex[:8]}"

    @property
    def num_posiciones(self) -> int:
        return len(self.posiciones)

    @property
    def aceptado_por(self) -> list[str]:
        return [
            ia for ia, pos in self.posiciones.items()
            if pos.posicion in ("acepta", "nuevo")
        ]

    @property
    def rechazado_por(self) -> list[str]:
        return [
            ia for ia, pos in self.posiciones.items()
            if pos.posicion == "rechaza"
        ]

    @property
    def en_discusion_por(self) -> list[str]:
        return [
            ia for ia, pos in self.posiciones.items()
            if pos.posicion == "modifica"
        ]

    @property
    def es_consenso(self) -> bool:
        if len(self.posiciones) < 2:
            return False
        return not any(p.posicion == "rechaza" for p in self.posiciones.values())

    @property
    def todos_rechazan(self) -> bool:
        return (
            len(self.posiciones) > 0
            and all(p.posicion == "rechaza" for p in self.posiciones.values())
        )

    def actualizar_estado(self):
        """Recalcula el estado basado en las posiciones actuales."""
        if not self.posiciones:
            self.estado = EstadoPunto.NUEVO
            return

        total = len(self.posiciones)
        unica_ia = total == 1

        if unica_ia:
            pos_unicas = set(p.posicion for p in self.posiciones.values())
            if pos_unicas == {"nuevo"}:
                self.estado = EstadoPunto.NUEVO
                return

        aceptos = len(self.aceptado_por)
        rechazos = len(self.rechazado_por)
        modificaciones = len(self.en_discusion_por)

        if aceptos == total:
            self.estado = EstadoPunto.ACEPTADO
        elif rechazos == total:
            self.estado = EstadoPunto.RECHAZADO
        elif modificaciones > 0:
            self.estado = EstadoPunto.MODIFICADO
        elif rechazos > 0:
            self.estado = EstadoPunto.EN_DISCUSION
        elif aceptos > 0:
            self.estado = EstadoPunto.EN_DISCUSION
        else:
            self.estado = EstadoPunto.EN_DISCUSION

    def agregar_posicion(self, posicion: PosicionIA):
        """Agrega o actualiza la posicion de una IA sobre este punto."""
        self.posiciones[posicion.ia] = posicion
        self.actualizar_estado()

    def a_dict(self) -> dict:
        """Serializa el punto a diccionario."""
        return {
            "id": self.id,
            "titulo": self.titulo,
            "descripcion": self.descripcion,
            "propuesto_por": self.propuesto_por,
            "estado": self.estado.value,
            "ronda_creacion": self.ronda_creacion,
            "tags": self.tags,
            "posiciones": {
                ia: {
                    "ia": pos.ia,
                    "posicion": pos.posicion,
                    "titulo": pos.titulo,
                    "texto_completo": pos.texto_completo,
                    "ronda": pos.ronda,
                    "punto_referencia": pos.punto_referencia,
                    "accepta_puntos": pos.accepta_puntos,
                    "rechaza_puntos": pos.rechaza_puntos,
                }
                for ia, pos in self.posiciones.items()
            },
        }

    @classmethod
    def desde_dict(cls, data: dict) -> "PuntoDebate":
        """Deserializa un punto desde un diccionario."""
        posiciones = {}
        for ia, pos_data in data.get("posiciones", {}).items():
            posiciones[ia] = PosicionIA(
                ia=pos_data.get("ia", ia),
                posicion=pos_data.get("posicion", "indefinido"),
                titulo=pos_data.get("titulo", ""),
                texto_completo=pos_data.get("texto_completo", ""),
                ronda=pos_data.get("ronda", 0),
                punto_referencia=pos_data.get("punto_referencia", ""),
                accepta_puntos=pos_data.get("accepta_puntos", []),
                rechaza_puntos=pos_data.get("rechaza_puntos", []),
            )

        punto = cls(
            id=data.get("id", ""),
            titulo=data.get("titulo", ""),
            descripcion=data.get("descripcion", ""),
            propuesto_por=data.get("propuesto_por", ""),
            ronda_creacion=data.get("ronda_creacion", 0),
            tags=data.get("tags", []),
        )
        punto.posiciones = posiciones
        estado_str = data.get("estado", "nuevo")
        try:
            punto.estado = EstadoPunto(estado_str)
        except ValueError:
            punto.estado = EstadoPunto.NUEVO

        return punto
