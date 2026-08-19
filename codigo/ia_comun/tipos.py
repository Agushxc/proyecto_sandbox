# -*- coding: utf-8 -*-
"""Tipos de datos comunes para todas las integraciones de IA."""

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class EstadoIA(Enum):
    """Estados posibles de una integración de IA."""

    DESCONOCIDO = "desconocido"
    LISTO = "listo"
    OCUPADO = "ocupado"
    ERROR = "error"
    DESCONECTADO = "desconectado"


class ModoIA(Enum):
    """Modos de operación de una IA."""

    PLAN = "plan"
    BUILD = "build"
    CHAT = "chat"


@dataclass
class RespuestaIA:
    """Respuesta estandarizada de cualquier IA."""

    texto: str = ""
    exito: bool = True
    error: str = ""
    tokens_input: int = 0
    tokens_output: int = 0
    costo: float = 0.0
    modelo: str = ""
    proveedor: str = ""
    metadata: dict = field(default_factory=dict)

    @property
    def largo(self) -> int:
        return len(self.texto)


@dataclass
class Conversacion:
    """Representa una conversación con una IA.

    Para browser-based (ChatGPT/Claude): una conversación = una pestaña.
    Para OpenCode: una conversación = una session_id.

    El sistema distingue entre pestañas que él creó (controladas)
    y pestañas ajenas del usuario.
    """

    id: str = ""
    proveedor: str = ""
    es_controlada: bool = True
    hwnd: int = 0
    tab_index: int = 0
    tab_title: str = ""
    url: str = ""
    session_id: str = ""
    activa: bool = True
    historial: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.id:
            self.id = f"{self.proveedor}:{uuid.uuid4().hex[:8]}"

    def registrar_mensaje(self, rol: str, texto: str):
        """Registra un mensaje en el historial local."""
        self.historial.append({
            "rol": rol,
            "texto": texto,
        })

    @property
    def cantidad_mensajes(self) -> int:
        return len(self.historial)


@dataclass
class ConfigIA:
    """Configuración base para cualquier integración de IA."""

    nombre: str = ""
    timeout_respuesta: int = 120
    auto_conectar: bool = True
    directorio_trabajo: str = ""
