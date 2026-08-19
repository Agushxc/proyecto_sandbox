# -*- coding: utf-8 -*-
"""Test that mimics exactly what orquestador does with OpenCode."""
import sys, os
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')

from opencode_integration.opencode_ia import OpenCodeIA, OpenCodeConfig

print("=" * 50)
print("PRUEBA: Orquestador + OpenCode")
print("=" * 50)

# 1. Init (same as E2E test)
ia = OpenCodeIA(config=OpenCodeConfig(
    nombre="opencode",
    puerto_api=4097,
    log_nivel=30,
), directorio=r"C:\proyecto_sandbox")

print("\n1. iniciar()...")
ok = ia.iniciar()
print(f"   {ok}")

print("\n2. nueva_conversacion()...")
conv = ia.nueva_conversacion()
print(f"   {conv is not None}")
if conv:
    print(f"   id: {conv.id}")
    print(f"   session_id: {conv.session_id}")

print("\n3. enviar_prompt()...")
resp = ia.enviar_prompt("Deci solo: Hola", conversacion=conv)
print(f"   exito: {resp.exito}")
print(f"   texto: {resp.texto[:200] if resp.texto else 'NONE'}")
print(f"   error: {resp.error}")

print("\n4. detener()")
ia.detener()
print("   ok")

print("\n" + "=" * 50)
print("FIN")
