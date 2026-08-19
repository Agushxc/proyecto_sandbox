# -*- coding: utf-8 -*-
"""Diagnóstico: capturar respuestas reales de las 3 IAs y analizarlas."""
import sys, os, json, time
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')

from chatgpt_integration import ChatGPTIntegration, ChatGPTConfig
from claude_integration import ClaudeIntegration, ClaudeConfig
from opencode_integration.opencode_ia import OpenCodeIA, OpenCodeConfig
from motor_debate.ronda import ParserRespuestas

OUTPUT_DIR = r"C:\proyecto_sandbox\codigo\tests\debates_reales"
os.makedirs(OUTPUT_DIR, exist_ok=True)

parser = ParserRespuestas()
prompt = (
    "Quiero diseñar una ventana de Tkinter para mostrar estadísticas históricas "
    "de ventas de un sistema POS. Debe permitir analizar ventas por día, semana, "
    "mes y año, comparar períodos, detectar anomalías y mostrar dinero líquido "
    "disponible. La solución debe ser mantenible y consistente con el resto del POS.\n\n"
    "IMPORTANTE: Responde en JSON dentro de un bloque de código markdown (```json).\n"
    "El JSON debe tener esta estructura:\n"
    '{"puntos": [{"titulo": "...", "texto": "...", "posicion": "nuevo"}], "fin_debate": false}\n'
    "Si propones algo nuevo, usá posicion: nuevo. No uses acepta/rechaza/modifica en esta ronda."
)

# Init integrations
chatgpt = ChatGPTIntegration(config=ChatGPTConfig(nombre="chatgpt", timeout_respuesta=180, tiempo_estabilizacion=6))
claude = ClaudeIntegration(config=ClaudeConfig(nombre="claude", timeout_respuesta=180, tiempo_estabilizacion=6))
opencode = OpenCodeIA(config=OpenCodeConfig(nombre="opencode", puerto_api=4097, log_nivel=30), directorio=r"C:\proyecto_sandbox")

chatgpt.iniciar()
claude.iniciar()
opencode.iniciar()

results = {}

# Send to each IA
for name, integration in [("chatgpt", chatgpt), ("claude", claude), ("opencode", opencode)]:
    print(f"\n{'='*60}")
    print(f"Capturando respuesta de {name}...")
    conv = integration.nueva_conversacion()
    if conv is None:
        print(f"  ERROR: No se pudo crear conversación para {name}")
        continue

    resp = integration.enviar_prompt(prompt, conversacion=conv)
    print(f"  exito: {resp.exito}")
    print(f"  texto length: {len(resp.texto)}")

    if resp.exito:
        results[name] = resp.texto

        # Save raw response
        raw_path = os.path.join(OUTPUT_DIR, f"raw_{name}_ronda1.txt")
        with open(raw_path, "w", encoding="utf-8") as f:
            f.write(resp.texto)
        print(f"  Raw guardado: {raw_path}")

        # Parse
        parsed = parser.parsear(name, resp.texto, ronda=1)
        print(f"  Parsed: exito={parsed.exito}, positions={len(parsed.parsed_positions)}")
        if parsed.error:
            print(f"  Error: {parsed.error}")

        # Check JSON extraction
        json_result = parser._extraer_json(resp.texto)
        print(f"  _extraer_json: {json_result is not None}")
        if json_result:
            print(f"  JSON keys: {list(json_result.keys()) if isinstance(json_result, dict) else 'not dict'}")
            if "puntos" in json_result:
                print(f"  Puntos en JSON: {len(json_result['puntos'])}")
            else:
                print(f"  NO hay 'puntos' en JSON. Keys: {list(json_result.keys()) if isinstance(json_result, dict) else type(json_result)}")

        for pos in parsed.parsed_positions:
            print(f"    - [{pos.posicion}] {pos.titulo[:60]}")
    else:
        print(f"  Error: {resp.error}")

# Clean up
chatgpt.detener()
claude.detener()
opencode.detener()

print(f"\n{'='*60}")
print("Diagnóstico completado")
