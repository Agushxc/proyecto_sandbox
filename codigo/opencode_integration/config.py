"""Configuración de la integración OpenCode."""

from dataclasses import dataclass
from enum import Enum
import shutil
import os


class ModoInicio(Enum):
    """Modo de inicio del servidor OpenCode."""

    AUTO = "auto"
    SERVE = "serve"
    TUI_CON_SERVIDOR = "tui_con_servidor"


class EstadoOpenCode(Enum):
    """Estados posibles de OpenCode."""

    NINGUNO = "ninguno"
    TUI_SIN_HTTP = "tui_sin_http"
    TUI_CON_HTTP = "tui_con_http"
    SERVE_HEADLESS = "serve_headless"
    HTTP_OTRO_DIRECTORIO = "http_otro_directorio"


@dataclass
class InfoServidor:
    """Información del servidor HTTP detectado."""

    disponible: bool = False
    directorio: str = ""
    proyecto_id: str = ""
    puerto: int = 0
    es_nuestro_directorio: bool = False


@dataclass
class OpenCodeConfig:
    """Configuración para la integración con OpenCode."""

    directorio_trabajo: str = ""
    puerto_api: int = 4097
    host_api: str = "127.0.0.1"
    timeout_respuesta: int = 300
    timeoutConexion: int = 15
    reintentos: int = 3
    agente_default: str = "build"
    modelo_default: str = ""
    opencode_bin: str = ""
    auto_iniciar_servidor: bool = True
    modo_inicio: ModoInicio = ModoInicio.AUTO

    def __post_init__(self):
        if not self.directorio_trabajo:
            self.directorio_trabajo = os.getcwd()
        self.directorio_trabajo = os.path.normpath(self.directorio_trabajo)
        if not os.path.isdir(self.directorio_trabajo):
            raise ValueError(
                f"Directorio de trabajo no existe: {self.directorio_trabajo}"
            )
        if not self.opencode_bin:
            self.opencode_bin = self._find_opencode()

    @property
    def base_url(self) -> str:
        return f"http://{self.host_api}:{self.puerto_api}"

    @property
    def api_session_url(self) -> str:
        return f"{self.base_url}/api/session"

    def _find_opencode(self) -> str:
        """Busca el ejecutable de OpenCode en el sistema."""
        npm_path = os.path.join(
            os.environ.get("APPDATA", ""),
            "npm",
            "node_modules",
            "opencode-ai",
            "bin",
            "opencode.exe",
        )
        if os.path.isfile(npm_path):
            return npm_path
        found = shutil.which("opencode")
        if found:
            return found
        raise FileNotFoundError(
            "No se encontró opencode.exe. Instalá OpenCode o especificá opencode_bin."
        )
