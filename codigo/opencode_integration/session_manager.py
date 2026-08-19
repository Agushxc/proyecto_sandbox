"""Gestión de sesiones de OpenCode."""

from typing import Optional
from dataclasses import dataclass, field

from .config import OpenCodeConfig
from .logger import OpenCodeLogger
from .api_client import APIClient
from .errors import OpenCodeSessionError, OpenCodeError


@dataclass
class SesionInfo:
    """Información de una sesión de OpenCode."""

    id: str = ""
    project_id: str = ""
    agente: str = "build"
    modelo_id: str = ""
    modelo_provider: str = ""
    titulo: str = ""
    directorio: str = ""
    tokens_input: int = 0
    tokens_output: int = 0
    costo: float = 0.0
    fecha_creacion: int = 0
    fecha_actualizacion: int = 0

    @classmethod
    def from_api(cls, data: dict) -> "SesionInfo":
        """Crea SesionInfo desde los datos de la API."""
        modelo = data.get("model", {})
        tokens = data.get("tokens", {})
        tiempo = data.get("time", {})
        location = data.get("location", {})

        return cls(
            id=data.get("id", ""),
            project_id=data.get("projectID", ""),
            agente=data.get("agent", ""),
            modelo_id=modelo.get("id", ""),
            modelo_provider=modelo.get("providerID", ""),
            titulo=data.get("title", ""),
            directorio=location.get("directory", ""),
            tokens_input=tokens.get("input", 0),
            tokens_output=tokens.get("output", 0),
            costo=data.get("cost", 0),
            fecha_creacion=tiempo.get("created", 0),
            fecha_actualizacion=tiempo.get("updated", 0),
        )


class SessionManager:
    """Gestiona sesiones de OpenCode via API."""

    def __init__(
        self,
        config: OpenCodeConfig,
        log: OpenCodeLogger,
        api: APIClient,
    ):
        self.config = config
        self.log = log
        self.api = api

    def listar(self, project_id: Optional[str] = None) -> list[SesionInfo]:
        """Lista todas las sesiones."""
        self.log.operacion("listar_sesiones")

        path = "/api/session"
        if project_id:
            path += f"?projectID={project_id}"

        try:
            result = self.api.get(path)
            sesiones_raw = result.get("data", [])
            sesiones = [SesionInfo.from_api(s) for s in sesiones_raw]
            self.log.ok("listar_sesiones", f"{len(sesiones)} sesiones encontradas")
            return sesiones
        except OpenCodeError as e:
            self.log.fallo("listar_sesiones", str(e))
            return []

    def obtener(self, session_id: str) -> Optional[SesionInfo]:
        """Obtiene el detalle de una sesión."""
        self.log.operacion("obtener_sesion", session_id)

        try:
            result = self.api.get(f"/api/session/{session_id}")
            data = result.get("data", {})
            if data:
                return SesionInfo.from_api(data)
            return None
        except OpenCodeError as e:
            self.log.fallo("obtener_sesion", str(e))
            return None

    def crear(self, project_id: Optional[str] = None) -> Optional[SesionInfo]:
        """Crea una nueva sesión."""
        self.log.operacion("crear_sesion")

        body = {}
        if project_id:
            body["projectID"] = project_id

        try:
            result = self.api.post("/api/session", body=body)
            data = result.get("data", {})
            if data:
                sesion = SesionInfo.from_api(data)
                self.log.ok("crear_sesion", f"id={sesion.id}")
                return sesion
            return None
        except OpenCodeError as e:
            self.log.fallo("crear_sesion", str(e))
            return None

    def eliminar(self, session_id: str) -> bool:
        """Elimina una sesión."""
        self.log.operacion("eliminar_sesion", session_id)
        try:
            self.api.delete(f"/api/session/{session_id}")
            self.log.ok("eliminar_sesion", session_id)
            return True
        except OpenCodeError as e:
            self.log.fallo("eliminar_sesion", str(e))
            return False

    def activa(self) -> Optional[SesionInfo]:
        """Obtiene la sesión actualmente activa."""
        try:
            result = self.api.get("/api/session/active")
            data = result.get("data", {})
            if data:
                return SesionInfo.from_api(data)
            return None
        except OpenCodeError:
            return None

    def historial(self, session_id: str) -> list[dict]:
        """Obtiene el historial de mensajes de una sesión."""
        try:
            result = self.api.get(f"/api/session/{session_id}/history")
            return result.get("data", [])
        except OpenCodeError as e:
            self.log.fallo("historial", str(e))
            return []
