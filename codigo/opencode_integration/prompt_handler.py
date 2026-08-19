"""Envío de prompts y recepción de respuestas."""

from typing import Optional
from dataclasses import dataclass

from .config import OpenCodeConfig
from .logger import OpenCodeLogger
from .api_client import APIClient
from .cli_client import CLIClient, RespuestaCLI
from .errors import OpenCodeError, OpenCodeConnectionError


@dataclass
class RespuestaPrompt:
    """Respuesta estandarizada de un prompt a OpenCode."""

    texto: str = ""
    session_id: str = ""
    agente: str = ""
    tokens_input: int = 0
    tokens_output: int = 0
    costo: float = 0.0
    razon_fin: str = ""
    origen: str = "cli"  # "api" o "cli"
    exito: bool = True
    error: str = ""


class PromptHandler:
    """Maneja envío de prompts y recepción de respuestas."""

    def __init__(
        self,
        config: OpenCodeConfig,
        log: OpenCodeLogger,
        api: APIClient,
        cli: CLIClient,
    ):
        self.config = config
        self.log = log
        self.api = api
        self.cli = cli

    def enviar(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        agente: Optional[str] = None,
        modelo: Optional[str] = None,
        timeout: int = 0,
    ) -> RespuestaPrompt:
        """Envía un prompt y espera la respuesta.

        Estrategia:
        1. Intentar API HTTP con POST /api/session/{id}/message
        2. Si falla, usar CLI con opencode run --format json
        """
        self.log.operacion(
            "enviar_prompt",
            f"'{prompt[:60]}...' -> session={session_id or 'auto'}",
        )

        # Intentar API HTTP primero
        resultado_api = self._enviar_por_api(prompt, session_id, agente, modelo)
        if resultado_api and resultado_api.exito:
            self.log.ok("enviar_prompt", f"via API ({len(resultado_api.texto)} chars)")
            return resultado_api

        # Fallback a CLI
        self.log.info("enviar_prompt: fallback a CLI...")
        return self._enviar_por_cli(prompt, session_id, agente, modelo, timeout)

    def _enviar_por_api(
        self,
        prompt: str,
        session_id: Optional[str],
        agente: Optional[str],
        modelo: Optional[str],
    ) -> Optional[RespuestaPrompt]:
        """Intenta enviar por API HTTP."""
        if not session_id:
            return None

        try:
            body = {
                "parts": [{"type": "text", "text": prompt}],
            }

            if agente:
                body["agent"] = agente
            if modelo:
                body["model"] = modelo

            result = self.api.post(
                f"/api/session/{session_id}/message",
                body=body,
                timeout=self.config.timeout_respuesta,
            )

            # La API de message puede no devolver JSON (es SPA)
            # En ese caso, retornamos None para usar CLI
            return RespuestaPrompt(
                texto=str(result.get("data", "")),
                session_id=session_id,
                agente=agente or "",
                origen="api",
            )

        except (OpenCodeError, Exception):
            return None

    def _enviar_por_cli(
        self,
        prompt: str,
        session_id: Optional[str],
        agente: Optional[str],
        modelo: Optional[str],
        timeout: int,
    ) -> RespuestaPrompt:
        """Envía por CLI y parsea la respuesta."""
        try:
            respuesta_cli: RespuestaCLI = self.cli.enviar_prompt(
                prompt=prompt,
                session_id=session_id,
                agente=agente,
                modelo=modelo,
                timeout=timeout,
            )

            return RespuestaPrompt(
                texto=respuesta_cli.texto,
                session_id=respuesta_cli.session_id,
                agente=agente or "",
                tokens_input=respuesta_cli.tokens_input,
                tokens_output=respuesta_cli.tokens_output,
                costo=respuesta_cli.costo,
                razon_fin=respuesta_cli.razon_fin,
                origen="cli",
                exito=True,
            )

        except Exception as e:
            self.log.fallo("enviar_prompt_cli", str(e))
            return RespuestaPrompt(
                texto="",
                session_id=session_id or "",
                origen="cli",
                exito=False,
                error=str(e),
            )

    def continuar(
        self,
        session_id: str,
        prompt: str,
        agente: Optional[str] = None,
        modelo: Optional[str] = None,
        timeout: int = 0,
    ) -> RespuestaPrompt:
        """Continúa una sesión existente con un nuevo prompt."""
        return self.enviar(
            prompt=prompt,
            session_id=session_id,
            agente=agente,
            modelo=modelo,
            timeout=timeout,
        )
