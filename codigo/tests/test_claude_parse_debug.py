# -*- coding: utf-8 -*-
"""Debug why Claude's JSON returns 0 positions."""
import sys, os
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

# Simulate Claude's actual response format from the test
# Claude sends: json{"puntos": [{"titulo": ...}]}
# NOT in a markdown block - starts with "json" prefix

test1 = 'json{"puntos": [{"titulo": "Test point", "texto": "Description", "posicion": "acepta"}]}'
r1 = parser.parsear('claude', test1, ronda=3)
print(f"Test 1 - json prefix: exito={r1.exito}, positions={len(r1.parsed_positions)}")
print(f"  es_eco={r1.es_eco}, error={r1.error}")
if r1.parsed_positions:
    for p in r1.parsed_positions:
        print(f"    [{p.posicion}] {p.titulo}")

# The actual Claude response from ronda 3 had spaces in keys
# json{" puntos": [{" titulo": ...}]}
test2 = 'json{"puntos": [{"titulo": "Acepto la observacion", "texto": "Acepto", "posicion": "acepta", "accepta_puntos": ["punto:abc"]}, {"titulo": "Punto nuevo", "texto": "Propongo algo", "posicion": "nuevo"}]}'
r2 = parser.parsear('claude', test2, ronda=3)
print(f"\nTest 2 - 2 points: exito={r2.exito}, positions={len(r2.parsed_positions)}")
print(f"  es_eco={r2.es_eco}, error={r2.error}")
if r2.parsed_positions:
    for p in r2.parsed_positions:
        print(f"    [{p.posicion}] {p.titulo}")

# Test with actual text from the test output
# From ronda 3: "json{" puntos": [{" titulo": "Reconocimiento de limitacion de informacion en ronda anterior", " texto": "Acepto la observacion de ChatGPT: la respuest..."
# This suggests spaces INSIDE the JSON keys!
test3 = 'json{"puntos": [{"titulo": "Reconocimiento de limitacion", "texto": "Acepto la observacion de ChatGPT", "posicion": "acepta"}]}'
r3 = parser.parsear('claude', test3, ronda=3)
print(f"\nTest 3 - real format: exito={r3.exito}, positions={len(r3.parsed_positions)}")

# Check if the echo detection is triggering incorrectly
test4 = 'json{"puntos": [{"titulo": "Informacion insuficiente: cerrada", "texto": "Acepto la posicion de ChatGPT. Este punto fue limitacion tecnica en rondas anteriores", "posicion": "acepta"}]}'
r4 = parser.parsear('claude', test4, ronda=6)
print(f"\nTest 4 - realistic response: exito={r4.exito}, positions={len(r4.parsed_positions)}")
print(f"  es_eco={r4.es_eco}, error={r4.error}")

# Debug the actual JSON extraction
json_result = parser._extraer_json(test4)
print(f"\n  _extraer_json result: {json_result is not None}")
if json_result:
    print(f"  Keys: {list(json_result.keys())}")
    if 'puntos' in json_result:
        print(f"  Puntos count: {len(json_result['puntos'])}")
        for p in json_result['puntos']:
            print(f"    - {p}")
