"""Gestión de agentes (Plan/Build) de OpenCode."""

from typing import Optional
from dataclasses import dataclass

from .config import OpenCodeConfig
from .logger import OpenCodeLogger
from .api_client import APIClient
from .errors import OpenCodeError


@dataclass
class AgenteInfo:
    """Información de un agente."""

    id: str = ""
    descripcion: str = ""
    modo: str = ""
    oculto: bool = False

    @classmethod
    def from_api(cls, data: dict) -> "AgenteInfo":
        return cls(
            id=data.get("id", ""),
            descripcion=data.get("description", ""),
            modo=data.get("mode", ""),
            oculto=data.get("hidden", False),
        )


class AgentManager:
    """Gestiona agentes de OpenCode via API."""

    AGENTE_PLAN = "plan"
    AGENTE_BUILD = "build"

    def __init__(
        self,
        config: OpenCodeConfig,
        log: OpenCodeLogger,
        api: APIClient,
    ):
        self.config = config
        self.log = log
        self.api = api

    def listar(self) -> list[AgenteInfo]:
        """Lista todos los agentes disponibles."""
        self.log.operacion("listar_agentes")

        try:
            result = self.api.get("/api/agent")
            agentes_raw = result.get("data", [])
            agentes = [AgenteInfo.from_api(a) for a in agentes_raw]
            self.log.ok("listar_agentes", f"{len(agentes)} agentes")
            return agentes
        except OpenCodeError as e:
            self.log.fallo("listar_agentes", str(e))
            return []

    def cambiar_agente(self, session_id: str, agente: str) -> bool:
        """Cambia el agente de una sesión."""
        self.log.operacion("cambiar_agente", f"session={session_id} agent={agente}")

        try:
            self.api.post(
                f"/api/session/{session_id}/agent",
                body={"agent": agente},
            )
            self.log.ok("cambiar_agente", agente)
            return True
        except OpenCodeError as e:
            self.log.fallo("cambiar_agente", str(e))
            return False

    def poner_plan(self, session_id: str) -> bool:
        """Cambia a modo Plan."""
        return self.cambiar_agente(session_id, self.AGENTE_PLAN)

    def poner_build(self, session_id: str) -> bool:
        """Cambia a modo Build."""
        return self.cambiar_agente(session_id, self.AGENTE_BUILD)

    def obtener_agente_sesion(self, session_id: str) -> Optional[str]:
        """Obtiene el agente actual de una sesión."""
        try:
            result = self.api.get(f"/api/session/{session_id}")
            data = result.get("data", {})
            return data.get("agent")
        except OpenCodeError:
            return None
