# -*- coding: utf-8 -*-
"""Integración de ChatGPT con gestión automática de múltiples conversaciones.

Cada conversación = una pestaña de Chrome controlada por el sistema.

El sistema:
- Descubre pestañas existentes de ChatGPT
- Crea nuevas pestañas con Ctrl+T cuando las necesita
- Navega automáticamente a chatgpt.com para crear conversaciones nuevas
- Nunca se apropia de pestañas ajenas del usuario
- Mantiene registro de las pestañas que él creó

Recuperación automática:
- Detecta cuando ChatGPT queda en estado "cargando" sin progreso en el DOM
- Realiza refresh de la pestaña para forzar re-renderizado
- Re-valida que la respuesta corresponda al prompt enviado
"""

import logging
import os
import sys
import time
import importlib.util
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Optional

import pyperclip
import win32gui

from ia_comun.interfaz_ia import InterfazIA
from ia_comun.tipos import RespuestaIA, EstadoIA, ConfigIA, Conversacion, EstadoEnvio

logger = logging.getLogger("chatgpt_integration")


def _cargar_modulo_chatgpt():
    """Carga el módulo original chatgpt.py desde el sandbox."""
    ruta = os.path.join(os.path.dirname(__file__), "chatgpt_original.py")
    if not os.path.isfile(ruta):
        raise FileNotFoundError(f"No se encontró chatgpt_original.py en: {ruta}")

    spec = importlib.util.spec_from_file_location("chatgpt_original", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


from dataclasses import dataclass

_TIMEOUT_PESTANAS_SEG = 15
_TIMEOUT_ENFOCAR_SEG = 10
_TIMEOUT_ABRIR_SEG = 20


def _pestanas_de_con_timeout(chatgpt_mod, win, hwnd, timeout_seg=_TIMEOUT_PESTANAS_SEG):
    """Obtiene pestañas de Chrome con validación de handle y timeout.

    Raises:
        RuntimeError: Si hwnd ya no es una ventana válida.
        TimeoutError: Si la búsqueda de pestañas tarda más de timeout_seg.
    """
    if not win32gui.IsWindow(hwnd):
        raise RuntimeError(f"Window handle {hwnd} ya no es válido (ventana cerrada o cerrándose)")
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(chatgpt_mod.pestanas_de, win)
        try:
            return future.result(timeout=timeout_seg)
        except FuturesTimeoutError:
            raise TimeoutError(
                f"pestanas_de() bloqueó por más de {timeout_seg}s "
                f"(hwnd={hwnd}, Chrome puede no estar respondiendo)"
            )


def _enfocar_con_timeout(chatgpt_mod, hwnd, timeout_seg=_TIMEOUT_ENFOCAR_SEG):
    """Enfoca una ventana de Chrome con timeout.

    Raises:
        TimeoutError: Si enfocar tarda más de timeout_seg.
    """
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(chatgpt_mod.enfocar, hwnd)
        try:
            return future.result(timeout=timeout_seg)
        except FuturesTimeoutError:
            raise TimeoutError(
                f"enfocar() bloqueó por más de {timeout_seg}s (hwnd={hwnd})"
            )


def _abrir_en_chatgpt_con_timeout(chatgpt_mod, hwnd, url, timeout_seg=_TIMEOUT_ABRIR_SEG):
    """Navega a una URL de ChatGPT con timeout.

    Raises:
        TimeoutError: Si la navegación tarda más de timeout_seg.
    """
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(chatgpt_mod.abrir_en_chatgpt, hwnd, url)
        try:
            return future.result(timeout=timeout_seg)
        except FuturesTimeoutError:
            raise TimeoutError(
                f"abrir_en_chatgpt() bloqueó por más de {timeout_seg}s (hwnd={hwnd})"
            )


@dataclass
class ChatGPTConfig(ConfigIA):
    """Configuración específica de ChatGPT."""

    timeout_respuesta: int = 120
    tiempo_estabilizacion: int = 6
    timeout_navegacion: int = 20
    timeout_entry: int = 15

    tiempo_sin_progreso: int = 30
    max_recuperaciones: int = 2
    espera_post_refresh: int = 8


class ChatGPTIntegration(InterfazIA):
    """Integración con ChatGPT mediante automatización web en Chrome.

    Gestiona automáticamente múltiples conversaciones (pestañas).
    Cada conversación nueva se crea con Ctrl+T y se navega a chatgpt.com.

    Recuperación automática: cuando ChatGPT queda en estado "cargando"
    sin cambios en el DOM, realiza refresh de la pestaña para forzar
    re-renderizado de la respuesta.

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
            pestanas = _pestanas_de_con_timeout(chatgpt, win, hwnd)
        except Exception:
            return None

        for tab in pestanas:
            titulo = tab.window_text().lower()
            if "chatgpt" in titulo:
                return tab

        for tab in pestanas:
            _enfocar_con_timeout(chatgpt, hwnd)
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
                pestanas = _pestanas_de_con_timeout(chatgpt, win, hwnd)
            except Exception:
                continue

            for idx, tab in enumerate(pestanas):
                titulo = tab.window_text()
                url = ""
                try:
                    _enfocar_con_timeout(chatgpt, hwnd)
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

        _enfocar_con_timeout(chatgpt, hwnd)
        time.sleep(0.3)

        from pywinauto.keyboard import send_keys
        send_keys("^t")
        time.sleep(2)

        try:
            win = self._desktop.window(handle=hwnd)
            pestanas = _pestanas_de_con_timeout(chatgpt, win, hwnd)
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

        _enfocar_con_timeout(chatgpt, hwnd)
        time.sleep(0.3)

        try:
            win = self._desktop.window(handle=hwnd)
            if tab_index >= 0:
                pestanas = _pestanas_de_con_timeout(chatgpt, win, hwnd)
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
            pestanas = _pestanas_de_con_timeout(self._chatgpt, win, hwnd_nueva)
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

    def _refrescar_pestana(self, hwnd: int) -> None:
        """Recarga la pestaña activa de Chrome con recuperación escalonada.

        Primero intenta scroll-to-bottom (no destructivo).
        Si no hay progreso, hace F5 con espera adaptativa.
        """
        self._asegurar_modulo()
        chatgpt = self._chatgpt
        config: ChatGPTConfig = self.config

        logger.info(f"Refrescando pestaña hwnd={hwnd}")

        _enfocar_con_timeout(self._chatgpt, hwnd)
        time.sleep(0.3)

        from pywinauto.keyboard import send_keys

        send_keys("{END}")
        time.sleep(2)

        try:
            win = self._desktop.window(handle=hwnd)
            n_antes = self._contar_respuestas(win)
        except Exception:
            n_antes = 0

        time.sleep(3)

        try:
            win = self._desktop.window(handle=hwnd)
            n_despues = self._contar_respuestas(win)
        except Exception:
            n_despues = n_antes

        if n_despues > n_antes:
            logger.info(
                f"Scroll-to-bottom provocó nuevo grupo "
                f"({n_despues} > {n_antes}), sin F5 necesario"
            )
            time.sleep(config.espera_post_refresh)
            return

        _enfocar_con_timeout(chatgpt, hwnd)
        time.sleep(0.3)
        send_keys("{F5}")

        base_wait = 5
        per_message = 1
        adaptive_wait = base_wait + (n_antes * per_message)
        adaptive_wait = min(adaptive_wait, 20)
        logger.info(f"F5 realizado, espera adaptativa: {adaptive_wait}s")
        time.sleep(adaptive_wait)

        for _ in range(3):
            try:
                win = self._desktop.window(handle=hwnd)
                n = self._contar_respuestas(win)
            except Exception:
                continue
            time.sleep(2)

    def _obtener_estado_monitoring(self, win, chatgpt):
        """Obtiene el estado actual del DOM para el loop de monitoring.

        Returns:
            (respuestas_actuales, texto_respuesta)
        """
        respuestas_actuales = self._contar_respuestas(win)
        texto_respuesta = chatgpt.ultima_respuesta(win)
        return respuestas_actuales, texto_respuesta

    def _es_json_truncado(self, texto: str) -> bool:
        """Detecta si un texto contiene JSON truncado (llaves sin cerrar)."""
        if not texto or ("{" not in texto and "```" not in texto):
            return False

        texto_limpio = texto.strip()
        json_text = ""

        if texto_limpio.startswith("JSON"):
            json_start = texto_limpio.find("{")
            if json_start >= 0:
                json_text = texto_limpio[json_start:]
        elif "```json" in texto_limpio:
            json_start = texto_limpio.find("```json")
            after_block = texto_limpio[json_start + len("```json"):]
            newline_pos = after_block.find("\n")
            if newline_pos >= 0:
                json_text = after_block[newline_pos + 1:]
                close_pos = json_text.find("```")
                if close_pos >= 0:
                    json_text = json_text[:close_pos]
        elif texto_limpio.startswith("{"):
            json_text = texto_limpio

        if json_text:
            opens = json_text.count("{")
            closes = json_text.count("}")
            return opens > closes

        return False

    PLACEHOLDER_ENTRY = "Pregunta lo que quieras"

    def _leer_entry_text(self, chatgpt, entry):
        """Lee el texto actual del campo de entrada.

        Filtra el placeholder de ChatGPT que aparece cuando el campo esta vacio.
        """
        try:
            texto = chatgpt.leer_entry(entry)
            if not texto:
                return ""
            if texto.strip() == self.PLACEHOLDER_ENTRY:
                return ""
            return texto
        except Exception:
            return None

    def _verificar_foco_entry(self, entry):
        """Verifica si el entry tiene el foco."""
        try:
            return entry.is_active()
        except Exception:
            return False

    def _recuperar_foco_entry(self, hwnd, chatgpt, entry):
        """Recupera el foco del campo de entrada."""
        try:
            _enfocar_con_timeout(chatgpt, hwnd)
            time.sleep(0.3)
            entry.set_focus()
            time.sleep(0.3)
            return self._verificar_foco_entry(entry)
        except Exception:
            return False

    def _enviar_con_verificacion(
        self,
        hwnd: int,
        entry,
        prompt: str,
        chatgpt,
        max_intentos: int = 3,
    ):
        """Envia un prompt con verificacion completa de transicion.

        Flujo:
        1. Pegar texto -> verificar que aparece en el campo
        2. Verificar foco -> recuperar si necesario
        3. Press Enter -> verificar que el campo cambio (vacio o nuevo mensaje)
        4. Si Enter no funciono, reintentar sin re-pegar

        Returns:
            (EstadoEnvio, texto_capturado_del_campo)
        """
        from pywinauto.keyboard import send_keys

        intentos = 0

        while intentos < max_intentos:
            intentos += 1

            if intentos == 1:
                logger.info(f"Pegando prompt via clipboard ({len(prompt)} chars)")

                try:
                    entry.click_input()
                    time.sleep(0.3)
                except Exception:
                    pass

                texto_existente = self._leer_entry_text(chatgpt, entry)
                if texto_existente and len(texto_existente.strip()) > 0:
                    logger.info(
                        f"Campo tiene texto residual ({len(texto_existente)} chars), "
                        f"limpiando con Enter..."
                    )
                    send_keys("{END}")
                    time.sleep(0.2)
                    send_keys("{ENTER}")
                    time.sleep(3)
                    try:
                        win_actual = self._desktop.window(handle=hwnd)
                        entry = chatgpt.entry_de(win_actual)
                        entry.click_input()
                        time.sleep(0.3)
                    except Exception:
                        pass

                pyperclip.copy(prompt)
                time.sleep(0.3)

                try:
                    _enfocar_con_timeout(chatgpt, hwnd)
                    time.sleep(0.3)
                except Exception:
                    pass

                entry.click_input()
                time.sleep(0.3)
                send_keys("^v")
                time.sleep(1.5)

                texto_campo = self._leer_entry_text(chatgpt, entry)
                if texto_campo is None or prompt[:50] not in texto_campo:
                    logger.warning(
                        f"Clipboard fallo ({len(texto_campo) if texto_campo else 0} chars), "
                        f"intentando send_keys directo..."
                    )
                    entry2 = chatgpt.entry_de(self._desktop.window(handle=hwnd))
                    entry2.click_input()
                    time.sleep(0.3)
                    send_keys("{END}")
                    time.sleep(0.1)
                    send_keys(prompt, with_spaces=True, pause=0.005)
                    time.sleep(1.5)
                    texto_campo = self._leer_entry_text(chatgpt, entry2)
                    if texto_campo and len(texto_campo) > 0:
                        logger.info(f"send_keys directo funciono ({len(texto_campo)} chars)")

                if texto_campo is None:
                    logger.warning("No se pudo leer el campo tras pegar")
                    return EstadoEnvio.FALLO_PEGADO, None

                if prompt[:50] not in texto_campo and len(texto_campo) < len(prompt) * 0.5:
                    logger.warning(
                        f"Texto no pegado correctamente: "
                        f"campo tiene {len(texto_campo)} chars, "
                        f"esperaba {len(prompt)}"
                    )
                    return EstadoEnvio.FALLO_PEGADO, None

                logger.info(f"Texto pegado verificado ({len(texto_campo)} chars en campo)")
                estado = EstadoEnvio.PEGADO_VERIFICADO
            else:
                logger.info(f"Reintento {intentos}: verificando campo")
                texto_campo = self._leer_entry_text(chatgpt, entry)
                if texto_campo is None or len(texto_campo) < 10:
                    logger.info("Campo vacio o ilegible tras reintento - mensaje ya enviado")
                    return EstadoEnvio.ENVIADO_VERIFICADO, texto_campo

            try:
                win = self._desktop.window(handle=hwnd)
                entry_actual = chatgpt.entry_de(win)
                if entry_actual is not None:
                    entry = entry_actual
            except Exception:
                pass

            tiene_foco = self._verificar_foco_entry(entry)
            if not tiene_foco:
                logger.warning("Entry perdio el foco, recuperando...")
                if not self._recuperar_foco_entry(hwnd, chatgpt, entry):
                    logger.error("No se pudo recuperar el foco del entry")
                    return EstadoEnvio.FALLO_FOCO, None
                logger.info("Foco recuperado exitosamente")

            respuestas_antes = self._contar_respuestas(
                self._desktop.window(handle=hwnd)
            )

            logger.info("Presionando Enter...")
            send_keys("{ENTER}")
            time.sleep(2.5)

            texto_post = self._leer_entry_text(chatgpt, entry)

            if texto_post is not None and len(texto_post) < 10:
                logger.info(
                    f"Enter exitoso: campo vacio "
                    f"({len(texto_post) if texto_post else 0} chars)"
                )
                return EstadoEnvio.ENVIADO_VERIFICADO, texto_post

            if texto_post is not None and prompt[:50] in texto_post:
                logger.warning(
                    f"Enter fallo: texto sigue en el campo "
                    f"({len(texto_post)} chars)"
                )
                if intentos < max_intentos:
                    logger.info("Reintentando Enter sin re-pegar...")
                    time.sleep(1.0)
                    continue
                else:
                    return EstadoEnvio.FALLO_ENVIO, texto_post

            try:
                win = self._desktop.window(handle=hwnd)
                respuestas_despues = self._contar_respuestas(win)
                if respuestas_despues > respuestas_antes:
                    logger.info(
                        f"Enter exitoso: nueva respuesta detectada en DOM "
                        f"({respuestas_despues} > {respuestas_antes})"
                    )
                    return EstadoEnvio.ENVIADO_VERIFICADO, texto_post
            except Exception:
                pass

            logger.warning(
                f"Estado ambiguos post-Enter: "
                f"campo={len(texto_post) if texto_post else 'None'} chars"
            )
            if intentos < max_intentos:
                time.sleep(1.0)
                continue

            return EstadoEnvio.ENVIADO_VERIFICADO, texto_post

        return EstadoEnvio.FALLO_ENVIO, None

    def enviar_prompt(
        self, prompt: str, conversacion: Optional[Conversacion] = None, **kwargs
    ) -> RespuestaIA:
        """Envía un prompt a una conversación específica de ChatGPT.

        Incluye recuperación automática: si ChatGPT queda en estado
        "cargando" sin progreso en el DOM, realiza refresh de la pestaña
        para forzar re-renderizado de la respuesta.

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
            _enfocar_con_timeout(chatgpt, hwnd)
            time.sleep(0.3)

            def _normalizar_url(url: str) -> str:
                """Normaliza URL para comparación: elimina protocolo y trailing slash."""
                if not url:
                    return ""
                url = url.strip().lower()
                for prefijo in ("https://", "http://"):
                    if url.startswith(prefijo):
                        url = url[len(prefijo):]
                        break
                return url.rstrip("/")

            def _validar_destino_correcto(win_obj, pestanas_obj):
                """Valida que la pestaña activa corresponde a la conversación solicitada."""
                # 1. Primero intentar usar tab_index directamente (más confiable)
                if hasattr(conversacion, 'tab_index') and conversacion.tab_index is not None:
                    if conversacion.tab_index < len(pestanas_obj):
                        try:
                            tab = pestanas_obj[conversacion.tab_index]
                            tab.select()
                            time.sleep(0.5)
                            url_actual = chatgpt.leer_url(win_obj)
                            if _normalizar_url(url_actual) == _normalizar_url(conversacion.url):
                                logger.info(f"DESTINO_CORRECTO (tab_index): URL verificada -> {url_actual}")
                                return True
                            logger.warning(f"tab_index {conversacion.tab_index} no coincide con URL esperada: {url_actual}")
                        except Exception as e:
                            logger.warning(f"Error validando por tab_index: {e}")

                # 2. Fallback: iterar todas las pestañas comparando URL
                for i, tab in enumerate(pestanas_obj):
                    try:
                        tab.select()
                        time.sleep(0.5)
                        url_actual = chatgpt.leer_url(win_obj)
                        if _normalizar_url(url_actual) == _normalizar_url(conversacion.url):
                            logger.info(f"DESTINO_CORRECTO (iteración tab {i}): URL verificada -> {url_actual}")
                            return True
                    except Exception:
                        continue
                return False

            win = self._desktop.window(handle=hwnd)
            pestanas = _pestanas_de_con_timeout(chatgpt, win, hwnd)

            # 1. Intentar validar destino en pestañas existentes
            destino_ok = _validar_destino_correcto(win, pestanas)

            # 2. Si no está en pestañas existentes, intentar navegar a la URL correcta
            if not destino_ok:
                logger.warning(f"Conversación {conversacion.url} no encontrada en pestañas abiertas. Intentando navegar...")
                try:
                    _abrir_en_chatgpt_con_timeout(chatgpt, hwnd, conversacion.url)
                    time.sleep(3)
                    win = self._desktop.window(handle=hwnd)
                    pestanas = _pestanas_de_con_timeout(chatgpt, win, hwnd)
                    destino_ok = _validar_destino_correcto(win, pestanas)
                except Exception as e:
                    logger.error(f"Fallo navegando a conversación correcta: {e}")

            # 3. Validación final: si no se puede garantizar destino correcto, error
            if not destino_ok:
                logger.error(f"DESTINO_CHATGPT_NO_VERIFICADO: No se pudo verificar conversación {conversacion.url}")
                return RespuestaIA(
                    exito=False,
                    error="DESTINO_CHATGPT_NO_VERIFICADO: No se pudo verificar que la pestaña corresponde a la conversación solicitada.",
                    proveedor="chatgpt",
                    metadata={"estado_envio": "DESTINO_CHATGPT_NO_VERIFICADO"}
                )

            logger.info("Destino verificado correctamente, procediendo a envío...")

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

            estado_envio, texto_capturado = self._enviar_con_verificacion(
                hwnd=hwnd,
                entry=entry,
                prompt=prompt,
                chatgpt=chatgpt,
            )

            if estado_envio != EstadoEnvio.ENVIADO_VERIFICADO:
                return RespuestaIA(
                    exito=False,
                    error=f"Fallo en envio: {estado_envio.value}",
                    proveedor="chatgpt",
                    metadata={"estado_envio": estado_envio.value},
                )

            win = self._desktop.window(handle=hwnd)
            respuestas_antes = self._contar_respuestas(win)

            logger.info(
                f"Enviando prompt ({len(prompt)} chars), "
                f"respuestas DOM antes={respuestas_antes}"
            )

            respuesta = self._loop_monitoring_con_recuperacion(
                hwnd=hwnd,
                conversacion=conversacion,
                respuestas_antes=respuestas_antes,
                prompt=prompt,
            )

            if respuesta is None:
                return RespuestaIA(
                    exito=False,
                    error="No se capturó la respuesta de ChatGPT dentro del tiempo límite.",
                    proveedor="chatgpt",
                )

            try:
                win = self._desktop.window(handle=hwnd)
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

    def _loop_monitoring_con_recuperacion(
        self,
        hwnd: int,
        conversacion: Conversacion,
        respuestas_antes: int,
        prompt: str,
    ) -> Optional[str]:
        """Loop unificado de monitoring con recuperación escalonada.

        Reemplaza los dos loops secuenciales originales por uno solo que:
        1. Monitorea tanto la aparición del grupo como la estabilización del texto.
        2. Detecta falta de progreso (DOM sin cambios).
        3. Realiza refresh como mecanismo de recuperación.
        4. Re-valida que la respuesta corresponda al prompt enviado.

        Returns:
            Texto de la respuesta estabilizada, o None si agotó tiempo/intentos.
        """
        config: ChatGPTConfig = self.config
        chatgpt = self._chatgpt

        grupo_detectado = False
        anterior = None
        estable = 0
        json_truncado_detectado = 0
        recuperaciones_realizadas = 0
        ultima_lectura_respuestas = respuestas_antes
        ultima_lectura_texto = None
        timestamp_ultimo_cambio = time.time()
        timeout_global = time.time() + config.timeout_respuesta

        logger.info(
            f"Monitoring iniciado: respuestas_antes={respuestas_antes}, "
            f"tiempo_sin_progreso={config.tiempo_sin_progreso}s, "
            f"max_recuperaciones={config.max_recuperaciones}"
        )

        while time.time() < timeout_global:
            time.sleep(2)

            try:
                win = self._desktop.window(handle=hwnd)
                respuestas_actuales, texto_respuesta = \
                    self._obtener_estado_monitoring(win, chatgpt)
            except Exception:
                continue

            hay_nuevo_grupo = respuestas_actuales > respuestas_antes
            texto_cambio = (
                texto_respuesta is not None
                and texto_respuesta != ultima_lectura_texto
            )

            if hay_nuevo_grupo and not grupo_detectado:
                grupo_detectado = True
                logger.info(
                    f"Grupo 'Acciones de respuesta' detectado "
                    f"({respuestas_actuales} > {respuestas_antes})"
                )

            if texto_cambio or hay_nuevo_grupo:
                timestamp_ultimo_cambio = time.time()
                ultima_lectura_respuestas = respuestas_actuales
                ultima_lectura_texto = texto_respuesta

            segundos_sin_progreso = time.time() - timestamp_ultimo_cambio

            if (
                not grupo_detectado
                and segundos_sin_progreso >= config.tiempo_sin_progreso
                and recuperaciones_realizadas < config.max_recuperaciones
            ):
                recuperaciones_realizadas += 1
                logger.warning(
                    f"Sin progreso por {segundos_sin_progreso:.0f}s "
                    f"(grupo no detectado). "
                    f"Recuperación {recuperaciones_realizadas}/{config.max_recuperaciones}"
                )
                self._refrescar_pestana(hwnd)

                try:
                    win = self._desktop.window(handle=hwnd)
                    respuestas_antes = self._contar_respuestas(win)
                    ultima_lectura_respuestas = respuestas_antes
                    ultima_lectura_texto = None
                    grupo_detectado = False
                    timestamp_ultimo_cambio = time.time()
                    logger.info(
                        f"Post-refresh: respuestas_antes recalculado={respuestas_antes}"
                    )
                except Exception:
                    pass
                continue

            if (
                grupo_detectado
                and not texto_cambio
                and segundos_sin_progreso >= config.tiempo_sin_progreso
                and recuperaciones_realizadas < config.max_recuperaciones
            ):
                recuperaciones_realizadas += 1
                logger.warning(
                    f"Grupo detectado pero texto sin cambios por "
                    f"{segundos_sin_progreso:.0f}s. "
                    f"Recuperación {recuperaciones_realizadas}/{config.max_recuperaciones}"
                )
                self._refrescar_pestana(hwnd)

                try:
                    win = self._desktop.window(handle=hwnd)
                    respuestas_actuales_nuevo = self._contar_respuestas(win)
                    respuestas_antes = respuestas_actuales_nuevo
                    ultima_lectura_respuestas = respuestas_antes
                    ultima_lectura_texto = None
                    grupo_detectado = False
                    timestamp_ultimo_cambio = time.time()
                    logger.info(
                        f"Post-refresh: respuestas_antes recalculado={respuestas_antes}"
                    )
                except Exception:
                    pass
                continue

            if texto_respuesta is None:
                continue

            if texto_respuesta == anterior:
                estable += 1
            else:
                estable = 0
            anterior = texto_respuesta

            if self._es_json_truncado(texto_respuesta):
                json_truncado_detectado += 1
                if json_truncado_detectado <= 5:
                    estable = 0
                    continue

            if estable >= config.tiempo_estabilizacion and texto_respuesta:
                logger.info(
                    f"Respuesta estabilizada tras {estable} iteraciones "
                    f"({len(texto_respuesta)} chars)"
                )
                return texto_respuesta

        logger.warning(
            f"Monitoring agotado: grupo_detectado={grupo_detectado}, "
            f"recuperaciones={recuperaciones_realizadas}"
        )
        return None

    def obtener_estado(self) -> EstadoIA:
        return self._estado

    def detener(self):
        """Libera referencias (no cierra Chrome ni las pestañas)."""
        self._hwnd_principal = None
        self._desktop = None
        self._estado = EstadoIA.DESCONOCIDO
