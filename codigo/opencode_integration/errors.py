"""Excepciones personalizadas para la integración OpenCode."""


class OpenCodeError(Exception):
    """Excepción base de la integración."""

    pass


class OpenCodeConnectionError(OpenCodeError):
    """Error de conexión con el servidor de OpenCode."""

    pass


class OpenCodeTimeoutError(OpenCodeError):
    """Timeout al esperar respuesta de OpenCode."""

    pass


class OpenCodeAPIError(OpenCodeError):
    """Error en la respuesta de la API."""

    def __init__(self, mensaje: str, status_code: int = 0, respuesta: str = ""):
        super().__init__(mensaje)
        self.status_code = status_code
        self.respuesta = respuesta


class OpenCodeSessionError(OpenCodeError):
    """Error relacionado con sesiones."""

    pass


class OpenCodeProcessError(OpenCodeError):
    """Error al iniciar/detener procesos de OpenCode."""

    pass
