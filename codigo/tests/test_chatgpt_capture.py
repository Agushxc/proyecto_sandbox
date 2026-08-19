# -*- coding: utf-8 -*-
"""Reproduce and verify ChatGPT capture bug fix.

Test:
1. Send prompt 1, get response
2. Send prompt 2 immediately, get response
3. Verify response 2 is different from response 1
"""
import sys, os, time
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')

from chatgpt_integration import ChatGPTIntegration, ChatGPTConfig

print("=" * 50)
print("TEST: ChatGPT capture - no duplicate responses")
print("=" * 50)

chatgpt = ChatGPTIntegration(config=ChatGPTConfig(
    nombre="chatgpt",
    timeout_respuesta=180,
    tiempo_estabilizacion=12,
))

print("\n1. Iniciar...")
ok = chatgpt.iniciar()
print(f"   {ok}")
if not ok:
    print("   FAIL: no se pudo iniciar")
    sys.exit(1)

print("\n2. Crear conversación...")
conv = chatgpt.nueva_conversacion()
print(f"   {conv is not None}")
if not conv:
    print("   FAIL: no se pudo crear conversación")
    sys.exit(1)

print("\n3. Enviar prompt 1: '¿Cuál es 2+2? Responde solo el número.'")
r1 = chatgpt.enviar_prompt("¿Cuál es 2+2? Responde solo el número.", conversacion=conv)
print(f"   exito: {r1.exito}")
print(f"   texto: {r1.texto[:200] if r1.texto else 'NONE'}")

print("\n4. Enviar prompt 2: '¿Cuál es 3+3? Responde solo el número.'")
r2 = chatgpt.enviar_prompt("¿Cuál es 3+3? Responde solo el número.", conversacion=conv)
print(f"   exito: {r2.exito}")
print(f"   texto: {r2.texto[:200] if r2.texto else 'NONE'}")

print("\n5. Verificar que las respuestas sean diferentes:")
if r1.texto and r2.texto:
    son_iguales = r1.texto == r2.texto
    print(f"   R1 == R2: {son_iguales}")
    if son_iguales:
        print("   FAIL: Las respuestas son idénticas (bug de captura)")
    else:
        print("   OK: Las respuestas son diferentes")
else:
    print("   SKIP: No se pudieron comparar (alguna respuesta vacía)")

print("\n6. Limpiar...")
chatgpt.detener()
print("   OK")

print("\n" + "=" * 50)
print("FIN")
print("=" * 50)
