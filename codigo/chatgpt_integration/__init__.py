# -*- coding: utf-8 -*-
"""Integración de ChatGPT con gestión automática de múltiples conversaciones.

Cada conversación = una pestaña de Chrome controlada por el sistema.

El sistema:
- Descubre pestañas existentes de ChatGPT
- Crea nuevas pestañas con Ctrl+T cuando las necesita
- Navega automáticamente a chatgpt.com para crear conversaciones nuevas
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


def _cargar_modulo_chatgpt():
    """Carga el módulo original chatgpt.py desde su ubicación."""
    ruta = os.path.join(
        r"C:\toma de decisiones por 3 ias\automatizando",
        "chatgpt.py",
    )
    if not os.path.isfile(ruta):
        raise FileNotFoundError(f"No se encontró chatgpt.py en: {ruta}")

    spec = importlib.util.spec_from_file_location("chatgpt_original", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


from dataclasses import dataclass


@dataclass
class ChatGPTConfig(ConfigIA):
    """Configuración específica de ChatGPT."""

    timeout_respuesta: int = 120
    tiempo_estabilizacion: int = 6
    timeout_navegacion: int = 20
    timeout_entry: int = 15


class ChatGPTIntegration(InterfazIA):
    """Integración con ChatGPT mediante automatización web en Chrome.

    Gestiona automáticamente múltiples conversaciones (pestañas).
    Cada conversación nueva se crea con Ctrl+T y se navega a chatgpt.com.

    Uso:
        chatgpt = ChatGPTIntegration()
        chatgpt.iniciar()
        conv = chatgpt.nueva_conversacion()
        respuesta = chatgpt.enviar_prompt("¿Qué es Python?", conversacion=conv)
    """

    URL_RAIZ = "https://chatgpt.com"

    def __init__(self, config: Optional[ChatGPTConfig] = None):
        config = config or ChatGPTConfig(nombre="chatgpt")
        super().__init__(config)
        self._chatgpt = None
        self._desktop = None
        self._estado = EstadoIA.DESCONOCIDO
        self._conversaciones: dict[str, Conversacion] = {}
        self._hwnd_principal: Optional[int] = None

    @property
    def nombre(self) -> str:
        return "chatgpt"

    @property
    def requiere_navegador(self) -> bool:
        return True

    def _asegurar_modulo(self):
        if self._chatgpt is None:
            self._chatgpt = _cargar_modulo_chatgpt()

    def _contar_respuestas(self, win) -> int:
        """Cuenta el número de grupos 'Acciones de respuesta' visibles."""
        chatgpt = self._chatgpt
        try:
            els = chatgpt.walk(win, lambda e: True)
            return sum(
                1 for e in els
                if chatgpt._ct(e) == "Group"
                and "Acciones de respuesta" in chatgpt._nombre(e)
            )
        except Exception:
            return 0

    def _asegurar_desktop(self):
        if self._desktop is None:
            from pywinauto import Desktop
            self._desktop = Desktop(backend="uia")

    def iniciar(self) -> bool:
        """Detecta Chrome y encuentra al menos una pestaña de ChatGPT.

        Almacena el hwnd de la primera ventana de Chrome encontrada
        para usarla como base al crear nuevas pestañas.
        """
        self._asegurar_modulo()
        chatgpt = self._chatgpt

        if not chatgpt.chrome_en_ejecucion():
            ok, _ = chatgpt.abrir_chrome()
            if not ok:
                self._estado = EstadoIA.ERROR
                return False
            time.sleep(5)

        ventanas = chatgpt.ventanas_chrome()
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

    def _encontrar_pestana_chatgpt(self, hwnd: int) -> Optional[object]:
        """Busca una pestaña de ChatGPT en una ventana de Chrome."""
        self._asegurar_modulo()
        chatgpt = self._chatgpt

        try:
            win = self._desktop.window(handle=hwnd)
            pestanas = chatgpt.pestanas_de(win)
        except Exception:
            return None

        for tab in pestanas:
            titulo = tab.window_text().lower()
            if "chatgpt" in titulo:
                return tab

        for tab in pestanas:
            chatgpt.enfocar(hwnd)
            try:
                tab.select()
            except Exception:
                try:
                    tab.click_input()
                except Exception:
                    continue
            time.sleep(0.8)

            try:
                url = chatgpt.leer_url(win)
                if chatgpt.url_es_chatgpt(url):
                    return tab
            except Exception:
                continue

        return None

    def _obtener_todas_las_pestanas(self) -> list[tuple[int, int, str, str]]:
        """Retorna todas las pestañas de ChatGPT encontradas.

        Returns:
            Lista de (hwnd, tab_index, tab_title, url_actual).
        """
        self._asegurar_modulo()
        chatgpt = self._chatgpt
        resultado = []

        ventanas = chatgpt.ventanas_chrome()
        for hwnd, _ in ventanas:
            try:
                win = self._desktop.window(handle=hwnd)
                pestanas = chatgpt.pestanas_de(win)
            except Exception:
                continue

            for idx, tab in enumerate(pestanas):
                titulo = tab.window_text()
                url = ""
                try:
                    chatgpt.enfocar(hwnd)
                    tab.select()
                    time.sleep(0.5)
                    url = chatgpt.leer_url(win)
                except Exception:
                    pass

                es_chatgpt = False
                if url:
                    es_chatgpt = chatgpt.url_es_chatgpt(url)
                else:
                    es_chatgpt = "chatgpt" in titulo.lower()

                if es_chatgpt:
                    resultado.append((hwnd, idx, titulo, url))

        return resultado

    def _crear_pestana_nueva(self) -> Optional[tuple[int, int]]:
        """Crea una nueva pestaña con Ctrl+T y la deja lista.

        Returns:
            (hwnd, tab_index) de la nueva pestaña, o None si falló.
        """
        if self._hwnd_principal is None:
            return None

        self._asegurar_modulo()
        chatgpt = self._chatgpt
        hwnd = self._hwnd_principal

        chatgpt.enfocar(hwnd)
        time.sleep(0.3)

        from pywinauto.keyboard import send_keys
        send_keys("^t")
        time.sleep(2)

        try:
            win = self._desktop.window(handle=hwnd)
            pestanas = chatgpt.pestanas_de(win)
            if pestanas:
                nueva_tab = pestanas[-1]
                nueva_tab.select()
                time.sleep(0.5)
                return (hwnd, len(pestanas) - 1)
        except Exception:
            pass

        return None

    def _navegar_a_raiz(self, hwnd: int, tab_index: int = -1) -> bool:
        """Navega una pestaña a chatgpt.com (raíz) para crear conversación nueva.

        Args:
            hwnd: Handle de la ventana de Chrome.
            tab_index: Índice de la pestaña (-1 = usar la activa).

        Returns:
            True si la navegación fue exitosa.
        """
        self._asegurar_modulo()
        chatgpt = self._chatgpt
        config: ChatGPTConfig = self.config

        chatgpt.enfocar(hwnd)
        time.sleep(0.3)

        try:
            win = self._desktop.window(handle=hwnd)
            if tab_index >= 0:
                pestanas = chatgpt.pestanas_de(win)
                if tab_index < len(pestanas):
                    pestanas[tab_index].select()
                    time.sleep(0.8)
        except Exception:
            pass

        from pywinauto.keyboard import send_keys

        om = None
        try:
            win = self._desktop.window(handle=hwnd)
            om = chatgpt.omnibox_de(win)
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
                url = chatgpt.leer_url(win)
            except Exception:
                url = ""
            if url and chatgpt.url_es_chatgpt(url) and "/c/" not in url:
                return True
            time.sleep(1)

        return False

    def _asignar_o_crear_pestana(self) -> Optional[Conversacion]:
        """Crea una nueva pestaña y la navega a chatgpt.com para conversación limpia.

        Siempre crea una pestaña nueva con Ctrl+T y navega a chatgpt.com
        para garantizar una conversación completamente nueva.
        """
        resultado = self._crear_pestana_nueva()
        if resultado is None:
            return None

        hwnd_nueva, idx_nueva = resultado

        ok = self._navegar_a_raiz(hwnd_nueva, idx_nueva)
        if not ok:
            return None

        time.sleep(3)

        titulo_nueva = ""
        url_nueva = ""
        try:
            win = self._desktop.window(handle=hwnd_nueva)
            pestanas = self._chatgpt.pestanas_de(win)
            if idx_nueva < len(pestanas):
                titulo_nueva = pestanas[idx_nueva].window_text()
            url_nueva = self._chatgpt.leer_url(win)
        except Exception:
            pass

        conv = Conversacion(
            id=f"chatgpt:{hwnd_nueva}:{idx_nueva}",
            proveedor="chatgpt",
            es_controlada=True,
            hwnd=hwnd_nueva,
            tab_index=idx_nueva,
            tab_title=titulo_nueva,
            url=url_nueva,
        )
        return conv

    def nueva_conversacion(self) -> Optional[Conversacion]:
        """Crea una nueva conversación automáticamente.

        Busca una pestaña sin asignar o crea una nueva con Ctrl+T,
        la navega a chatgpt.com, y la registra internamente.
        """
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
        """Envía un prompt a una conversación específica de ChatGPT.

        Args:
            prompt: Texto a enviar.
            conversacion: La conversación destino. Si es None, usa la primera activa.

        Returns:
            RespuestaIA con la respuesta.
        """
        if self._estado != EstadoIA.LISTO:
            return RespuestaIA(
                exito=False,
                error="ChatGPT no está inicializado. Llamá a iniciar() primero.",
                proveedor="chatgpt",
            )

        if conversacion is None:
            activas = self.listar_conversaciones()
            if not activas:
                return RespuestaIA(
                    exito=False,
                    error="No hay conversaciones disponibles. Llamá a nueva_conversacion() primero.",
                    proveedor="chatgpt",
                )
            conversacion = activas[0]

        self._asegurar_modulo()
        chatgpt = self._chatgpt
        config: ChatGPTConfig = self.config
        hwnd = conversacion.hwnd

        try:
            chatgpt.enfocar(hwnd)
            time.sleep(0.3)

            try:
                win = self._desktop.window(handle=hwnd)
                pestanas = chatgpt.pestanas_de(win)

                tab_encontrada = False
                for tab in pestanas:
                    try:
                        tab.select()
                        time.sleep(0.3)
                        url_actual = chatgpt.leer_url(win)
                        if url_actual and conversacion.url and url_actual.rstrip("/") == conversacion.url.rstrip("/"):
                            tab_encontrada = True
                            break
                    except Exception:
                        continue

                if not tab_encontrada:
                    if conversacion.tab_index < len(pestanas):
                        pestanas[conversacion.tab_index].select()
                        time.sleep(0.8)
            except Exception:
                pass

            win = self._desktop.window(handle=hwnd)

            entry = None
            final = time.time() + config.timeout_entry
            while time.time() < final:
                entry = chatgpt.entry_de(win)
                if entry is not None:
                    break
                time.sleep(1)

            if entry is None:
                return RespuestaIA(
                    exito=False,
                    error="No se encontró el campo de entrada de ChatGPT.",
                    proveedor="chatgpt",
                )

            entry.set_focus()
            time.sleep(0.5)

            if not chatgpt.pegar(prompt):
                return RespuestaIA(
                    exito=False,
                    error="No se pudo pegar el texto en el portapapeles.",
                    proveedor="chatgpt",
                )

            from pywinauto.keyboard import send_keys

            win = self._desktop.window(handle=hwnd)
            respuestas_antes = self._contar_respuestas(win)

            send_keys("^v")
            time.sleep(0.9)
            send_keys("{ENTER}")
            time.sleep(2)

            timeout_nueva = time.time() + config.timeout_respuesta
            while time.time() < timeout_nueva:
                time.sleep(2)
                try:
                    win = self._desktop.window(handle=hwnd)
                    respuestas_actuales = self._contar_respuestas(win)
                except Exception:
                    continue
                if respuestas_actuales > respuestas_antes:
                    break

            anterior = None
            estable = 0
            respuesta = None
            final = time.time() + config.timeout_respuesta
            json_truncado_detectado = 0

            while time.time() < final:
                time.sleep(2)
                try:
                    win = self._desktop.window(handle=hwnd)
                    r = chatgpt.ultima_respuesta(win)
                except Exception:
                    continue

                if r is None:
                    continue

                if r == anterior:
                    estable += 1
                else:
                    estable = 0
                anterior = r

                if r and ("{" in r or "```" in r):
                    texto_limpio = r.strip()
                    if texto_limpio.startswith("JSON"):
                        json_start = texto_limpio.find("{")
                        if json_start >= 0:
                            json_text = texto_limpio[json_start:]
                        else:
                            json_text = ""
                    elif "```json" in texto_limpio:
                        import re
                        m = re.search(r"```json\s*\n(.*?)", texto_limpio, re.DOTALL)
                        json_text = m.group(1) if m else ""
                    elif texto_limpio.startswith("{"):
                        json_text = texto_limpio
                    else:
                        json_text = ""

                    if json_text:
                        opens = json_text.count("{")
                        closes = json_text.count("}")
                        if opens > closes:
                            json_truncado_detectado += 1
                            if json_truncado_detectado <= 5:
                                estable = 0
                                continue

                if estable >= config.tiempo_estabilizacion and r:
                    respuesta = r
                    break

            if not respuesta:
                return RespuestaIA(
                    exito=False,
                    error="No se capturó la respuesta de ChatGPT dentro del tiempo límite.",
                    proveedor="chatgpt",
                )

            try:
                conversacion.url = chatgpt.leer_url(win)
            except Exception:
                pass

            conversacion.registrar_mensaje("usuario", prompt)
            conversacion.registrar_mensaje("asistente", respuesta)

            return RespuestaIA(
                texto=respuesta,
                exito=True,
                proveedor="chatgpt",
                modelo="chatgpt-web",
                metadata={"conversacion_id": conversacion.id},
            )

        except Exception as e:
            return RespuestaIA(
                exito=False,
                error=f"Error durante la automatización: {e}",
                proveedor="chatgpt",
            )

    def obtener_estado(self) -> EstadoIA:
        return self._estado

    def detener(self):
        """Libera referencias (no cierra Chrome ni las pestañas)."""
        self._hwnd_principal = None
        self._desktop = None
        self._estado = EstadoIA.DESCONOCIDO
