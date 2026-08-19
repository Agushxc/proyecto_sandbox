# -*- coding: utf-8 -*-
"""Tests de conversaciones, multi-debate y multi-ronda.

Verifica que:
1. OpenCode crea conversaciones automáticamente
2. Dos debates tienen conversaciones separadas
3. Múltiples rondas reutilizan las mismas conversaciones
4. El historial se mantiene correctamente
5. ChatGPT y Claude implementan la interfaz correctamente
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_tipos():
    """Test de los tipos de datos nuevos."""
    print("=" * 60)
    print("TEST: Tipos de datos (Conversacion)")
    print("=" * 60)

    from ia_comun.tipos import Conversacion, RespuestaIA, EstadoIA

    conv = Conversacion(
        id="test:123",
        proveedor="chatgpt",
        es_controlada=True,
        hwnd=12345,
        tab_index=0,
    )
    print(f"  Conversacion creada: id={conv.id}, proveedor={conv.proveedor}")
    print(f"  es_controlada={conv.es_controlada}, hwnd={conv.hwnd}")
    print(f"  activa={conv.activa}, mensajes={conv.cantidad_mensajes}")

    conv.registrar_mensaje("usuario", "Hola")
    conv.registrar_mensaje("asistente", "Hola, ¿cómo estás?")
    print(f"  Después de registrar: mensajes={conv.cantidad_mensajes}")
    assert conv.cantidad_mensajes == 2

    auto_id = Conversacion(proveedor="claude")
    print(f"  ID automático: {auto_id.id}")
    assert auto_id.id.startswith("claude:")

    print("  OK\n")
    return True


def test_opencode_conversaciones():
    """Test de OpenCode con creación automática de conversaciones."""
    print("=" * 60)
    print("TEST: OpenCode - creación automática de conversaciones")
    print("=" * 60)

    from opencode_integration.opencode_ia import OpenCodeIA

    oc = OpenCodeIA(directorio=r"C:\proyecto_sandbox")

    print("1. Iniciando...")
    ok = oc.iniciar()
    print(f"   Resultado: {'OK' if ok else 'FALLO'}")
    if not ok:
        return False

    print("2. Creando conversación 1...")
    conv1 = oc.nueva_conversacion()
    if conv1:
        print(f"   ID: {conv1.id}")
        print(f"   session_id: {conv1.session_id}")
        print(f"   proveedor: {conv1.proveedor}")
    else:
        print("   FALLO")
        return False

    print("3. Creando conversación 2...")
    conv2 = oc.nueva_conversacion()
    if conv2:
        print(f"   ID: {conv2.id}")
        print(f"   session_id: {conv2.session_id}")
    else:
        print("   FALLO")
        return False

    print("4. Verificando aislamiento...")
    assert conv1.id != conv2.id, "Los IDs deben ser diferentes"
    assert conv1.session_id != conv2.session_id, "Los session_ids deben ser diferentes"
    print("   IDs diferentes: OK")

    print("5. Listando conversaciones...")
    lista = oc.listar_conversaciones()
    print(f"   Total: {len(lista)}")
    assert len(lista) == 2

    print("6. Enviando prompt a conversación 1...")
    resp1 = oc.enviar_prompt("Decime solamente: UNO", conversacion=conv1)
    print(f"   Éxito: {resp1.exito}")
    print(f"   Texto: {resp1.texto[:80]}")
    print(f"   Historial conv1: {conv1.cantidad_mensajes} mensajes")

    print("7. Enviando prompt a conversación 2...")
    resp2 = oc.enviar_prompt("Decime solamente: DOS", conversacion=conv2)
    print(f"   Éxito: {resp2.exito}")
    print(f"   Texto: {resp2.texto[:80]}")
    print(f"   Historial conv2: {conv2.cantidad_mensajes} mensajes")

    print("8. Verificando historial separado...")
    assert conv1.cantidad_mensajes == 2, f"conv1 debe tener 2 mensajes, tiene {conv1.cantidad_mensajes}"
    assert conv2.cantidad_mensajes == 2, f"conv2 debe tener 2 mensajes, tiene {conv2.cantidad_mensajes}"
    print("   Historiales separados: OK")

    print("9. Segunda ronda en conversación 1...")
    resp1b = oc.enviar_prompt("Segundo prompt en conv1", conversacion=conv1)
    print(f"   Éxito: {resp1b.exito}")
    print(f"   Historial conv1: {conv1.cantidad_mensajes} mensajes (debe ser 4)")
    assert conv1.cantidad_mensajes == 4

    print("10. Deteniendo...")
    oc.detener()
    print("    OK")

    print("\n  RESULTADO: OK\n")
    return True


def test_orquestador_debates():
    """Test del orquestador con debates múltiples."""
    print("=" * 60)
    print("TEST: Orquestador - debates múltiples")
    print("=" * 60)

    from orquestador import Orquestador
    from opencode_integration.opencode_ia import OpenCodeIA

    orquestador = Orquestador()
    orquestador.registrar("opencode", OpenCodeIA(directorio=r"C:\proyecto_sandbox"))

    print("1. Iniciando...")
    resultados = orquestador.iniciar_todas()
    print(f"   Resultados: {resultados}")

    print("2. Creando Debate A...")
    debate_a = orquestador.crear_debate("Prompt inicial del Debate A")
    if debate_a:
        print(f"   ID: {debate_a.id}")
        print(f"   Conversaciones: {list(debate_a.conversaciones.keys())}")
        print(f"   Rondas: {len(debate_a.historial_rondas)}")
    else:
        print("   FALLO")
        return False

    print("3. Creando Debate B...")
    debate_b = orquestador.crear_debate("Prompt inicial del Debate B")
    if debate_b:
        print(f"   ID: {debate_b.id}")
        print(f"   Conversaciones: {list(debate_b.conversaciones.keys())}")
    else:
        print("   FALLO")
        return False

    print("4. Verificando aislamiento entre debates...")
    assert debate_a.id != debate_b.id
    conv_a = debate_a.conversaciones.get("opencode")
    conv_b = debate_b.conversaciones.get("opencode")
    assert conv_a is not None and conv_b is not None
    assert conv_a.session_id != conv_b.session_id
    print(f"   Debates con session_ids diferentes: OK")
    print(f"   Debate A: {conv_a.session_id}")
    print(f"   Debate B: {conv_b.session_id}")

    print("5. Ronda 2 en Debate A...")
    resultados_a = orquestador.enviar_a_todas(debate_a, "Segundo prompt del Debate A")
    for nombre, resp in resultados_a.items():
        print(f"   {nombre}: éxito={resp.exito}, texto={resp.texto[:60]}")
    print(f"   Rondas en Debate A: {len(debate_a.historial_rondas)}")
    assert len(debate_a.historial_rondas) == 2

    print("6. Ronda 2 en Debate B...")
    resultados_b = orquestador.enviar_a_todas(debate_b, "Segundo prompt del Debate B")
    for nombre, resp in resultados_b.items():
        print(f"   {nombre}: éxito={resp.exito}, texto={resp.texto[:60]}")

    print("7. Verificando historial en debate A...")
    assert len(debate_a.historial_rondas) == 2
    assert debate_a.historial_rondas[0]["prompt"] == "Prompt inicial del Debate A"
    assert debate_a.historial_rondas[1]["prompt"] == "Segundo prompt del Debate A"
    print("   Historial correcto: OK")

    print("8. Listando debates...")
    debates = orquestador.listar_debates()
    print(f"   Total debates: {len(debates)}")
    assert len(debates) == 2

    print("9. Verificando historial local de conversaciones...")
    hist_a = conv_a.historial
    hist_b = conv_b.historial
    print(f"   Debate A - mensajes: {len(hist_a)}")
    print(f"   Debate B - mensajes: {len(hist_b)}")
    assert len(hist_a) == 4  # 2 rondas * 2 mensajes
    assert len(hist_b) == 4

    print("10. Deteniendo...")
    orquestador.detener_todas()
    print("    OK")

    print("\n  RESULTADO: OK\n")
    return True


def test_chatgpt_interfaz():
    """Test de que ChatGPT implementa la interfaz correctamente."""
    print("=" * 60)
    print("TEST: ChatGPT - verificación de interfaz")
    print("=" * 60)

    from chatgpt_integration import ChatGPTIntegration
    from ia_comun.interfaz_ia import InterfazIA

    chatgpt = ChatGPTIntegration()

    assert isinstance(chatgpt, InterfazIA), "Debe implementar InterfazIA"
    assert chatgpt.nombre == "chatgpt"
    assert chatgpt.requiere_navegador is True
    assert hasattr(chatgpt, "nueva_conversacion")
    assert hasattr(chatgpt, "listar_conversaciones")
    assert hasattr(chatgpt, "enviar_prompt")
    assert callable(chatgpt.nueva_conversacion)
    assert callable(chatgpt.listar_conversaciones)
    assert callable(chatgpt.enviar_prompt)

    print("  Implementa InterfazIA: OK")
    print("  Tiene nueva_conversacion: OK")
    print("  Tiene listar_conversaciones: OK")
    print("  Tiene enviar_prompt: OK")
    print("  requiere_navegador: True")
    print("\n  RESULTADO: OK\n")
    return True


def test_claude_interfaz():
    """Test de que Claude implementa la interfaz correctamente."""
    print("=" * 60)
    print("TEST: Claude - verificación de interfaz")
    print("=" * 60)

    from claude_integration import ClaudeIntegration
    from ia_comun.interfaz_ia import InterfazIA

    claude = ClaudeIntegration()

    assert isinstance(claude, InterfazIA), "Debe implementar InterfazIA"
    assert claude.nombre == "claude"
    assert claude.requiere_navegador is True
    assert hasattr(claude, "nueva_conversacion")
    assert hasattr(claude, "listar_conversaciones")
    assert hasattr(claude, "enviar_prompt")

    print("  Implementa InterfazIA: OK")
    print("  Tiene nueva_conversacion: OK")
    print("  Tiene listar_conversaciones: OK")
    print("  Tiene enviar_prompt: OK")
    print("  requiere_navegador: True")
    print("\n  RESULTADO: OK\n")
    return True


if __name__ == "__main__":
    print("BATERÍA DE TESTS DE CONVERSACIONES Y DEBATES")
    print("Fecha: 2026-08-17")
    print()

    resultados = []

    try:
        resultados.append(("tipos", test_tipos()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("tipos", False))

    try:
        resultados.append(("chatgpt_interfaz", test_chatgpt_interfaz()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("chatgpt_interfaz", False))

    try:
        resultados.append(("claude_interfaz", test_claude_interfaz()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("claude_interfaz", False))

    try:
        resultados.append(("opencode_conversaciones", test_opencode_conversaciones()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("opencode_conversaciones", False))

    try:
        resultados.append(("orquestador_debates", test_orquestador_debates()))
    except Exception as e:
        print(f"ERROR: {e}")
        resultados.append(("orquestador_debates", False))

    print("=" * 60)
    print("RESUMEN")
    print("=" * 60)
    for nombre, ok in resultados:
        print(f"  {nombre}: {'OK' if ok else 'FALLO'}")

    todos_ok = all(ok for _, ok in resultados)
    print(f"\nResultado final: {'TODOS OK' if todos_ok else 'HAY FALLOS'}")
