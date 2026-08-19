"""OpenCode Integration - Control modular de OpenCode desde Python."""

from .controller import OpenCodeController
from .config import OpenCodeConfig, EstadoOpenCode, ModoInicio, InfoServidor
from .state_detector import ResultadoDeteccion
from .errors import OpenCodeError, OpenCodeConnectionError, OpenCodeTimeoutError

__all__ = [
    "OpenCodeController",
    "OpenCodeConfig",
    "EstadoOpenCode",
    "ModoInicio",
    "InfoServidor",
    "ResultadoDeteccion",
    "OpenCodeError",
    "OpenCodeConnectionError",
    "OpenCodeTimeoutError",
]
