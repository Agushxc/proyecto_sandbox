"""Gestión de procesos de OpenCode (iniciar/detener servidor)."""

import subprocess
import time
import sys
from typing import Optional

from .config import OpenCodeConfig, ModoInicio, EstadoOpenCode
from .logger import OpenCodeLogger
from .errors import OpenCodeProcessError


class ProcessManager:
    """Administra el proceso del servidor OpenCode."""

    def __init__(self, config: OpenCodeConfig, log: OpenCodeLogger):
        self.config = config
        self.log = log
        self._proceso_servidor: Optional[subprocess.Popen] = None

    def iniciar(self, estado_actual: EstadoOpenCode) -> bool:
        """Inicia OpenCode según el estado actual y la configuración.

        Estados donde inicia:
        - NINGUNO: inicia según modo_inicio
        - TUI_SIN_HTTP: NO cierra la TUI, puede iniciar serve como fallback

        Estados donde NO inicia (ya hay HTTP disponible):
        - TUI_CON_HTTP: ya hay HTTP disponible
        - SERVE_HEADLESS: ya hay HTTP disponible
        - HTTP_OTRO_DIRECTORIO: servidor HTTP funcional en puerto correcto
        """
        if estado_actual in (
            EstadoOpenCode.TUI_CON_HTTP,
            EstadoOpenCode.SERVE_HEADLESS,
            EstadoOpenCode.HTTP_OTRO_DIRECTORIO,
        ):
            self.log.ok("iniciar", "servidor HTTP ya disponible, no se inicia nada")
            return True

        if estado_actual == EstadoOpenCode.TUI_SIN_HTTP:
            self.log.warning(
                "iniciar: TUI detectada sin HTTP. "
                "NO se cierra la TUI. Iniciando servidor como proceso separado."
            )
            return self._iniciar_según_modo()

        return self._iniciar_según_modo()

    def _iniciar_según_modo(self) -> bool:
        """Decide qué comando lanzar según modo_inicio."""
        if self.config.modo_inicio == ModoInicio.SERVE:
            return self.iniciar_servidor()
        elif self.config.modo_inicio == ModoInicio.TUI_CON_SERVIDOR:
            return self.iniciar_tui_con_servidor()
        else:
            return self.iniciar_servidor()

    def iniciar_servidor(self) -> bool:
        """Inicia `opencode serve` (headless)."""
        self.log.operacion(
            "iniciar_servidor",
            f"modo=serve puerto={self.config.puerto_api} "
            f"dir={self.config.directorio_trabajo}",
        )

        cmd = [
            self.config.opencode_bin,
            "serve",
            "--port",
            str(self.config.puerto_api),
            "--hostname",
            self.config.host_api,
        ]

        return self._lanzar_proceso(cmd, "serve")

    def iniciar_tui_con_servidor(self) -> bool:
        """Inicia `opencode --port` (TUI + servidor HTTP)."""
        self.log.operacion(
            "iniciar_tui",
            f"modo=tui_con_servidor puerto={self.config.puerto_api} "
            f"dir={self.config.directorio_trabajo}",
        )

        cmd = [
            self.config.opencode_bin,
            self.config.directorio_trabajo,
            "--port",
            str(self.config.puerto_api),
            "--hostname",
            self.config.host_api,
        ]

        return self._lanzar_proceso(cmd, "tui_con_servidor")

    def _lanzar_proceso(self, cmd: list, etiqueta: str) -> bool:
        """Lanza un proceso y espera a que esté listo."""
        try:
            self._proceso_servidor = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=self.config.directorio_trabajo,
                creationflags=(
                    subprocess.CREATE_NO_WINDOW
                    if sys.platform == "win32"
                    else 0
                ),
            )

            self.log.info(
                f"proceso {etiqueta} iniciado PID={self._proceso_servidor.pid}"
            )

            if self._esperar_servidor_ready():
                self.log.ok("iniciar", f"servidor {etiqueta} listo")
                return True
            else:
                self.log.fallo(
                    "iniciar",
                    f"servidor {etiqueta} no respondió a tiempo",
                )
                return False

        except FileNotFoundError as e:
            raise OpenCodeProcessError(
                f"No se encontró opencode: {self.config.opencode_bin}"
            ) from e
        except Exception as e:
            raise OpenCodeProcessError(
                f"Error al iniciar servidor: {e}"
            ) from e

    def detener_servidor(self):
        """Detiene el servidor si fue iniciado por nosotros."""
        if self._proceso_servidor and self._proceso_servidor.poll() is None:
            self.log.operacion(
                "detener_servidor", f"PID={self._proceso_servidor.pid}"
            )
            self._proceso_servidor.terminate()
            try:
                self._proceso_servidor.wait(timeout=5)
                self.log.ok("detener_servidor")
            except subprocess.TimeoutExpired:
                self._proceso_servidor.kill()
                self.log.warning("detener_servidor: forzado kill")

        self._proceso_servidor = None

    @property
    def servidor_nuestro(self) -> bool:
        """True si el servidor fue iniciado por esta instancia."""
        return (
            self._proceso_servidor is not None
            and self._proceso_servidor.poll() is None
        )

    def _esperar_servidor_ready(self, timeout: int = 10) -> bool:
        """Espera a que el servidor esté respondiendo."""
        import urllib.request
        import urllib.error

        url = f"{self.config.base_url}/api/health"
        inicio = time.time()

        while time.time() - inicio < timeout:
            try:
                req = urllib.request.Request(url, method="GET")
                with urllib.request.urlopen(req, timeout=2) as resp:
                    if resp.status == 200:
                        return True
            except (urllib.error.URLError, OSError):
                pass
            time.sleep(0.5)

        return False
