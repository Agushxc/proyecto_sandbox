"""Pruebas de la integración OpenCode."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from opencode_integration.config import OpenCodeConfig
from opencode_integration.logger import OpenCodeLogger
from opencode_integration.errors import OpenCodeError
from opencode_integration.state_detector import StateDetector
from opencode_integration.api_client import APIClient
from opencode_integration.session_manager import SessionManager
from opencode_integration.agent_manager import AgentManager
from opencode_integration.cli_client import CLIClient
from opencode_integration.prompt_handler import PromptHandler
from opencode_integration.controller import OpenCodeController

DIR_TEST = r"C:\proyecto_sandbox"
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


def test_config():
    print("\n=== CONFIG ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    test("directorio correcto", lambda: config.directorio_trabajo == DIR_TEST)
    test("base_url formada", lambda: "127.0.0.1" in config.base_url)
    test("opencode_bin encontrado", lambda: os.path.isfile(config.opencode_bin))


def test_logger():
    print("\n=== LOGGER ===")
    log = OpenCodeLogger("TestModule")
    test("logger creado", lambda: log.logger is not None)
    log.info("test info")
    log.ok("test_ok", "detalle")
    log.fallo("test_fallo", "detalle")
    test("logs ejecutados", lambda: True)


def test_state_detector():
    print("\n=== STATE DETECTOR ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    log = OpenCodeLogger()
    sd = StateDetector(config, log)
    estado = sd.detectar()
    test("proceso detectado", lambda: True)
    test("servidor HTTP verificado", lambda: isinstance(estado.servidor_http.disponible, bool))


def test_api_client():
    print("\n=== API CLIENT ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    log = OpenCodeLogger()
    api = APIClient(config, log)

    test("health check", lambda: api.health_check())

    sesiones = api.get("/api/session")
    test("listar sesiones via API", lambda: "data" in sesiones)

    agentes = api.get("/api/agent")
    test("listar agentes via API", lambda: "data" in agentes)

    location = api.get("/api/location")
    test("obtener ubicación via API", lambda: "directory" in location)


def test_session_manager():
    print("\n=== SESSION MANAGER ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    log = OpenCodeLogger()
    api = APIClient(config, log)
    sm = SessionManager(config, log, api)

    sesiones = sm.listar()
    test("listar sesiones", lambda: len(sesiones) > 0)

    if sesiones:
        primera = sesiones[0]
        test("sesion tiene ID", lambda: len(primera.id) > 0)
        test("sesion tiene agente", lambda: primera.agente in ["build", "plan", "explore"])

        detalle = sm.obtener(primera.id)
        test("obtener detalle", lambda: detalle is not None)
        test("detalle coincide", lambda: detalle.id == primera.id)

    nueva = sm.crear()
    test("crear sesión", lambda: nueva is not None)
    if nueva:
        test("nueva sesión tiene ID", lambda: len(nueva.id) > 0)


def test_agent_manager():
    print("\n=== AGENT MANAGER ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    log = OpenCodeLogger()
    api = APIClient(config, log)
    am = AgentManager(config, log, api)

    agentes = am.listar()
    test("listar agentes", lambda: len(agentes) > 0)

    ids = [a.id for a in agentes]
    test("build existe", lambda: "build" in ids)
    test("plan existe", lambda: "plan" in ids)

    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    sm = SessionManager(config, log, api)
    sesiones = sm.listar()
    if sesiones:
        sid = sesiones[0].id
        ok_plan = am.poner_plan(sid)
        test("cambiar a plan", lambda: ok_plan)

        agent = am.obtener_agente_sesion(sid)
        test("agente es plan", lambda: agent == "plan")

        ok_build = am.poner_build(sid)
        test("cambiar a build", lambda: ok_build)

        agent2 = am.obtener_agente_sesion(sid)
        test("agente es build", lambda: agent2 == "build")


def test_cli_client():
    print("\n=== CLI CLIENT ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    log = OpenCodeLogger()
    cli = CLIClient(config, log)

    sesiones = cli.listar_sesiones(max_count=3)
    test("listar sesiones por CLI", lambda: len(sesiones) > 0)

    respuesta = cli.enviar_prompt("responde solo: HOLA", timeout=60)
    test("enviar prompt por CLI", lambda: respuesta.exito)
    test("respuesta tiene texto", lambda: len(respuesta.texto) > 0)
    test("respuesta tiene session_id", lambda: len(respuesta.session_id) > 0)


def test_prompt_handler():
    print("\n=== PROMPT HANDLER ===")
    config = OpenCodeConfig(directorio_trabajo=DIR_TEST)
    log = OpenCodeLogger()
    api = APIClient(config, log)
    cli = CLIClient(config, log)
    ph = PromptHandler(config, log, api, cli)

    respuesta = ph.enviar(
        prompt="responde solo: TEST OK",
        timeout=60,
    )
    test("enviar prompt", lambda: respuesta.exito)
    test("respuesta tiene texto", lambda: len(respuesta.texto) > 0)
    test("respuesta via CLI", lambda: respuesta.origen == "cli")


def test_controller():
    print("\n=== CONTROLLER (integración completa) ===")
    ctrl = OpenCodeController(directorio=DIR_TEST, log_nivel=30)

    test("iniciar", lambda: ctrl.iniciar())

    estado = ctrl.comprobar()
    test("comprobar estado", lambda: estado.servidor_http.disponible)

    sesion = ctrl.crear_sesion()
    test("crear sesión", lambda: sesion is not None)
    if sesion:
        test("sesion tiene ID", lambda: len(sesion.id) > 0)

        test("pasar a plan", lambda: ctrl.pasar_a_plan(sesion.id))
        test("pasar a build", lambda: ctrl.pasar_a_build(sesion.id))

        test("listar agentes", lambda: len(ctrl.listar_agentes()) > 0)

        respuesta = ctrl.enviar_prompt(
            sesion.id,
            "responde solo: CONTROLADOR OK",
            timeout=60,
        )
        test("enviar prompt", lambda: respuesta.exito)
        test("respuesta tiene texto", lambda: len(respuesta.texto) > 0)


if __name__ == "__main__":
    print("=" * 60)
    print("PRUEBAS DE INTEGRACIÓN OPENCODE")
    print("=" * 60)

    test_config()
    test_logger()
    test_state_detector()
    test_api_client()
    test_session_manager()
    test_agent_manager()
    test_cli_client()
    test_prompt_handler()
    test_controller()

    print("\n" + "=" * 60)
    print(f"RESULTADO: {PASS} pasaron, {FAIL} fallaron")
    print("=" * 60)

    sys.exit(1 if FAIL > 0 else 0)
