# -*- coding: utf-8 -*-
"""Quick test: OpenCode via OpenCodeIA wrapper (same as E2E test)."""
import sys, os, time
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')

from opencode_integration.opencode_ia import OpenCodeIA, OpenCodeConfig

print("=" * 50)
print("PRUEBA RAPIDA: OpenCode via OpenCodeIA")
print("=" * 50)

ia = OpenCodeIA(config=OpenCodeConfig(
    nombre="opencode",
    puerto_api=4097,
    log_nivel=30,
), directorio=r"C:\proyecto_sandbox")

print("\n1. Iniciar...")
ok = ia.iniciar()
print(f"   resultado: {ok}")

if not ok:
    print("   FAIL: no se pudo iniciar")
    sys.exit(1)

print("\n2. Crear conversacion...")
conv = ia.nueva_conversacion()
if conv is None:
    print("   FAIL: no se pudo crear conversacion")
    sys.exit(1)
print(f"   OK: {conv.id}")

print("\n3. Pasar a plan...")
ok_plan = ia.pasar_a_plan(conv)
print(f"   resultado: {ok_plan}")

print("\n4. Enviar prompt corto...")
respuesta = ia.enviar_mensaje("Responde unicamente: Hola, soy OpenCode.", conv)
if respuesta:
    print(f"   OK: {len(respuesta)} chars")
    print(f"   Respuesta: {respuesta[:300]}")
else:
    print("   FAIL: sin respuesta")

print("\n5. Detener...")
ia.detener()
print("   OK")

print("\n" + "=" * 50)
print("FIN")
print("=" * 50)
