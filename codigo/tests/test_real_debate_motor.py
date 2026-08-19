# -*- coding: utf-8 -*-
"""Prueba REAL de extremo a extremo del MOTOR DE DEBATE con 3 IAs reales.

Objetivo: Validar que el motor funciona correctamente en un escenario real
con ChatGPT, Claude y OpenCode como analistas independientes.

NO usa mocks. Usa las integraciones reales de navegador y API.
"""

import sys
import os
import json
import time
import logging
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from chatgpt_integration import ChatGPTIntegration, ChatGPTConfig
from claude_integration import ClaudeIntegration, ClaudeConfig
from opencode_integration.opencode_ia import OpenCodeIA, OpenCodeConfig
from orquestador import Orquestador
from motor_debate import MotorDebate
from motor_debate.motor_debate import DebateEstado
from motor_debate.persistencia import GuardadorDebate

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
logger = logging.getLogger("test_real_debate")


def log(seccion, mensaje, nivel="INFO"):
    iconos = {"INFO": "  ", "OK": "OK", "FAIL": "!!", "WARN": "**", "DATO": ">>"}
    prefijo = iconos.get(nivel, "  ")
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"  {timestamp} [{prefijo}] {seccion}: {mensaje}")


PROMPT_DEBATE = (
    "Quiero diseñar una ventana de Tkinter para mostrar estadísticas históricas "
    "de ventas de un sistema POS. Debe permitir analizar ventas por día, semana, "
    "mes y año, comparar períodos, detectar anomalías y mostrar dinero líquido "
    "disponible. La solución debe ser mantenible y consistente con el resto del POS."
)


def ejecutar_prueba_real():
    print("=" * 70)
    print("PRUEBA REAL: MOTOR DE DEBATE - 3 IAs REALES")
    print("=" * 70)
    print(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Problema: {PROMPT_DEBATE[:100]}...")
    print()

    # ============================================================
    # FASE 0: CONFIGURACIÓN
    # ============================================================
    print("FASE 0: Configuración")
    print("-" * 70)

    chatgpt = ChatGPTIntegration(config=ChatGPTConfig(
        nombre="chatgpt",
        timeout_respuesta=180,
        tiempo_estabilizacion=12,
    ))
    claude = ClaudeIntegration(config=ClaudeConfig(
        nombre="claude",
        timeout_respuesta=180,
        tiempo_estabilizacion=6,
    ))
    opencode = OpenCodeIA(config=OpenCodeConfig(
        nombre="opencode",
        puerto_api=4097,
        log_nivel=30,
    ), directorio=r"C:\proyecto_sandbox")

    orquestador = Orquestador()
    orquestador.registrar("chatgpt", chatgpt)
    orquestador.registrar("claude", claude)
    orquestador.registrar("opencode", opencode)

    log("config", "Integraciones configuradas")

    # ============================================================
    # FASE 1: INICIAR INTEGRACIONES
    # ============================================================
    print()
    print("FASE 1: Iniciar integraciones")
    print("-" * 70)

    resultados = orquestador.iniciar_todas()
    for nombre, ok in resultados.items():
        log("iniciar", nombre, "OK" if ok else "FAIL")

    todas_ok = all(resultados.values())
    if not todas_ok:
        log("iniciar", "Algunas integraciones fallaron al iniciar", "WARN")

    # ============================================================
    # FASE 2: CREAR MOTOR Y DEBATE
    # ============================================================
    print()
    print("FASE 2: Crear motor de debate")
    print("-" * 70)

    motor = MotorDebate(
        orquestador,
        max_rondas=8,
        max_rondas_sin_progreso=3,
    )

    debate_id = motor.crear_debate(PROMPT_DEBATE)
    if debate_id is None:
        log("motor", "No se pudo crear el debate", "FAIL")
        return False

    log("motor", f"Debate creado: {debate_id}", "OK")

    estado = motor.obtener_estado(debate_id)
    log("motor", f"Prompt inicial: {estado.prompt_inicial[:80]}...")

    # ============================================================
    # FASE 3: EJECUTAR RONDAS AUTOMÁTICAMENTE
    # ============================================================
    print()
    print("FASE 3: Ejecutar rondas")
    print("-" * 70)

    rondas_ejecutadas = 0
    max_rondas = 8
    historial_rondas = []

    while rondas_ejecutadas < max_rondas:
        estado_actual = motor.obtener_estado(debate_id)
        if estado_actual is None or estado_actual.finalizado:
            log("ronda", f"Debate finalizado tras {rondas_ejecutadas} rondas", "OK")
            break

        rondas_ejecutadas += 1
        print()
        print(f"  --- RONDA {rondas_ejecutadas} ---")

        try:
            evento = motor.ejecutar_ronda(debate_id)
        except Exception as e:
            log("ronda", f"Error en ronda {rondas_ejecutadas}: {e}", "FAIL")
            import traceback
            traceback.print_exc()
            break

        if evento is None:
            log("ronda", f"Ronda {rondas_ejecutadas} devolvió None", "FAIL")
            break

        historial_rondas.append({
            "num_ronda": evento.num_ronda,
            "respuestas": {},
            "nuevos_puntos": len(evento.nuevos_puntos),
            "debe_continuar": evento.debe_continuar,
        })

        for ia, resp in evento.respuestas.items():
            if hasattr(resp, 'exito'):
                exito_str = "OK" if resp.exito else f"ERROR: {resp.error}"
                texto_preview = resp.texto[:150].replace("\n", " ") if resp.exito else ""
                log(f"ronda {rondas_ejecutadas}", f"{ia}: {exito_str}")
                if resp.exito:
                    log(f"ronda {rondas_ejecutadas}", f"  Texto: {texto_preview}...")
                    log(f"ronda {rondas_ejecutadas}", f"  Posiciones parseadas: {len(resp.parsed_positions)}")
                    for pos in resp.parsed_positions:
                        log(f"ronda {rondas_ejecutadas}", f"    - [{pos.posicion}] {pos.titulo[:60]}")
                historial_rondas[-1]["respuestas"][ia] = {
                    "exito": resp.exito,
                    "error": resp.error if not resp.exito else "",
                    "texto_len": len(resp.texto) if resp.exito else 0,
                    "posiciones": len(resp.parsed_positions) if resp.exito else 0,
                }
            else:
                log(f"ronda {rondas_ejecutadas}", f"{ia}: {resp}", "WARN")

        if evento.nuevos_puntos:
            log(f"ronda {rondas_ejecutadas}", f"Nuevos puntos: {len(evento.nuevos_puntos)}", "DATO")

        puntos = motor.listar_puntos(debate_id)
        log(f"ronda {rondas_ejecutadas}", f"Total puntos: {len(puntos)}")
        for p in puntos:
            log(f"ronda {rondas_ejecutadas}", f"  [{p.estado.value}] {p.titulo[:50]} "
                f"(posiciones: {p.num_posiciones}, aceptado: {p.aceptado_por}, rechazado: {p.rechazado_por})")

        if not evento.debe_continuar:
            log("ronda", f"Motor indica终止 tras ronda {rondas_ejecutadas}", "OK")
            break

    # ============================================================
    # FASE 4: ESTADO FINAL
    # ============================================================
    print()
    print("FASE 4: Estado final del debate")
    print("-" * 70)

    estado_final = motor.obtener_estado(debate_id)
    puntos_finales = motor.listar_puntos(debate_id)

    log("final", f"Debate ID: {debate_id}")
    log("final", f"Rondas ejecutadas: {rondas_ejecutadas}")
    log("final", f"Finalizado: {estado_final.finalizado}")
    log("final", f"Motivo fin: {estado_final.motivo_fin or 'no finalizado'}")
    log("final", f"Total puntos: {len(puntos_finales)}")

    print()
    print("PUNTOS POR ESTADO:")
    aceptados = [p for p in puntos_finales if p.estado.value == "aceptado"]
    rechazados = [p for p in puntos_finales if p.estado.value == "rechazado"]
    modificados = [p for p in puntos_finales if p.estado.value == "modificado"]
    en_discusion = [p for p in puntos_finales if p.estado.value == "en_discusion"]
    nuevos = [p for p in puntos_finales if p.estado.value == "nuevo"]
    pendientes_list = [p for p in puntos_finales if p.estado.value == "pendiente"]

    log("final", f"  Aceptados: {len(aceptados)}")
    for p in aceptados:
        log("final", f"    + [{p.id}] {p.titulo[:60]} -> {p.aceptado_por}")

    log("final", f"  Rechazados: {len(rechazados)}")
    for p in rechazados:
        log("final", f"    - [{p.id}] {p.titulo[:60]} -> {p.rechazado_por}")

    log("final", f"  Modificados: {len(modificados)}")
    for p in modificados:
        log("final", f"    ~ [{p.id}] {p.titulo[:60]}")

    log("final", f"  En discusión: {len(en_discusion)}")
    for p in en_discusion:
        log("final", f"    ? [{p.id}] {p.titulo[:60]} (aceptado: {p.aceptado_por}, rechazado: {p.rechazado_por})")

    log("final", f"  Nuevos: {len(nuevos)}")
    for p in nuevos:
        log("final", f"    * [{p.id}] {p.titulo[:60]} (por: {p.propuesto_por})")

    log("final", f"  Pendientes: {len(pendientes_list)}")

    # ============================================================
    # FASE 5: GUARDAR ESTADO
    # ============================================================
    print()
    print("FASE 5: Guardar estado")
    print("-" * 70)

    guardador = GuardadorDebate(r"C:\proyecto_sandbox\codigo\tests\debates_reales")
    ruta = guardador.guardar(debate_id, estado_final)
    log("guardar", f"Estado guardado en: {ruta}", "OK")

    reporte_path = os.path.join(r"C:\proyecto_sandbox\codigo\tests\debates_reales",
                                f"reporte_{debate_id.replace(':', '_')}.json")
    reporte = {
        "debate_id": debate_id,
        "fecha": datetime.now().isoformat(),
        "prompt": PROMPT_DEBATE,
        "rondas_ejecutadas": rondas_ejecutadas,
        "finalizado": estado_final.finalizado,
        "motivo_fin": estado_final.motivo_fin,
        "puntos_totales": len(puntos_finales),
        "puntos_por_estado": {
            "aceptados": len(aceptados),
            "rechazados": len(rechazados),
            "modificados": len(modificados),
            "en_discusion": len(en_discusion),
            "nuevos": len(nuevos),
            "pendientes": len(pendientes_list),
        },
        "historial_rondas": historial_rondas,
        "puntos_detalle": [
            {
                "id": p.id,
                "titulo": p.titulo,
                "estado": p.estado.value,
                "propuesto_por": p.propuesto_por,
                "num_posiciones": p.num_posiciones,
                "aceptado_por": p.aceptado_por,
                "rechazado_por": p.rechazado_por,
                "posiciones": {
                    ia: pos.posicion
                    for ia, pos in p.posiciones.items()
                },
            }
            for p in puntos_finales
        ],
    }
    with open(reporte_path, "w", encoding="utf-8") as f:
        json.dump(reporte, f, ensure_ascii=False, indent=2)
    log("guardar", f"Reporte guardado en: {reporte_path}", "OK")

    # ============================================================
    # FASE 6: VERIFICACIONES
    # ============================================================
    print()
    print("FASE 6: Verificaciones")
    print("-" * 70)

    verificaciones = []

    v1 = rondas_ejecutadas >= 1
    verificaciones.append(("Al menos 1 ronda ejecutada", v1))
    log("verificar", f"Al menos 1 ronda: {'OK' if v1 else 'FAIL'}", "OK" if v1 else "FAIL")

    v2 = len(puntos_finales) > 0
    verificaciones.append(("Al menos 1 punto detectado", v2))
    log("verificar", f"Al menos 1 punto: {'OK' if v2 else 'FAIL'}", "OK" if v2 else "FAIL")

    v3 = any(r["exito"] for r in historial_rondas[0]["respuestas"].values()) if historial_rondas else False
    verificaciones.append(("Al menos 1 IA respondió exitosamente en ronda 1", v3))
    log("verificar", f"IA respondió en ronda 1: {'OK' if v3 else 'FAIL'}", "OK" if v3 else "FAIL")

    todos_terminales = all(
        p.estado.value in ("aceptado", "rechazado", "nuevo", "en_discusion", "modificado", "pendiente")
        for p in puntos_finales
    )
    verificaciones.append(("Todos los puntos tienen estado válido", todos_terminales))
    log("verificar", f"Estados válidos: {'OK' if todos_terminales else 'FAIL'}", "OK" if todos_terminales else "FAIL")

    v5 = not estado_final.finalizado or estado_final.motivo_fin != ""
    verificaciones.append(("Si finalizó, tiene motivo", v5))
    log("verificar", f"Motivo de finalización: {'OK' if v5 else 'FAIL'}", "OK" if v5 else "FAIL")

    con_posiciones = [p for p in puntos_finales if p.num_posiciones > 0]
    v6 = len(con_posiciones) > 0
    verificaciones.append(("Al menos 1 punto tiene posiciones registradas", v6))
    log("verificar", f"Puntos con posiciones: {'OK' if v6 else 'FAIL'}", "OK" if v6 else "FAIL")

    print()
    total_verif = len(verificaciones)
    pass_verif = sum(1 for _, ok in verificaciones if ok)
    log("resumen", f"Verificaciones: {pass_verif}/{total_verif} pasaron")

    # ============================================================
    # FASE 7: LIMPIEZA
    # ============================================================
    print()
    print("FASE 7: Deteniendo integraciones")
    print("-" * 70)
    orquestador.detener_todas()
    log("limpieza", "Todas las integraciones detenidas", "OK")

    print()
    print("=" * 70)
    print(f"PRUEBA COMPLETADA - {rondas_ejecutadas} rondas, {len(puntos_finales)} puntos")
    print("=" * 70)

    return pass_verif == total_verif


if __name__ == "__main__":
    try:
        ok = ejecutar_prueba_real()
    except KeyboardInterrupt:
        print("\nInterrumpido por el usuario.")
        ok = False
    except Exception as e:
        print(f"\nERROR INESPERADO: {e}")
        import traceback
        traceback.print_exc()
        ok = False

    sys.exit(0 if ok else 1)
