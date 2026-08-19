"""Cliente HTTP para la API de OpenCode."""

import json
import urllib.request
import urllib.error
from typing import Any, Optional

from .config import OpenCodeConfig
from .logger import OpenCodeLogger
from .errors import OpenCodeConnectionError, OpenCodeAPIError, OpenCodeTimeoutError


class APIClient:
    """Cliente HTTP para comunicarse con la API de OpenCode."""

    def __init__(self, config: OpenCodeConfig, log: OpenCodeLogger):
        self.config = config
        self.log = log

    def get(self, path: str, timeout: int = 0) -> dict:
        """Realiza un GET a la API."""
        if not timeout:
            timeout = self.config.timeoutConexion
        return self._request("GET", path, timeout=timeout)

    def post(self, path: str, body: Any = None, timeout: int = 0) -> dict:
        """Realiza un POST a la API."""
        if not timeout:
            timeout = self.config.timeoutConexion
        return self._request("POST", path, body=body, timeout=timeout)

    def delete(self, path: str, timeout: int = 0) -> dict:
        """Realiza un DELETE a la API."""
        if not timeout:
            timeout = self.config.timeoutConexion
        return self._request("DELETE", path, timeout=timeout)

    def health_check(self) -> bool:
        """Verifica si el servidor está vivo."""
        try:
            result = self.get("/api/health")
            return result.get("healthy", False)
        except OpenCodeError:
            return False

    def _request(
        self,
        method: str,
        path: str,
        body: Any = None,
        timeout: int = 5,
    ) -> dict:
        """Ejecuta una petición HTTP."""
        url = f"{self.config.base_url}{path}"

        headers = {"Content-Type": "application/json"}
        data = None

        if body is not None:
            data = json.dumps(body).encode("utf-8")

        self.log.debug(f"HTTP {method} {url}")

        try:
            req = urllib.request.Request(
                url, data=data, headers=headers, method=method
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 204:
                    return {}

                content_type = resp.headers.get("Content-Type", "")

                if "application/json" not in content_type:
                    body_raw = resp.read().decode("utf-8")
                    if not body_raw.strip():
                        return {}
                    raise OpenCodeAPIError(
                        f"Respuesta no-JSON de {path}: Content-Type={content_type}",
                        status_code=resp.status,
                    )

                raw = resp.read().decode("utf-8")
                if not raw.strip():
                    return {}

                result = json.loads(raw)
                self.log.debug(f"HTTP {resp.status} OK ({len(raw)} bytes)")
                return result

        except urllib.error.HTTPError as e:
            error_body = ""
            try:
                error_body = e.read().decode("utf-8")
            except Exception:
                pass
            raise OpenCodeAPIError(
                f"HTTP {e.code} en {path}: {e.reason}",
                status_code=e.code,
                respuesta=error_body,
            ) from e

        except urllib.error.URLError as e:
            raise OpenCodeConnectionError(
                f"No se pudo conectar a {url}: {e.reason}"
            ) from e

        except TimeoutError:
            raise OpenCodeTimeoutError(
                f"Timeout al conectar con {url} (timeout={timeout}s)"
            )

        except json.JSONDecodeError as e:
            raise OpenCodeAPIError(
                f"JSON inválido en respuesta de {path}",
                respuesta=str(e),
            ) from e
