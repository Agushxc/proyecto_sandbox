"""Pruebas de detección de estado de OpenCode."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from opencode_integration.config import OpenCodeConfig, EstadoOpenCode, ModoInicio
from opencode_integration.logger import OpenCodeLogger
from opencode_integration.state_detector import StateDetector

DIR_TEST = "C:\\Dev\\Pospro"
PASS = 0
FAIL = 0


def test(nombre, funcion):
    global PASS, FAIL
    try:
        resultado = funcion()
        if resultado:
            PASS += 1
            print(f"  OK {nombre}")
        else:
            FAIL += 1
            print(f"  FAIL {nombre}")
    except Exception as e:
        FAIL += 1
        print(f"  FAIL {nombre}: {e}")


def test_detector_con_puerto_real():
    """Prueba el detector contra el servidor real en puerto 4097."""
    print("\n=== DETECTOR: Puerto 4097 (servidor activo) ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST, puerto_api=4097)
    log = OpenCodeLogger(nivel=40)
    detector = StateDetector(config, log)

    resultado = detector.detectar()

    test("resultado tiene estado", lambda: resultado.estado is not None)
    test("resultado tiene procesos", lambda: isinstance(resultado.procesos_encontrados, list))
    test("resultado tiene servidor_http", lambda: resultado.servidor_http is not None)
    test("resultado tiene mensaje", lambda: isinstance(resultado.mensaje, str))

    # El servidor 4097 puede apuntar a cualquier dir (depende de quién lo inició)
    if resultado.servidor_http.disponible:
        test("servidor HTTP disponible", lambda: resultado.servidor_http.disponible)
        test("servidor HTTP tiene directorio", lambda: len(resultado.servidor_http.directorio) > 0)
        # El servidor 4097 puede o no apuntar a DIR_TEST
        if resultado.servidor_http.es_nuestro_directorio:
            test(
                "estado es TUI_CON_HTTP o SERVE_HEADLESS",
                lambda: resultado.estado in (EstadoOpenCode.TUI_CON_HTTP, EstadoOpenCode.SERVE_HEADLESS),
            )
        else:
            test(
                "estado es HTTP_OTRO_DIRECTORIO",
                lambda: resultado.estado == EstadoOpenCode.HTTP_OTRO_DIRECTORIO,
            )
    else:
        test("servidor no disponible (esperado si 4097 no corre)", lambda: True)


def test_detector_sin_servidor():
    """Prueba el detector con un puerto donde no hay servidor."""
    print("\n=== DETECTOR: Puerto 19999 (sin servidor) ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST, puerto_api=19999)
    log = OpenCodeLogger(nivel=40)
    detector = StateDetector(config, log)

    resultado = detector.detectar()

    test("servidor no disponible", lambda: not resultado.servidor_http.disponible)
    test(
        "estado es NINGUNO o TUI_SIN_HTTP",
        lambda: resultado.estado in (EstadoOpenCode.NINGUNO, EstadoOpenCode.TUI_SIN_HTTP),
    )


def test_detector_dir_diferente():
    """Prueba el detector apuntando a un directorio distinto al del servidor."""
    print("\n=== DETECTOR: Directorio diferente ===")
    config = OpenCodeConfig(
        directorio_trabajo="C:\\Windows", puerto_api=4097
    )
    log = OpenCodeLogger(nivel=40)
    detector = StateDetector(config, log)

    resultado = detector.detectar()

    if resultado.servidor_http.disponible:
        test(
            "servidor detecta dir diferente",
            lambda: not resultado.servidor_http.es_nuestro_directorio,
        )
        test(
            "estado es HTTP_OTRO_DIRECTORIO",
            lambda: resultado.estado == EstadoOpenCode.HTTP_OTRO_DIRECTORIO,
        )
    else:
        test("servidor no disponible (skip test dir diferente)", lambda: True)


def test_mensajes_claros():
    """Verifica que cada estado genera un mensaje informativo."""
    print("\n=== MENSAJES POR ESTADO ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST, puerto_api=4097)
    log = OpenCodeLogger(nivel=40)
    detector = StateDetector(config, log)

    resultado = detector.detectar()
    test("mensaje no vacío", lambda: len(resultado.mensaje) > 0)
    test("estado es un valor válido", lambda: isinstance(resultado.estado, EstadoOpenCode))


def test_clasificar_manualmente():
    """Prueba la clasificación con datos mock."""
    print("\n=== CLASIFICACIÓN MANUAL ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST, puerto_api=4097)
    log = OpenCodeLogger(nivel=40)
    detector = StateDetector(config, log)

    from opencode_integration.config import InfoServidor

    # Caso 1: Sin procesos, sin HTTP
    estado = detector._clasificar_estado([], InfoServidor())
    test("sin procesos, sin HTTP -> NINGUNO", lambda: estado == EstadoOpenCode.NINGUNO)

    # Caso 2: Sin procesos, HTTP en otro dir
    estado = detector._clasificar_estado(
        [], InfoServidor(disponible=True, es_nuestro_directorio=False, directorio="Otro")
    )
    test(
        "sin procesos, HTTP otro dir -> HTTP_OTRO_DIRECTORIO",
        lambda: estado == EstadoOpenCode.HTTP_OTRO_DIRECTORIO,
    )

    # Caso 3: TUI sin HTTP
    estado = detector._clasificar_estado(
        [{"pid": 1, "tiene_serve": False, "tiene_port": False, "puerto": 0, "cmdline": "opencode"}],
        InfoServidor(),
    )
    test(
        "TUI sin HTTP -> TUI_SIN_HTTP",
        lambda: estado == EstadoOpenCode.TUI_SIN_HTTP,
    )

    # Caso 4: Proceso con --port + HTTP en nuestro dir
    estado = detector._clasificar_estado(
        [{"pid": 1, "tiene_serve": False, "tiene_port": True, "puerto": 4097, "cmdline": "opencode --port 4097"}],
        InfoServidor(disponible=True, es_nuestro_directorio=True),
    )
    test(
        "TUI con port + HTTP nuestro -> TUI_CON_HTTP",
        lambda: estado == EstadoOpenCode.TUI_CON_HTTP,
    )

    # Caso 5: Proceso con serve + HTTP
    estado = detector._clasificar_estado(
        [{"pid": 1, "tiene_serve": True, "tiene_port": True, "puerto": 4097, "cmdline": "opencode serve --port 4097"}],
        InfoServidor(disponible=True, es_nuestro_directorio=True),
    )
    test(
        "serve + HTTP nuestro -> SERVE_HEADLESS",
        lambda: estado == EstadoOpenCode.SERVE_HEADLESS,
    )

    # Caso 6: HTTP en nuestro dir sin procesos (puede ser serve fantasma)
    estado = detector._clasificar_estado(
        [], InfoServidor(disponible=True, es_nuestro_directorio=True)
    )
    test(
        "sin procesos, HTTP nuestro -> SERVE_HEADLESS",
        lambda: estado == EstadoOpenCode.SERVE_HEADLESS,
    )

    # Caso 7: TUI sin HTTP + HTTP en otro dir
    estado = detector._clasificar_estado(
        [{"pid": 1, "tiene_serve": False, "tiene_port": False, "puerto": 0, "cmdline": "opencode"}],
        InfoServidor(disponible=True, es_nuestro_directorio=False, directorio="Otro"),
    )
    test(
        "TUI sin HTTP + HTTP otro dir -> HTTP_OTRO_DIRECTORIO",
        lambda: estado == EstadoOpenCode.HTTP_OTRO_DIRECTORIO,
    )


def test_config_modo_inicio():
    """Verifica los modos de inicio."""
    print("\n=== CONFIG: ModoInicio ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    test("modo default es AUTO", lambda: config.modo_inicio == ModoInicio.AUTO)

    config2 = OpenCodeConfig(directorio_trabajo=DIR_TEST, modo_inicio=ModoInicio.SERVE)
    test("modo SERVE", lambda: config2.modo_inicio == ModoInicio.SERVE)

    config3 = OpenCodeConfig(directorio_trabajo=DIR_TEST, modo_inicio=ModoInicio.TUI_CON_SERVIDOR)
    test("modo TUI_CON_SERVIDOR", lambda: config3.modo_inicio == ModoInicio.TUI_CON_SERVIDOR)


if __name__ == "__main__":
    print("=" * 60)
    print("PRUEBAS: DETECCIÓN DE ESTADO")
    print("=" * 60)

    test_detector_con_puerto_real()
    test_detector_sin_servidor()
    test_detector_dir_diferente()
    test_mensajes_claros()
    test_clasificar_manualmente()
    test_config_modo_inicio()

    print("\n" + "=" * 60)
    print(f"RESULTADO: {PASS} pasaron, {FAIL} fallaron")
    print("=" * 60)

    sys.exit(1 if FAIL > 0 else 0)
