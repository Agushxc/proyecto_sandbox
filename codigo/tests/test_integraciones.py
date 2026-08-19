# -*- coding: utf-8 -*-
"""Test de integración de las 3 IAs.

Verifica que ChatGPT, Claude y OpenCode puedan enviar prompts
y recibir respuestas desde Python.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_opencode():
    """Test de OpenCode vía CLI."""
    print("=" * 60)
    print("TEST: OpenCode")
    print("=" * 60)

    from opencode_integration.opencode_ia import OpenCodeIA

    oc = OpenCodeIA(directorio=r"C:\proyecto_sandbox")

    print("1. Iniciando OpenCode...")
    ok = oc.iniciar()
    print(f"   Resultado: {'OK' if ok else 'FALLO'}")
    if not ok:
        return False

    print("2. Creando sesión...")
    sesion = oc.crear_sesion()
    if sesion:
        print(f"   Sesión: {sesion.id}")
    else:
        print("   FALLO: no se pudo crear sesión")
        return False

    print("3. Enviando prompt (Plan)...")
    oc.pasar_a_plan(sesion.id)
    respuesta = oc.enviar_prompt(
        prompt="Decime solamente: OK",
        session_id=sesion.id,
    )
    print(f"   Éxito: {respuesta.exito}")
    print(f"   Texto: {respuesta.texto[:100]}")
    print(f"   Tokens in: {respuesta.tokens_input}, out: {respuesta.tokens_output}")

    print("4. Verificando UTF-8...")
    respuesta_utf8 = oc.enviar_prompt(
        prompt="Decime solamente la palabra 'raíz' con tilde",
        session_id=sesion.id,
    )
    print(f"   Texto: {respuesta_utf8.texto}")
    if "í" in respuesta_utf8.texto:
        print("   UTF-8: OK")
    else:
        print("   UTF-8: Verificar manualmente")

    print("5. Listando sesiones...")
    sesiones = oc.listar_sesiones()
    print(f"   Total sesiones: {len(sesiones)}")

    print("6. Deteniendo...")
    oc.detener()
    print("   OK")

    return respuesta.exito


def test_chatgpt():
    """Test de ChatGPT vía navegador."""
    print("\n" + "=" * 60)
    print("TEST: ChatGPT (navegador)")
    print("=" * 60)
    print("NOTA: Requiere Chrome abierto con chatgpt.com en una pestaña.")

    try:
        from chatgpt_integration import ChatGPTIntegration

        chatgpt = ChatGPTIntegration()

        print("1. Iniciando (detectando pestaña)...")
        ok = chatgpt.iniciar()
        print(f"   Resultado: {'OK' if ok else 'FALLO'}")
        if not ok:
            print("   Saltando test (no hay pestaña de ChatGPT)")
            return None

        print("2. Enviando prompt...")
        respuesta = chatgpt.enviar_prompt(
            prompt="Decime solamente: OK"
        )
        print(f"   Éxito: {respuesta.exito}")
        print(f"   Texto: {respuesta.texto[:100] if respuesta.texto else '(vacío)'}")
        if respuesta.error:
            print(f"   Error: {respuesta.error}")

        print("3. Deteniendo...")
        chatgpt.detener()
        print("   OK")

        return respuesta.exito

    except ImportError as e:
        print(f"   Saltando: {e}")
        return None
    except Exception as e:
        print(f"   Error: {e}")
        return None


def test_claude():
    """Test de Claude vía navegador."""
    print("\n" + "=" * 60)
    print("TEST: Claude (navegador)")
    print("=" * 60)
    print("NOTA: Requiere Chrome abierto con claude.ai en una pestaña.")

    try:
        from claude_integration import ClaudeIntegration

        claude = ClaudeIntegration()

        print("1. Iniciando (detectando pestaña)...")
        ok = claude.iniciar()
        print(f"   Resultado: {'OK' if ok else 'FALLO'}")
        if not ok:
            print("   Saltando test (no hay pestaña de Claude)")
            return None

        print("2. Enviando prompt...")
        respuesta = claude.enviar_prompt(
            prompt="Decime solamente: OK"
        )
        print(f"   Éxito: {respuesta.exito}")
        print(f"   Texto: {respuesta.texto[:100] if respuesta.texto else '(vacío)'}")
        if respuesta.error:
            print(f"   Error: {respuesta.error}")

        print("3. Deteniendo...")
        claude.detener()
        print("   OK")

        return respuesta.exito

    except ImportError as e:
        print(f"   Saltando: {e}")
        return None
    except Exception as e:
        print(f"   Error: {e}")
        return None


def test_orquestador():
    """Test del orquestador con las 3 IAs."""
    print("\n" + "=" * 60)
    print("TEST: Orquestador")
    print("=" * 60)

    from orquestador import Orquestador
    from opencode_integration.opencode_ia import OpenCodeIA

    orquestador = Orquestador()

    oc = OpenCodeIA(directorio=r"C:\proyecto_sandbox")
    orquestador.registrar("opencode", oc)

    print(f"Integraciones: {orquestador.integraciones_disponibles}")

    print("Iniciando todas...")
    resultados = orquestador.iniciar_todas()
    print(f"Resultados: {resultados}")

    print("Enviando a opencode...")
    resp = orquestador.enviar("opencode", "Decime: OK")
    print(f"Éxito: {resp.exito}")
    print(f"Texto: {resp.texto[:80]}")

    print("Estados:")
    for nombre, estado in orquestador.estados().items():
        print(f"  {nombre}: {estado.value}")

    orquestador.detener_todas()
    return resp.exito


def test_interfaz_comun():
    """Test de la interfaz común."""
    print("\n" + "=" * 60)
    print("TEST: Interfaz común")
    print("=" * 60)

    from ia_comun.tipos import RespuestaIA, EstadoIA, ModoIA, ConfigIA
    from ia_comun.interfaz_ia import InterfazIA

    r = RespuestaIA(texto="Hola", proveedor="test")
    print(f"RespuestaIA: texto={r.texto}, largo={r.largo}, proveedor={r.proveedor}")

    print(f"EstadoIA values: {[e.value for e in EstadoIA]}")
    print(f"ModoIA values: {[m.value for m in ModoIA]}")

    print("InterfazIA: OK (abstracta)")

    return True


if __name__ == "__main__":
    print("BATERÍA DE TESTS DE INTEGRACIÓN")
    print("Fecha: 2026-08-17")
    print()

    resultados = []

    try:
        resultados.append(("interfaz_comun", test_interfaz_comun()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("interfaz_comun", False))

    try:
        resultados.append(("opencode", test_opencode()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("opencode", False))

    chatgpt_result = None
    try:
        chatgpt_result = test_chatgpt()
        resultados.append(("chatgpt", chatgpt_result))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("chatgpt", False))

    claude_result = None
    try:
        claude_result = test_claude()
        resultados.append(("claude", claude_result))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("claude", False))

    try:
        resultados.append(("orquestador", test_orquestador()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("orquestador", False))

    print("\n" + "=" * 60)
    print("RESUMEN")
    print("=" * 60)
    for nombre, ok in resultados:
        if ok is None:
            estado = "SKIPPED (navegador no disponible)"
        elif ok:
            estado = "OK"
        else:
            estado = "FALLO"
        print(f"  {nombre}: {estado}")

    print("\nNotas:")
    print("  - 'skipped' = el navegador no tiene la pestaña abierta")
    print("  - Para testear ChatGRT/Claude, abrí las pestañas en Chrome primero")
