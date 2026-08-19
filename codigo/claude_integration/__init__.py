# -*- coding: utf-8 -*-
"""Integración de Claude con gestión automática de múltiples conversaciones.

Cada conversación = una pestaña de Chrome controlada por el sistema.

El sistema:
- Descubre pestañas existentes de Claude
- Crea nuevas pestañas con Ctrl+T cuando las necesita
- Navega automáticamente a claude.ai para crear conversaciones nuevas
- Nunca se apropia de pestañas ajenas del usuario
- Mantiene registro de las pestañas que él creó
"""

import os
import sys
import time
import importlib.util
from typing import Optional

import pyperclip

from ia_comun.interfaz_ia import InterfazIA
from ia_comun.tipos import RespuestaIA, EstadoIA, ConfigIA, Conversacion


def _cargar_modulo_claude():
    """Carga el módulo original claude.py desde su ubicación."""
    ruta = os.path.join(
        r"C:\toma de decisiones por 3 ias\automatizando",
        "claude.py",
    )
    if not os.path.isfile(ruta):
        raise FileNotFoundError(f"No se encontró claude.py en: {ruta}")

    spec = importlib.util.spec_from_file_location("claude_original", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


from dataclasses import dataclass


@dataclass
class ClaudeConfig(ConfigIA):
    """Configuración específica de Claude."""

    timeout_respuesta: int = 120
    tiempo_estabilizacion: int = 6
    timeout_navegacion: int = 20
    timeout_entry: int = 15


class ClaudeIntegration(InterfazIA):
    """Integración con Claude mediante automatización web en Chrome.

    Gestiona automáticamente múltiples conversaciones (pestañas).
    Cada conversación nueva se crea con Ctrl+T y se navega a claude.ai.

    Uso:
        claude = ClaudeIntegration()
        claude.iniciar()
        conv = claude.nueva_conversacion()
        respuesta = claude.enviar_prompt("¿Qué es Python?", conversacion=conv)
    """

    URL_RAIZ = "https://claude.ai"

    def __init__(self, config: Optional[ClaudeConfig] = None):
        config = config or ClaudeConfig(nombre="claude")
        super().__init__(config)
        self._claude = None
        self._desktop = None
        self._estado = EstadoIA.DESCONOCIDO
        self._conversaciones: dict[str, Conversacion] = {}
        self._hwnd_principal: Optional[int] = None

    @property
    def nombre(self) -> str:
        return "claude"

    @property
    def requiere_navegador(self) -> bool:
        return True

    def _asegurar_modulo(self):
        if self._claude is None:
            self._claude = _cargar_modulo_claude()

    def _asegurar_desktop(self):
        if self._desktop is None:
            from pywinauto import Desktop
            self._desktop = Desktop(backend="uia")

    def iniciar(self) -> bool:
        """Detecta Chrome y encuentra al menos una pestaña de Claude."""
        self._asegurar_modulo()
        claude = self._claude

        if not claude.chrome_en_ejecucion():
            ok, _ = claude.abrir_chrome()
            if not ok:
                self._estado = EstadoIA.ERROR
                return False
            time.sleep(5)

        ventanas = claude.ventanas_chrome()
        if not ventanas:
            self._estado = EstadoIA.ERROR
            return False

        self._asegurar_desktop()

        for hwnd, titulo in ventanas:
            self._hwnd_principal = hwnd
            self._estado = EstadoIA.LISTO
            return True

        self._estado = EstadoIA.ERROR
        return False

    def _obtener_todas_las_pestanas(self) -> list[tuple[int, int, str, str]]:
        """Retorna todas las pestañas de Claude encontradas.

        Returns:
            Lista de (hwnd, tab_index, tab_title, url_actual).
        """
        self._asegurar_modulo()
        claude = self._claude
        resultado = []

        ventanas = claude.ventanas_chrome()
        for hwnd, _ in ventanas:
            try:
                win = self._desktop.window(handle=hwnd)
                pestanas = claude.pestanas_de(win)
            except Exception:
                continue

            for idx, tab in enumerate(pestanas):
                titulo = tab.window_text()
                url = ""
                try:
                    claude.enfocar(hwnd)
                    tab.select()
                    time.sleep(0.5)
                    url = claude.leer_url(win)
                except Exception:
                    pass

                es_claude = False
                if url:
                    es_claude = claude.url_es_claude(url)
                else:
                    es_claude = "claude" in titulo.lower()

                if es_claude:
                    resultado.append((hwnd, idx, titulo, url))

        return resultado

    def _crear_pestana_nueva(self) -> Optional[tuple[int, int]]:
        """Crea una nueva pestaña con Ctrl+T."""
        if self._hwnd_principal is None:
            return None

        self._asegurar_modulo()
        claude = self._claude
        hwnd = self._hwnd_principal

        claude.enfocar(hwnd)
        time.sleep(0.3)

        from pywinauto.keyboard import send_keys
        send_keys("^t")
        time.sleep(2)

        try:
            win = self._desktop.window(handle=hwnd)
            pestanas = claude.pestanas_de(win)
            if pestanas:
                nueva_tab = pestanas[-1]
                nueva_tab.select()
                time.sleep(0.5)
                return (hwnd, len(pestanas) - 1)
        except Exception:
            pass

        return None

    def _navegar_a_raiz(self, hwnd: int, tab_index: int = -1) -> bool:
        """Navega una pestaña a claude.ai (raíz) para crear conversación nueva."""
        self._asegurar_modulo()
        claude = self._claude
        config: ClaudeConfig = self.config

        claude.enfocar(hwnd)
        time.sleep(0.3)

        try:
            win = self._desktop.window(handle=hwnd)
            if tab_index >= 0:
                pestanas = claude.pestanas_de(win)
                if tab_index < len(pestanas):
                    pestanas[tab_index].select()
                    time.sleep(0.8)
        except Exception:
            pass

        from pywinauto.keyboard import send_keys

        om = None
        try:
            win = self._desktop.window(handle=hwnd)
            om = claude.omnibox_de(win)
        except Exception:
            om = None

        if om is not None:
            try:
                om.click_input()
                time.sleep(0.5)
            except Exception:
                send_keys("^l")
                time.sleep(0.4)
        else:
            send_keys("^l")
            time.sleep(0.4)

        send_keys("^a")
        time.sleep(0.2)
        send_keys(self.URL_RAIZ + "{ENTER}")

        final = time.time() + config.timeout_navegacion
        while time.time() < final:
            try:
                win = self._desktop.window(handle=hwnd)
                url = claude.leer_url(win)
            except Exception:
                url = ""
            if url and claude.url_es_claude(url) and "/chat/" not in url:
                return True
            time.sleep(1)

        return False

    def _asignar_o_crear_pestana(self) -> Optional[Conversacion]:
        """Busca una pestaña sin asignar, o crea una nueva."""
        self._asegurar_modulo()
        claude = self._claude

        ids_controladas = set(self._conversaciones.keys())

        todas = self._obtener_todas_las_pestanas()

        for hwnd, idx, titulo, url in todas:
            id_candidata = f"claude:{hwnd}:{idx}"
            if id_candidata not in ids_controladas:
                conv = Conversacion(
                    id=id_candidata,
                    proveedor="claude",
                    es_controlada=False,
                    hwnd=hwnd,
                    tab_index=idx,
                    tab_title=titulo,
                    url=url,
                )
                return conv

        resultado = self._crear_pestana_nueva()
        if resultado is None:
            return None

        hwnd_nueva, idx_nueva = resultado

        ok = self._navegar_a_raiz(hwnd_nueva, idx_nueva)
        if not ok:
            return None

        titulo_nueva = ""
        url_nueva = ""
        try:
            win = self._desktop.window(handle=hwnd_nueva)
            pestanas = claude.pestanas_de(win)
            if idx_nueva < len(pestanas):
                titulo_nueva = pestanas[idx_nueva].window_text()
            url_nueva = claude.leer_url(win)
        except Exception:
            pass

        conv = Conversacion(
            id=f"claude:{hwnd_nueva}:{idx_nueva}",
            proveedor="claude",
            es_controlada=True,
            hwnd=hwnd_nueva,
            tab_index=idx_nueva,
            tab_title=titulo_nueva,
            url=url_nueva,
        )
        return conv

    def nueva_conversacion(self) -> Optional[Conversacion]:
        """Crea una nueva conversación automáticamente."""
        if self._estado != EstadoIA.LISTO:
            return None

        conv = self._asignar_o_crear_pestana()
        if conv is None:
            return None

        self._conversaciones[conv.id] = conv
        return conv

    def listar_conversaciones(self) -> list[Conversacion]:
        """Retorna las conversaciones controladas."""
        return [c for c in self._conversaciones.values() if c.activa]

    def enviar_prompt(
        self, prompt: str, conversacion: Optional[Conversacion] = None, **kwargs
    ) -> RespuestaIA:
        """Envía un prompt a una conversación específica de Claude."""
        if self._estado != EstadoIA.LISTO:
            return RespuestaIA(
                exito=False,
                error="Claude no está inicializado. Llamá a iniciar() primero.",
                proveedor="claude",
            )

        if conversacion is None:
            activas = self.listar_conversaciones()
            if not activas:
                return RespuestaIA(
                    exito=False,
                    error="No hay conversaciones disponibles. Llamá a nueva_conversacion() primero.",
                    proveedor="claude",
                )
            conversacion = activas[0]

        self._asegurar_modulo()
        claude = self._claude
        config: ClaudeConfig = self.config
        hwnd = conversacion.hwnd

        try:
            claude.enfocar(hwnd)
            time.sleep(0.3)

            try:
                win = self._desktop.window(handle=hwnd)
                pestanas = claude.pestanas_de(win)
                if conversacion.tab_index < len(pestanas):
                    pestanas[conversacion.tab_index].select()
                    time.sleep(0.8)
            except Exception:
                pass

            win = self._desktop.window(handle=hwnd)

            entry = None
            final = time.time() + config.timeout_entry
            while time.time() < final:
                entry = claude.entry_de(win)
                if entry is not None:
                    break
                time.sleep(1)

            if entry is None:
                return RespuestaIA(
                    exito=False,
                    error="No se encontró el campo de entrada de Claude.",
                    proveedor="claude",
                )

            entry.set_focus()
            time.sleep(0.5)

            if not claude.pegar(prompt):
                return RespuestaIA(
                    exito=False,
                    error="No se pudo pegar el texto en el portapapeles.",
                    proveedor="claude",
                )

            from pywinauto.keyboard import send_keys
            send_keys("^v")
            time.sleep(0.9)
            send_keys("{ENTER}")
            time.sleep(2)

            anterior = None
            estable = 0
            respuesta = None
            final = time.time() + config.timeout_respuesta

            while time.time() < final:
                time.sleep(2)
                try:
                    win = self._desktop.window(handle=hwnd)
                    r = claude.ultima_respuesta(win)
                except Exception:
                    continue

                if r is None:
                    continue

                r_lower = r.strip().lower()

                if "mensaje contraído" in r_lower or "mensaje contraido" in r_lower:
                    anterior = None
                    estable = 0
                    continue

                if "límite de mensajes" in r_lower or "limite de mensajes" in r_lower:
                    try:
                        from pywinauto.keyboard import send_keys
                        send_keys("{TAB}{ENTER}")
                        time.sleep(2)
                    except Exception:
                        pass
                    return RespuestaIA(
                        exito=False,
                        error="Claude alcanzó su límite de mensajes. Se requiere plan premium.",
                        proveedor="claude",
                    )

                if "actualiza para seguir" in r_lower:
                    try:
                        from pywinauto.keyboard import send_keys
                        send_keys("{TAB}{ENTER}")
                        time.sleep(2)
                    except Exception:
                        pass
                    return RespuestaIA(
                        exito=False,
                        error="Claude alcanzó su límite de mensajes. Se requiere plan premium.",
                        proveedor="claude",
                    )

                if r == anterior:
                    estable += 1
                else:
                    estable = 0
                anterior = r

                if estable >= config.tiempo_estabilizacion and r:
                    respuesta = r
                    break

            if not respuesta:
                return RespuestaIA(
                    exito=False,
                    error="No se capturó la respuesta de Claude dentro del tiempo límite.",
                    proveedor="claude",
                )

            try:
                conversacion.url = claude.leer_url(win)
            except Exception:
                pass

            conversacion.registrar_mensaje("usuario", prompt)
            conversacion.registrar_mensaje("asistente", respuesta)

            return RespuestaIA(
                texto=respuesta,
                exito=True,
                proveedor="claude",
                modelo="claude-web",
                metadata={"conversacion_id": conversacion.id},
            )

        except Exception as e:
            return RespuestaIA(
                exito=False,
                error=f"Error durante la automatización: {e}",
                proveedor="claude",
            )

    def obtener_estado(self) -> EstadoIA:
        return self._estado

    def detener(self):
        """Libera referencias (no cierra Chrome ni las pestañas)."""
        self._hwnd_principal = None
        self._desktop = None
        self._estado = EstadoIA.DESCONOCIDO
