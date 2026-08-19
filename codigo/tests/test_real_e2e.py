# -*- coding: utf-8 -*-
"""Prueba REAL de extremo a extremo: 3 IAs, 2 debates, 2 rondas.

Esta prueba usa las integraciones REALES:
- ChatGPT vía navegador (Chrome + pywinauto)
- Claude vía navegador (Chrome + pywinauto)
- OpenCode vía API/CLI

NO usa mocks ni simulaciones.
"""

import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from chatgpt_integration import ChatGPTIntegration, ChatGPTConfig
from claude_integration import ClaudeIntegration, ClaudeConfig
from opencode_integration.opencode_ia import OpenCodeIA, OpenCodeConfig
from orquestador import Orquestador


def log(seccion, mensaje, nivel="INFO"):
    """Logger simple con formato claro."""
    icono = {"INFO": "  ", "OK": "OK", "FAIL": "!!", "WARN": "**", "DATO": ">>"}
    prefijo = icono.get(nivel, "  ")
    print(f"  [{prefijo}] {seccion}: {mensaje}")


def prueba_real():
    print("=" * 70)
    print("PRUEBA REAL EXTREMO A EXTREMO: 3 IAs + 2 DEBATES + 2 RONDAS")
    print("=" * 70)
    print()

    # ================================================================
    # FASE 0: CONFIGURACIÓN
    # ================================================================
    print("FASE 0: Configuración")
    print("-" * 70)

    chatgpt_config = ChatGPTConfig(
        nombre="chatgpt",
        timeout_respuesta=120,
        tiempo_estabilizacion=6,
    )
    claude_config = ClaudeConfig(
        nombre="claude",
        timeout_respuesta=120,
        tiempo_estabilizacion=6,
    )
    opencode_config = OpenCodeConfig(
        nombre="opencode",
        puerto_api=4097,
        log_nivel=30,
    )

    chatgpt = ChatGPTIntegration(config=chatgpt_config)
    claude = ClaudeIntegration(config=claude_config)
    opencode = OpenCodeIA(config=opencode_config, directorio=r"C:\proyecto_sandbox")

    orquestador = Orquestador()
    orquestador.registrar("chatgpt", chatgpt)
    orquestador.registrar("claude", claude)
    orquestador.registrar("opencode", opencode)

    log("config", "Integraciones configuradas: chatgpt, claude, opencode")
    print()

    # ================================================================
    # FASE 1: INICIAR INTEGRACIONES
    # ================================================================
    print("FASE 1: Iniciar integraciones")
    print("-" * 70)

    resultados_inicio = orquestador.iniciar_todas()
    for nombre, ok in resultados_inicio.items():
        log("iniciar", nombre, "OK" if ok else "FAIL")

    if not any(resultados_inicio.values()):
        log("iniciar", "Ninguna integración se pudo iniciar", "FAIL")
        return False

    print()

    # ================================================================
    # FASE 2: CREAR DEBATE A
    # ================================================================
    print("FASE 2: Crear Debate A")
    print("-" * 70)

    debate_a = orquestador.crear_debate()
    if debate_a is None:
        log("debate_a", "No se pudo crear el debate", "FAIL")
        return False

    log("debate_a", f"ID: {debate_a.id}", "OK")

    for nombre, conv in debate_a.conversaciones.items():
        log("debate_a", f"{nombre}: id={conv.id}, session_id={conv.session_id or 'N/A (pestaña)'}")

    print()

    # ================================================================
    # FASE 3: RONDA 1 - DEBATE A
    # ================================================================
    print("FASE 3: Ronda 1 - Debate A")
    print("-" * 70)

    prompt_r1_a = "Respondé solamente: RONDA1_A"
    log("ronda1_a", f"Prompt: '{prompt_r1_a}'")

    resultados_r1a = orquestador.enviar_a_todas(debate_a, prompt_r1_a)

    for nombre, resp in resultados_r1a.items():
        if resp.exito:
            log("ronda1_a", f"{nombre}: '{resp.texto[:120]}'", "OK")
        else:
            log("ronda1_a", f"{nombre}: ERROR - {resp.error}", "FAIL")

    print()

    # ================================================================
    # FASE 4: RONDA 2 - DEBATE A (verificar contexto)
    # ================================================================
    print("FASE 4: Ronda 2 - Debate A (verificar contexto)")
    print("-" * 70)

    prompt_r2_a = "¿Qué número de ronda me respondiste antes? Respondé solo el número."
    log("ronda2_a", f"Prompt: '{prompt_r2_a}'")

    resultados_r2a = orquestador.enviar_a_todas(debate_a, prompt_r2_a)

    for nombre, resp in resultados_r2a.items():
        if resp.exito:
            log("ronda2_a", f"{nombre}: '{resp.texto[:120]}'", "OK")
        else:
            log("ronda2_a", f"{nombre}: ERROR - {resp.error}", "FAIL")

    print()

    # Verificar historial local
    print("Verificación de historial local:")
    for nombre, conv in debate_a.conversaciones.items():
        log("historial", f"{nombre}: {conv.cantidad_mensajes} mensajes en historial")

    print()

    # ================================================================
    # FASE 5: CREAR DEBATE B
    # ================================================================
    print("FASE 5: Crear Debate B")
    print("-" * 70)

    debate_b = orquestador.crear_debate()
    if debate_b is None:
        log("debate_b", "No se pudo crear el debate", "FAIL")
        return False

    log("debate_b", f"ID: {debate_b.id}", "OK")

    for nombre, conv in debate_b.conversaciones.items():
        log("debate_b", f"{nombre}: id={conv.id}, session_id={conv.session_id or 'N/A (pestaña)'}")

    # Verificar aislamiento
    print()
    print("Verificación de aislamiento:")
    for nombre in debate_a.conversaciones:
        if nombre in debate_b.conversaciones:
            conv_a = debate_a.conversaciones[nombre]
            conv_b = debate_b.conversaciones[nombre]
            aislado = conv_a.id != conv_b.id
            log("aislamiento", f"{nombre}: debate_a={conv_a.id} vs debate_b={conv_b.id} → {'AISLADO' if aislado else 'MEZCLADO'}", "OK" if aislado else "FAIL")

    print()

    # ================================================================
    # FASE 6: RONDA 1 - DEBATE B
    # ================================================================
    print("FASE 6: Ronda 1 - Debate B")
    print("-" * 70)

    prompt_r1_b = "Respondé solamente: RONDA1_B"
    log("ronda1_b", f"Prompt: '{prompt_r1_b}'")

    resultados_r1b = orquestador.enviar_a_todas(debate_b, prompt_r1_b)

    for nombre, resp in resultados_r1b.items():
        if resp.exito:
            log("ronda1_b", f"{nombre}: '{resp.texto[:120]}'", "OK")
        else:
            log("ronda1_b", f"{nombre}: ERROR - {resp.error}", "FAIL")

    print()

    # ================================================================
    # FASE 7: VERIFICACIÓN FINAL
    # ================================================================
    print("FASE 7: Verificación final")
    print("-" * 70)

    print("Debates creados:")
    for d in orquestador.listar_debates():
        log("debates", f"  {d.id} - rondas: {len(d.historial_rondas)}")

    print()
    print("Historial Debate A:")
    for i, ronda in enumerate(debate_a.historial_rondas):
        log("historial_a", f"  Ronda {i+1}: '{ronda['prompt'][:60]}'")
        for nombre, texto in ronda.get("resultados", {}).items():
            log("historial_a", f"    {nombre}: '{texto[:80]}'")

    print()
    print("Historial Debate B:")
    for i, ronda in enumerate(debate_b.historial_rondas):
        log("historial_b", f"  Ronda {i+1}: '{ronda['prompt'][:60]}'")
        for nombre, texto in ronda.get("resultados", {}).items():
            log("historial_b", f"    {nombre}: '{texto[:80]}'")

    print()

    # ================================================================
    # FASE 8: LIMPIEZA
    # ================================================================
    print("FASE 8: Deteniendo integraciones")
    print("-" * 70)
    orquestador.detener_todas()
    log("limpieza", "Todas las integraciones detenidas", "OK")

    print()
    print("=" * 70)
    print("PRUEBA COMPLETADA")
    print("=" * 70)

    return True


if __name__ == "__main__":
    try:
        ok = prueba_real()
    except KeyboardInterrupt:
        print("\nInterrumpido por el usuario.")
        ok = False
    except Exception as e:
        print(f"\nERROR INESPERADO: {e}")
        import traceback
        traceback.print_exc()
        ok = False

    sys.exit(0 if ok else 1)
