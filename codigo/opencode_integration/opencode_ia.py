# -*- coding: utf-8 -*-
"""Wrapper de OpenCode que implementa la interfaz común de IA.

Adapta el OpenCodeController existente para que se pueda usar
con la misma interfaz que ChatGPT y Claude, incluyendo
gestión automática de conversaciones (sesiones).

Uso:
    oc = OpenCodeIA()
    oc.iniciar()
    conv = oc.nueva_conversacion()
    respuesta = oc.enviar_prompt("Analizá la arquitectura", conversacion=conv)
"""

import os
import sys
from dataclasses import dataclass
from typing import Optional

from ia_comun.interfaz_ia import InterfazIA
from ia_comun.tipos import RespuestaIA, EstadoIA, ConfigIA, Conversacion

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from opencode_integration import OpenCodeController
from opencode_integration.session_manager import SesionInfo
from opencode_integration.prompt_handler import RespuestaPrompt


@dataclass
class OpenCodeConfig(ConfigIA):
    """Configuración específica de OpenCode."""

    puerto_api: int = 4097
    host_api: str = "127.0.0.1"
    auto_iniciar_servidor: bool = True
    log_nivel: int = 30


class OpenCodeIA(InterfazIA):
    """Integración de OpenCode con interfaz uniforme de IA.

    Gestiona automáticamente múltiples sesiones.
    Cada nueva conversación crea una sesión vía API.

    Uso:
        oc = OpenCodeIA()
        oc.iniciar()
        conv = oc.nueva_conversacion()
        respuesta = oc.enviar_prompt("Explicá este código", conversacion=conv)
    """

    def __init__(self, config: Optional[OpenCodeConfig] = None, directorio: str = ""):
        config = config or OpenCodeConfig(nombre="opencode")
        super().__init__(config)
        self._directorio = directorio or config.directorio_trabajo or os.getcwd()
        self._controller: Optional[OpenCodeController] = None
        self._estado = EstadoIA.DESCONOCIDO
        self._conversaciones: dict[str, Conversacion] = {}

    @property
    def nombre(self) -> str:
        return "opencode"

    @property
    def requiere_navegador(self) -> bool:
        return False

    @property
    def controller(self) -> Optional[OpenCodeController]:
        return self._controller

    def iniciar(self) -> bool:
        """Inicia el servidor de OpenCode y verifica conexión."""
        config: OpenCodeConfig = self.config
        self._controller = OpenCodeController(
            directorio=self._directorio,
            puerto=config.puerto_api,
            auto_iniciar=config.auto_iniciar_servidor,
            log_nivel=config.log_nivel,
        )

        ok = self._controller.iniciar()
        if ok:
            self._estado = EstadoIA.LISTO
        else:
            self._estado = EstadoIA.ERROR
        return ok

    def nueva_conversacion(self) -> Optional[Conversacion]:
        """Crea una nueva sesión de OpenCode."""
        if self._controller is None:
            return None

        sesion = self._controller.crear_sesion()
        if sesion is None:
            return None

        conv = Conversacion(
            id=f"opencode:{sesion.id}",
            proveedor="opencode",
            session_id=sesion.id,
            metadata={
                "titulo": sesion.titulo,
                "agente": sesion.agente,
            },
        )

        self._conversaciones[conv.id] = conv
        return conv

    def listar_conversaciones(self) -> list[Conversacion]:
        """Retorna las sesiones controladas."""
        return [c for c in self._conversaciones.values() if c.activa]

    def enviar_prompt(
        self, prompt: str, conversacion: Optional[Conversacion] = None, **kwargs
    ) -> RespuestaIA:
        """Envía un prompt a una sesión de OpenCode.

        Args:
            prompt: Texto del prompt.
            conversacion: La conversación destino.
            **kwargs:
                agente: Agente a usar (str, opcional).
                modelo: Modelo a usar (str, opcional).
                timeout: Timeout en segundos (int, opcional).
        """
        if self._controller is None:
            return RespuestaIA(
                exito=False,
                error="OpenCode no está inicializado. Llamá a iniciar() primero.",
                proveedor="opencode",
            )

        if conversacion is None:
            activas = self.listar_conversaciones()
            if not activas:
                return RespuestaIA(
                    exito=False,
                    error="No hay conversaciones disponibles. Llamá a nueva_conversacion() primero.",
                    proveedor="opencode",
                )
            conversacion = activas[0]

        agente = kwargs.get("agente")
        modelo = kwargs.get("modelo")
        timeout = kwargs.get("timeout", 0)

        try:
            resultado: RespuestaPrompt = self._controller.enviar_prompt(
                session_id=conversacion.session_id,
                prompt=prompt,
                agente=agente,
                modelo=modelo,
                timeout=timeout,
            )

            conversacion.registrar_mensaje("usuario", prompt)
            if resultado.texto:
                conversacion.registrar_mensaje("asistente", resultado.texto)

            return RespuestaIA(
                texto=resultado.texto,
                exito=resultado.exito,
                error=resultado.error,
                tokens_input=resultado.tokens_input,
                tokens_output=resultado.tokens_output,
                costo=resultado.costo,
                proveedor="opencode",
                modelo=resultado.agente or "default",
                metadata={
                    "conversacion_id": conversacion.id,
                    "session_id": resultado.session_id,
                    "razon_fin": resultado.razon_fin,
                    "origen": resultado.origen,
                },
            )

        except Exception as e:
            return RespuestaIA(
                exito=False,
                error=f"Error al enviar prompt: {e}",
                proveedor="opencode",
            )

    def pasar_a_plan(self, session_id: str) -> bool:
        if self._controller is None:
            return False
        return self._controller.pasar_a_plan(session_id)

    def pasar_a_build(self, session_id: str) -> bool:
        if self._controller is None:
            return False
        return self._controller.pasar_a_build(session_id)

    def cambiar_agente(self, session_id: str, agente: str) -> bool:
        if self._controller is None:
            return False
        return self._controller.cambiar_agente(session_id, agente)

    def eliminar_sesion(self, session_id: str) -> bool:
        if self._controller is None:
            return False
        return self._controller.eliminar_sesion(session_id)

    def obtener_estado(self) -> EstadoIA:
        return self._estado

    def detener(self):
        if self._controller is not None:
            self._controller.detener()
            self._controller = None
        self._estado = EstadoIA.DESCONOCIDO
