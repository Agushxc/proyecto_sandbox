# -*- coding: utf-8 -*-
"""Debug why ChatGPT's valid JSON returns 0 positions."""
import sys, os
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

# Exact ChatGPT format from the test (compact JSON on one line)
test1 = 'JSON{  "puntos": [    {      "titulo": "Separación entre datos, lógica y UI",      "texto": "La ventana Tkinter no debería contener consultas SQL ni cálculos estadísticos.",      "posicion": "nuevo",      "accepta_puntos": [],      "rechaza_puntos": [],      "nuevas_objeciones": []    }  ]}'
r1 = parser.parsear('chatgpt', test1, ronda=1)
print(f"Test 1 - compact JSON: exito={r1.exito}, positions={len(r1.parsed_positions)}, es_eco={r1.es_eco}")

# Check echo detection
is_echo = parser._es_eco_del_prompt(test1)
print(f"  echo detection: {is_echo}")

# Check JSON extraction
json_result = parser._extraer_json(test1)
print(f"  _extraer_json: {json_result is not None}")

# Test with instruction echo + JSON (what might happen)
test2 = 'Eres uno de tres programadores independientes.\nResponde en JSON dentro de un bloque.\n```json\n{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "nuevo"}]}\n```'
r2 = parser.parsear('chatgpt', test2, ronda=1)
print(f"\nTest 2 - echo + markdown JSON: exito={r2.exito}, positions={len(r2.parsed_positions)}, es_eco={r2.es_eco}")

# Check what _procesar_texto_libre does with JSON-like text
test3 = 'JSON{"puntos": [{"titulo": "Arquitectura por capas", "texto": "Acepto la separación", "posicion": "acepta"}]}'
r3 = parser.parsear('chatgpt', test3, ronda=2)
print(f"\nTest 3 - single line JSON: exito={r3.exito}, positions={len(r3.parsed_positions)}, es_eco={r3.es_eco}")

# Check the echo detection step by step
print("\n--- Echo detection debug for test3 ---")
test3_lower = test3.lower().strip()
instrucciones_clave = [
    "eres uno de tres programadores",
    "responde en json dentro de un bloque",
    "el json debe tener esta estructura",
    "importante: responde en json",
    "no asumas que las otras",
    "identifica todos los aspectos",
]
coincide = sum(1 for inst in instrucciones_clave if inst in test3_lower)
print(f"  coincide_instrucciones: {coincide}")
