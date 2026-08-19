"""Controlador principal de OpenCode - Interfaz pública de la integración."""

from typing import Optional

from .config import OpenCodeConfig, EstadoOpenCode, ModoInicio, InfoServidor
from .logger import OpenCodeLogger
from .state_detector import StateDetector, ResultadoDeteccion
from .process_manager import ProcessManager
from .api_client import APIClient
from .cli_client import CLIClient
from .session_manager import SessionManager, SesionInfo
from .agent_manager import AgentManager
from .prompt_handler import PromptHandler, RespuestaPrompt
from .errors import OpenCodeError, OpenCodeConnectionError


class OpenCodeController:
    """Interfaz principal para controlar OpenCode desde Python.

    Uso básico:
        opencode = OpenCodeController(directorio="C:\\mi\\proyecto")
        opencode.iniciar()

        sesion = opencode.crear_sesion()
        opencode.pasar_a_plan(sesion)
        respuesta = opencode.enviar_prompt(sesion, "Analizá la arquitectura")
        opencode.pasar_a_build(sesion)
        respuesta = opencode.enviar_prompt(sesion, "Implementá la solución")
    """

    def __init__(
        self,
        directorio: str = "",
        puerto: int = 4097,
        auto_iniciar: bool = True,
        log_nivel: int = 20,
    ):
        self.config = OpenCodeConfig(
            directorio_trabajo=directorio,
            puerto_api=puerto,
            auto_iniciar_servidor=auto_iniciar,
        )
        self.log = OpenCodeLogger(nivel=log_nivel)
        self.api = APIClient(self.config, self.log)
        self.cli = CLIClient(self.config, self.log)
        self.state = StateDetector(self.config, self.log)
        self.process = ProcessManager(self.config, self.log)
        self.sessions = SessionManager(self.config, self.log, self.api)
        self.agents = AgentManager(self.config, self.log, self.api)
        self.prompts = PromptHandler(self.config, self.log, self.api, self.cli)
        self._ultimo_estado: Optional[ResultadoDeteccion] = None

    def iniciar(self) -> bool:
        """Inicia OpenCode y el servidor si no están corriendo.

        Lógica de prioridad:
        1. Si ya hay servidor HTTP en nuestro directorio -> conectar
        2. Si hay servidor HTTP en otro directorio -> ignorar, iniciar el nuestro
        3. Si hay TUI sin HTTP -> NO cerrarla, iniciar serve como fallback
        4. Si no hay nada -> iniciar según modo_inicio
        """
        self.log.operacion("iniciar", f"dir={self.config.directorio_trabajo}")

        resultado = self.state.detectar()
        self._ultimo_estado = resultado

        if resultado.mensaje:
            self.log.info(resultado.mensaje)

        if resultado.estado in (
            EstadoOpenCode.TUI_CON_HTTP,
            EstadoOpenCode.SERVE_HEADLESS,
        ):
            return True

        if not self.config.auto_iniciar_servidor:
            if resultado.estado == EstadoOpenCode.TUI_SIN_HTTP:
                self.log.warning(
                    "iniciar: TUI detectada sin HTTP y auto_iniciar=False. "
                    f"Reiniciá OpenCode con: opencode --port {self.config.puerto_api}"
                )
            else:
                self.log.warning(
                    "iniciar: servidor no disponible y auto_iniciar=False"
                )
            return False

        return self.process.iniciar(resultado.estado)

    def comprobar(self) -> ResultadoDeteccion:
        """Comprueba el estado actual de OpenCode."""
        resultado = self.state.detectar()
        self._ultimo_estado = resultado
        return resultado

    @property
    def estado(self) -> Optional[ResultadoDeteccion]:
        """Último resultado de detección."""
        return self._ultimo_estado

    @property
    def directorio(self) -> str:
        """Directorio de trabajo actual."""
        return self.config.directorio_trabajo

    @property
    def servidor_up(self) -> bool:
        """True si el servidor HTTP está disponible."""
        return self.state._verificar_servidor_http().disponible

    def crear_sesion(self) -> Optional[SesionInfo]:
        """Crea una nueva sesión."""
        return self.sessions.crear()

    def listar_sesiones(self) -> list[SesionInfo]:
        """Lista todas las sesiones del proyecto."""
        return self.sessions.listar()

    def obtener_sesion(self, session_id: str) -> Optional[SesionInfo]:
        """Obtiene el detalle de una sesión."""
        return self.sessions.obtener(session_id)

    def eliminar_sesion(self, session_id: str) -> bool:
        """Elimina una sesión."""
        return self.sessions.eliminar(session_id)

    def pasar_a_plan(self, session_id: str) -> bool:
        """Cambia una sesión al modo Plan (solo lectura)."""
        return self.agents.poner_plan(session_id)

    def pasar_a_build(self, session_id: str) -> bool:
        """Cambia una sesión al modo Build (puede editar)."""
        return self.agents.poner_build(session_id)

    def cambiar_agente(self, session_id: str, agente: str) -> bool:
        """Cambia el agente de una sesión."""
        return self.agents.cambiar_agente(session_id, agente)

    def enviar_prompt(
        self,
        session_id: str,
        prompt: str,
        agente: Optional[str] = None,
        modelo: Optional[str] = None,
        timeout: int = 0,
    ) -> RespuestaPrompt:
        """Envía un prompt a una sesión y retorna la respuesta.

        Args:
            session_id: ID de la sesión.
            prompt: Texto del prompt.
            agente: Agente a usar (None = el actual de la sesión).
            modelo: Modelo a usar (None = el default).
            timeout: Timeout en segundos (0 = default).

        Returns:
            RespuestaPrompt con texto, tokens, costo, etc.
        """
        return self.prompts.enviar(
            prompt=prompt,
            session_id=session_id,
            agente=agente,
            modelo=modelo,
            timeout=timeout,
        )

    def listar_agentes(self) -> list:
        """Lista los agentes disponibles."""
        return self.agents.listar()

    def detener(self):
        """Detiene el servidor si fue iniciado por esta instancia."""
        self.process.detener_servidor()
