"""Detección de estado de OpenCode y su servidor."""

import os
import psutil
import json
import urllib.request
import urllib.error
from dataclasses import dataclass
from typing import Optional

from .config import OpenCodeConfig, EstadoOpenCode, InfoServidor
from .logger import OpenCodeLogger


@dataclass
class ResultadoDeteccion:
    """Resultado completo de la detección de estado."""

    estado: EstadoOpenCode = EstadoOpenCode.NINGUNO
    procesos_encontrados: list = None
    servidor_http: InfoServidor = None
    mensaje: str = ""

    def __post_init__(self):
        if self.procesos_encontrados is None:
            self.procesos_encontrados = []
        if self.servidor_http is None:
            self.servidor_http = InfoServidor()


class StateDetector:
    """Detecta el estado de OpenCode y su servidor."""

    def __init__(self, config: OpenCodeConfig, log: OpenCodeLogger):
        self.config = config
        self.log = log

    def detectar(self) -> ResultadoDeteccion:
        """Detecta el estado completo de OpenCode.

        Retorna un ResultadoDeteccion con:
        - estado: cuál de los 5 casos se detectó
        - procesos: lista de procesos opencode encontrados
        - servidor_http: info del servidor HTTP si existe
        - mensaje: instrucción para el usuario si aplica
        """
        resultado = ResultadoDeteccion()

        self.log.operacion("detectar_estado", "buscando procesos opencode...")
        procesos = self._buscar_procesos()
        resultado.procesos_encontrados = procesos

        if procesos:
            pids = [str(p["pid"]) for p in procesos]
            self.log.info(
                f"detectar_estado: {len(procesos)} proceso(s) encontrado(s): "
                + ", ".join(pids)
            )
        else:
            self.log.info("detectar_estado: no hay procesos opencode")

        self.log.operacion("detectar_estado", "verificando servidor HTTP...")
        info_http = self._verificar_servidor_http()
        resultado.servidor_http = info_http

        if info_http.disponible:
            self.log.ok(
                "detectar_estado",
                f"servidor HTTP disponible en puerto {info_http.puerto}",
            )
        else:
            self.log.info("detectar_estado: servidor HTTP no disponible")

        resultado.estado = self._clasificar_estado(procesos, info_http)
        resultado.mensaje = self._generar_mensaje(resultado)

        self.log.info(f"detectar_estado: estado={resultado.estado.value}")
        if resultado.mensaje:
            self.log.info(f"detectar_estado: {resultado.mensaje}")

        return resultado

    def _buscar_procesos(self) -> list:
        """Busca todos los procesos de OpenCode y retorna info de cada uno."""
        procesos = []
        pids_vistos = set()

        for proc in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
            try:
                info = proc.info
                name = info.get("name", "")
                cmdline = info.get("cmdline", []) or []

                es_opencode = (
                    "opencode" in name.lower()
                    or any("opencode" in str(a).lower() for a in cmdline)
                )

                if not es_opencode or info["pid"] in pids_vistos:
                    continue

                pids_vistos.add(info["pid"])

                proc_info = {
                    "pid": info["pid"],
                    "tiene_serve": any("serve" in str(a) for a in cmdline),
                    "tiene_port": any("--port" in str(a) for a in cmdline),
                    "puerto": self._extraer_puerto(cmdline),
                    "cmdline": " ".join(str(a) for a in cmdline),
                }
                procesos.append(proc_info)

            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return procesos

    def _extraer_puerto(self, cmdline: list) -> int:
        """Extrae el puerto del command line."""
        for i, arg in enumerate(cmdline):
            if str(arg) == "--port" and i + 1 < len(cmdline):
                try:
                    return int(cmdline[i + 1])
                except (ValueError, TypeError):
                    pass
        return 0

    def _verificar_servidor_http(self) -> InfoServidor:
        """Verifica si el servidor HTTP está respondiendo en el puerto configurado."""
        info = InfoServidor(puerto=self.config.puerto_api)

        try:
            url = f"{self.config.base_url}/api/health"
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(
                req, timeout=self.config.timeoutConexion
            ) as resp:
                if resp.status == 200:
                    info.disponible = True
        except (urllib.error.URLError, OSError, TimeoutError):
            return info

        if not info.disponible:
            return info

        try:
            url = f"{self.config.base_url}/api/location"
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(
                req, timeout=self.config.timeoutConexion
            ) as resp:
                data = json.loads(resp.read().decode())
                info.directorio = data.get("directory", "")
                info.proyecto_id = data.get("project", {}).get("id", "")

                dir_normalizado = os.path.normpath(info.directorio)
                info.es_nuestro_directorio = (
                    dir_normalizado == self.config.directorio_trabajo
                )
        except Exception:
            info.directorio = ""

        return info

    def _clasificar_estado(
        self, procesos: list, info_http: InfoServidor
    ) -> EstadoOpenCode:
        """Clasifica el estado basado en los procesos y el servidor HTTP."""
        hay_procesos = len(procesos) > 0
        http_up = info_http.disponible
        mismo_dir = info_http.es_nuestro_directorio

        if not hay_procesos and not http_up:
            return EstadoOpenCode.NINGUNO

        if not hay_procesos and http_up and mismo_dir:
            return EstadoOpenCode.SERVE_HEADLESS

        if not hay_procesos and http_up and not mismo_dir:
            return EstadoOpenCode.HTTP_OTRO_DIRECTORIO

        tiene_serve = any(p["tiene_serve"] for p in procesos)
        tiene_port = any(p["tiene_port"] for p in procesos)

        if http_up and mismo_dir:
            if tiene_serve:
                return EstadoOpenCode.SERVE_HEADLESS
            return EstadoOpenCode.TUI_CON_HTTP

        if http_up and not mismo_dir:
            return EstadoOpenCode.HTTP_OTRO_DIRECTORIO

        if hay_procesos and not http_up:
            return EstadoOpenCode.TUI_SIN_HTTP

        return EstadoOpenCode.NINGUNO

    def _generar_mensaje(self, resultado: ResultadoDeteccion) -> str:
        """Genera un mensaje descriptivo para el usuario."""
        estado = resultado.estado
        info = resultado.servidor_http

        if estado == EstadoOpenCode.NINGUNO:
            return "No se detectó ningún proceso de OpenCode."

        if estado == EstadoOpenCode.TUI_SIN_HTTP:
            return (
                "TUI de OpenCode detectada, pero no expone servidor HTTP. "
                "Para que Python pueda controlarla, reiniciá con: "
                f"opencode --port {self.config.puerto_api}"
            )

        if estado == EstadoOpenCode.TUI_CON_HTTP:
            return (
                f"TUI + servidor HTTP activo en puerto {info.puerto}. "
                "Conectando a la instancia existente."
            )

        if estado == EstadoOpenCode.SERVE_HEADLESS:
            return (
                f"Servidor headless (opencode serve) activo en puerto {info.puerto}. "
                "Conectando."
            )

        if estado == EstadoOpenCode.HTTP_OTRO_DIRECTORIO:
            return (
                f"Servidor HTTP detectado en puerto {info.puerto}, "
                f"pero apunta a '{info.directorio}' "
                f"(esperado: '{self.config.directorio_trabajo}'). "
                "Se ignorará esa instancia."
            )

        return ""
