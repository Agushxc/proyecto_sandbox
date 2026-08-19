"""Logger para la integración OpenCode."""

import logging
from datetime import datetime


class OpenCodeLogger:
    """Logger con formato [OpenCode] para la integración."""

    def __init__(self, nombre: str = "OpenCode", nivel: int = logging.INFO):
        self.logger = logging.getLogger(nombre)
        self.logger.setLevel(nivel)

        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                "[%(asctime)s] [%(name)s] %(message)s",
                datefmt="%H:%M:%S",
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)

    def info(self, mensaje: str):
        self.logger.info(mensaje)

    def debug(self, mensaje: str):
        self.logger.debug(mensaje)

    def warning(self, mensaje: str):
        self.logger.warning(mensaje)

    def error(self, mensaje: str):
        self.logger.error(mensaje)

    def operacion(self, operacion: str, detalle: str = ""):
        """Log de una operación importante."""
        msg = f"[{operacion}]"
        if detalle:
            msg += f" {detalle}"
        self.info(msg)

    def ok(self, operacion: str, detalle: str = ""):
        """Log de operación exitosa."""
        msg = f"[{operacion}] OK"
        if detalle:
            msg += f" {detalle}"
        self.info(msg)

    def fallo(self, operacion: str, detalle: str = ""):
        """Log de operación fallida."""
        msg = f"[{operacion}] FAIL"
        if detalle:
            msg += f" {detalle}"
        self.error(msg)
