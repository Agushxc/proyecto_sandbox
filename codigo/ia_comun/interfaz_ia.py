# -*- coding: utf-8 -*-
"""Interfaz abstracta para todas las integraciones de IA.

Cualquier integración (ChatGPT, Claude, OpenCode) debe implementar
estos métodos para que el orquestador pueda usarlas de forma uniforme.
"""

from abc import ABC, abstractmethod
from typing import Optional

from .tipos import RespuestaIA, EstadoIA, ConfigIA, Conversacion


class InterfazIA(ABC):
    """Interfaz base que toda integración de IA debe implementar."""

    def __init__(self, config: ConfigIA):
        self.config = config

    @abstractmethod
    def nueva_conversacion(self) -> Optional[Conversacion]:
        """Crea una nueva conversación de forma automática.

        Para browser-based: crea pestaña (Ctrl+T), navega a URL raíz,
        espera que esté lista, y retorna la Conversacion.
        Para OpenCode: crea una sesión vía API.

        Returns:
            Conversacion con los datos internos, o None si falló.
        """
        ...

    @abstractmethod
    def listar_conversaciones(self) -> list[Conversacion]:
        """Retorna las conversaciones controladas por esta integración."""
        ...

    @abstractmethod
    def enviar_prompt(
        self, prompt: str, conversacion: Optional[Conversacion] = None, **kwargs
    ) -> RespuestaIA:
        """Envía un prompt a una conversación específica.

        Si conversacion es None, usa la primera conversación activa.

        Args:
            prompt: Texto del prompt.
            conversacion: La conversación destino. Si es None, usa la primera activa.
            **kwargs: Parámetros adicionales específicos de cada implementación.

        Returns:
            RespuestaIA con el resultado.
        """
        ...

    @abstractmethod
    def obtener_estado(self) -> EstadoIA:
        """Retorna el estado actual de la integración."""
        ...

    @abstractmethod
    def iniciar(self) -> bool:
        """Inicializa la integración (detectar Chrome, conectar API, etc).

        Returns:
            True si se inicializó correctamente.
        """
        ...

    @abstractmethod
    def detener(self):
        """Detiene la integración y libera recursos."""
        ...

    @property
    @abstractmethod
    def nombre(self) -> str:
        """Nombre de la integración (ej: 'chatgpt', 'claude', 'opencode')."""
        ...

    @property
    @abstractmethod
    def requiere_navegador(self) -> bool:
        """True si la integración necesita navegador web."""
        ...

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} nombre={self.nombre}>"
