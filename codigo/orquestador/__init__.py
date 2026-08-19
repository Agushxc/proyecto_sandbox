# -*- coding: utf-8 -*-
"""Orquestador para coordinar las 3 IAs con gestión automática de debates.

El orquestador maneja todo automáticamente:
- Crea conversaciones en las 3 IAs sin intervención del usuario
- Mantiene debates aislados ( Debate A ≠ Debate B )
- Reutiliza conversaciones dentro del mismo debate para múltiples rondas
- El usuario NO necesita manejar pestañas, session_ids, ni URLs

Uso:
    orquestador = Orquestador()
    orquestador.registrar("chatgpt", ChatGPTIntegration())
    orquestador.registrar("claude", ClaudeIntegration())
    orquestador.registrar("opencode", OpenCodeIA())
    orquestador.iniciar_todas()

    debate = orquestador.crear_debate("¿Cuál es la mejor arquitectura?")
    # Internamente crea: conversación ChatGPT + Claude + OpenCode

    orquestador.enviar_a_todas(debate, "Primer prompt")

    # Segunda ronda (reutiliza las mismas conversaciones)
    orquestador.enviar_a_todas(debate, "Segundo prompt")

    # Segundo debate (conversaciones completamente separadas)
    debate2 = orquestador.crear_debate("Otro tema")
    orquestador.enviar_a_todas(debate2, "Prompt del debate 2")
"""

import os
import sys
import uuid
from dataclasses import dataclass, field
from typing import Optional, Dict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ia_comun.interfaz_ia import InterfazIA
from ia_comun.tipos import RespuestaIA, EstadoIA, Conversacion


@dataclass
class Debate:
    """Representa un debate con conversaciones en las 3 IAs."""

    id: str = ""
    prompt_inicial: str = ""
    conversaciones: Dict[str, Conversacion] = field(default_factory=dict)
    historial_rondas: list = field(default_factory=list)
    activo: bool = True

    def __post_init__(self):
        if not self.id:
            self.id = f"debate:{uuid.uuid4().hex[:8]}"


class Orquestador:
    """Coordina múltiples integraciones de IA con gestión automática de debates.

    El usuario solo necesita:
    1. Registrar las integraciones
    2. Llamar crear_debate(prompt)
    3. Llamar enviar_a_todas(debate, prompt) para cada ronda

    Todo lo demás (pestañas, session_ids, URLs) se maneja internamente.
    """

    def __init__(self):
        self._integraciones: Dict[str, InterfazIA] = {}
        self._debates: Dict[str, Debate] = {}

    def registrar(self, nombre: str, integracion: InterfazIA):
        """Registra una integración de IA."""
        self._integraciones[nombre] = integracion

    def obtener(self, nombre: str) -> Optional[InterfazIA]:
        """Obtiene una integración por nombre."""
        return self._integraciones.get(nombre)

    def iniciar_todas(self) -> Dict[str, bool]:
        """Inicializa todas las integraciones registradas."""
        resultados = {}
        for nombre, integracion in self._integraciones.items():
            try:
                resultados[nombre] = integracion.iniciar()
            except Exception:
                resultados[nombre] = False
        return resultados

    def iniciar(self, nombre: str) -> bool:
        """Inicializa una integración específica."""
        integ = self._integraciones.get(nombre)
        if integ is None:
            return False
        return integ.iniciar()

    def crear_debate(self, prompt_inicial: str = "") -> Optional[Debate]:
        """Crea un nuevo debate automáticamente en las 3 IAs.

        Para cada integración registrada:
        - ChatGPT: crea pestaña + conversación
        - Claude: crea pestaña + conversación
        - OpenCode: crea sesión

        El usuario NO necesita intervention manual.

        Args:
            prompt_inicial: Primer prompt del debate (opcional).

        Returns:
            Debate con las 3 conversaciones creadas, o None si falló.
        """
        debate = Debate(prompt_inicial=prompt_inicial)

        for nombre, integracion in self._integraciones.items():
            if not integracion.iniciar():
                continue

            conv = integracion.nueva_conversacion()
            if conv is not None:
                debate.conversaciones[nombre] = conv

        if not debate.conversaciones:
            return None

        self._debates[debate.id] = debate

        if prompt_inicial:
            self.enviar_a_todas(debate, prompt_inicial)

        return debate

    def enviar(
        self, nombre: str, prompt: str, debate: Optional[Debate] = None, **kwargs
    ) -> RespuestaIA:
        """Envía un prompt a una integración específica.

        Si se proporciona debate, usa la conversación de ese debate.
        Si no, usa la primera conversación activa de la integración.
        """
        integracion = self._integraciones.get(nombre)
        if integracion is None:
            return RespuestaIA(
                exito=False,
                error=f"Integración '{nombre}' no registrada.",
            )

        conversacion = None
        if debate:
            conversacion = debate.conversaciones.get(nombre)

        return integracion.enviar_prompt(prompt, conversacion=conversacion, **kwargs)

    def enviar_a_todas(self, debate: Debate, prompt: str) -> Dict[str, RespuestaIA]:
        """Envía un prompt a todas las integraciones de un debate.

        Args:
            debate: El debate con las conversaciones.
            prompt: Texto a enviar.

        Returns:
            Dict con nombre -> RespuestaIA.
        """
        resultados = {}
        for nombre, integracion in self._integraciones.items():
            if nombre not in debate.conversaciones:
                resultados[nombre] = RespuestaIA(
                    exito=False,
                    error=f"No hay conversación para '{nombre}' en este debate.",
                )
                continue

            conversacion = debate.conversaciones[nombre]
            resp = integracion.enviar_prompt(prompt, conversacion=conversacion)
            resultados[nombre] = resp

        debate.historial_rondas.append({
            "prompt": prompt,
            "resultados": {k: v.texto for k, v in resultados.items()},
        })

        return resultados

    def obtener_debate(self, debate_id: str) -> Optional[Debate]:
        """Obtiene un debate por ID."""
        return self._debates.get(debate_id)

    def listar_debates(self) -> list[Debate]:
        """Lista todos los debates."""
        return list(self._debates.values())

    def detener_todas(self):
        """Detiene todas las integraciones."""
        for integracion in self._integraciones.values():
            try:
                integracion.detener()
            except Exception:
                pass

    def estados(self) -> Dict[str, EstadoIA]:
        """Retorna el estado de todas las integraciones."""
        return {
            nombre: integ.obtener_estado()
            for nombre, integ in self._integraciones.items()
        }

    @property
    def integraciones_disponibles(self) -> list[str]:
        """Lista los nombres de las integraciones registradas."""
        return list(self._integraciones.keys())
