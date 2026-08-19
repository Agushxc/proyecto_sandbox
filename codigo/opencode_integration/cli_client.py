"""Cliente CLI de OpenCode (fallback para envío de prompts)."""

import json
import subprocess
import sys
import re
from typing import Optional
from dataclasses import dataclass

from .config import OpenCodeConfig
from .logger import OpenCodeLogger
from .errors import OpenCodeError, OpenCodeProcessError, OpenCodeTimeoutError


@dataclass
class RespuestaCLI:
    """Respuesta parseada de opencode run --format json."""

    texto: str = ""
    session_id: str = ""
    agente: str = ""
    tokens_input: int = 0
    tokens_output: int = 0
    costo: float = 0.0
    razon_fin: str = ""
    exito: bool = True
    eventos: list = None

    def __post_init__(self):
        if self.eventos is None:
            self.eventos = []


class CLIClient:
    """Cliente CLI para OpenCode usando `opencode run`."""

    def __init__(self, config: OpenCodeConfig, log: OpenCodeLogger):
        self.config = config
        self.log = log

    def enviar_prompt(
        self,
        prompt: str,
        session_id: Optional[str] = None,
        agente: Optional[str] = None,
        modelo: Optional[str] = None,
        timeout: int = 0,
    ) -> RespuestaCLI:
        """Envía un prompt por CLI y retorna la respuesta."""
        if not timeout:
            timeout = self.config.timeout_respuesta

        cmd = self._construir_cmd(prompt, session_id, agente, modelo)
        self.log.operacion(
            "cli_enviar",
            f"prompt='{prompt[:50]}...' session={session_id or 'auto'}",
        )

        try:
            resultado = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                cwd=self.config.directorio_trabajo,
                creationflags=(
                    subprocess.CREATE_NO_WINDOW
                    if sys.platform == "win32"
                    else 0
                ),
            )

            if resultado.returncode != 0:
                stderr = resultado.stderr.strip()
                if stderr:
                    self.log.fallo("cli_enviar", f"stderr: {stderr[:200]}")
                raise OpenCodeProcessError(
                    f"opencode run falló (code={resultado.returncode}): {stderr[:300]}"
                )

            return self._parsear_respuesta(resultado.stdout)

        except subprocess.TimeoutExpired:
            raise OpenCodeTimeoutError(
                f"opencode run timeout después de {timeout}s"
            )

        except FileNotFoundError:
            raise OpenCodeProcessError(
                f"No se encontró opencode: {self.config.opencode_bin}"
            )

    def listar_sesiones(self, max_count: int = 0) -> list[dict]:
        """Lista sesiones por CLI."""
        cmd = [
            self.config.opencode_bin,
            "session",
            "list",
            "--format",
            "json",
        ]
        if max_count > 0:
            cmd.extend(["--max-count", str(max_count)])

        try:
            resultado = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                cwd=self.config.directorio_trabajo,
                creationflags=(
                    subprocess.CREATE_NO_WINDOW
                    if sys.platform == "win32"
                    else 0
                ),
            )

            if resultado.returncode == 0 and resultado.stdout.strip():
                return json.loads(resultado.stdout)
            return []

        except Exception as e:
            self.log.fallo("cli_listar_sesiones", str(e))
            return []

    def eliminar_sesion(self, session_id: str) -> bool:
        """Elimina una sesión por CLI."""
        cmd = [
            self.config.opencode_bin,
            "session",
            "delete",
            session_id,
        ]

        try:
            resultado = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                cwd=self.config.directorio_trabajo,
                creationflags=(
                    subprocess.CREATE_NO_WINDOW
                    if sys.platform == "win32"
                    else 0
                ),
            )
            return resultado.returncode == 0

        except Exception as e:
            self.log.fallo("cli_eliminar_sesion", str(e))
            return False

    def _construir_cmd(
        self,
        prompt: str,
        session_id: Optional[str],
        agente: Optional[str],
        modelo: Optional[str],
    ) -> list[str]:
        """Construye el comando opencode run."""
        cmd = [
            self.config.opencode_bin,
            "run",
            prompt,
            "--format",
            "json",
            "--dir",
            self.config.directorio_trabajo,
        ]

        if session_id:
            cmd.extend(["--session", session_id])

        if agente:
            cmd.extend(["--agent", agente])

        if modelo:
            cmd.extend(["--model", modelo])

        return cmd

    def _parsear_respuesta(self, stdout: str) -> RespuestaCLI:
        """Parsea la salida JSON de opencode run --format json."""
        respuesta = RespuestaCLI()
        eventos = []

        for linea in stdout.strip().split("\n"):
            linea = linea.strip()
            if not linea:
                continue
            try:
                evento = json.loads(linea)
                eventos.append(evento)
            except json.JSONDecodeError:
                continue

        respuesta.eventos = eventos

        for evento in eventos:
            etype = evento.get("type", "")

            if etype == "text":
                part = evento.get("part", {})
                respuesta.texto += part.get("text", "")
                respuesta.session_id = evento.get("sessionID", "")

            elif etype == "step_start":
                respuesta.session_id = evento.get("sessionID", "")

            elif etype == "step_finish":
                part = evento.get("part", {})
                respuesta.razon_fin = part.get("reason", "")
                tokens = part.get("tokens", {})
                respuesta.tokens_input = tokens.get("input", 0)
                respuesta.tokens_output = tokens.get("output", 0)
                respuesta.costo = part.get("cost", 0)

        return respuesta
