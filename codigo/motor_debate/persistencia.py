# -*- coding: utf-8 -*-
"""Persistencia de debates.

Permite guardar y cargar el estado completo de un debate
desde archivos JSON, para que el programa pueda cerrarse
y reanudarse después.

Formato de archivo:
{
    "version": 1,
    "debate_id": "debate:abc12345",
    "prompt_inicial": "...",
    "num_ronda": 3,
    "finalizado": false,
    "motivo_fin": "",
    "puntos": [...],
    "rondas": [...]
}
"""

import json
import os
from pathlib import Path
from typing import Optional

from .motor_debate import DebateEstado


VERSION_FORMATO = 1


class GuardadorDebate:
    """Guarda y carga debates en formato JSON."""

    def __init__(self, directorio: str = "debates"):
        self._directorio = Path(directorio)

    @property
    def directorio(self) -> Path:
        return self._directorio

    def guardar(self, debate_id: str, estado: DebateEstado) -> str:
        """Guarda el estado de un debate en un archivo JSON.

        Args:
            debate_id: Identificador del debate.
            estado: Estado actual del debate.

        Returns:
            Ruta del archivo guardado.
        """
        self._directorio.mkdir(parents=True, exist_ok=True)

        nombre_archivo = self._id_a_nombre(debate_id)
        ruta = self._directorio / nombre_archivo

        datos = {
            "version": VERSION_FORMATO,
            "debate_id": debate_id,
            "prompt_inicial": estado.prompt_inicial,
            "num_ronda": estado.num_ronda,
            "finalizado": estado.finalizado,
            "motivo_fin": estado.motivo_fin,
            "resumen_final": estado.resumen_final,
            "puntos": estado.puntos,
            "rondas": estado.rondas,
        }

        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)

        return str(ruta)

    def cargar(self, debate_id: str) -> Optional[DebateEstado]:
        """Carga el estado de un debate desde un archivo JSON.

        Args:
            debate_id: Identificador del debate.

        Returns:
            DebateEstado con el estado cargado, o None si no existe.
        """
        nombre_archivo = self._id_a_nombre(debate_id)
        ruta = self._directorio / nombre_archivo

        if not ruta.exists():
            return None

        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)

        version = datos.get("version", 0)
        if version != VERSION_FORMATO:
            raise ValueError(
                f"Versión de formato incompatible: {version} "
                f"(esperado {VERSION_FORMATO})"
            )

        estado = DebateEstado(
            prompt_inicial=datos.get("prompt_inicial", ""),
            num_ronda=datos.get("num_ronda", 0),
            finalizado=datos.get("finalizado", False),
            motivo_fin=datos.get("motivo_fin", ""),
            resumen_final=datos.get("resumen_final", ""),
            puntos=datos.get("puntos", []),
            rondas=datos.get("rondas", []),
        )

        return estado

    def existe(self, debate_id: str) -> bool:
        """Verifica si existe un archivo para el debate dado."""
        nombre_archivo = self._id_a_nombre(debate_id)
        return (self._directorio / nombre_archivo).exists()

    def listar_debates(self) -> list[str]:
        """Lista los IDs de todos los debates guardados."""
        if not self._directorio.exists():
            return []

        ids = []
        for archivo in self._directorio.glob("debate_*.json"):
            nombre = archivo.stem
            debate_id = nombre.replace("debate_", "debate:")
            ids.append(debate_id)

        return sorted(ids)

    def eliminar(self, debate_id: str) -> bool:
        """Elimina el archivo de un debate.

        Returns:
            True si se eliminó, False si no existía.
        """
        nombre_archivo = self._id_a_nombre(debate_id)
        ruta = self._directorio / nombre_archivo

        if ruta.exists():
            ruta.unlink()
            return True
        return False

    def _id_a_nombre(self, debate_id: str) -> str:
        """Convierte un debate_id a nombre de archivo seguro."""
        nombre = debate_id.replace(":", "_")
        return f"{nombre}.json"
