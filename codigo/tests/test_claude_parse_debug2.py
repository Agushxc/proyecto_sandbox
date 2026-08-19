# -*- coding: utf-8 -*-
"""Debug Claude's actual JSON format with spaces in keys."""
import sys, os, json
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

# Simulate Claude's EXACT format from the test output
# "json{" puntos": [{" titulo": "Reconocimiento..."
# Note: spaces inside JSON keys
test_spaces = 'json{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "acepta"}]}'
r1 = parser.parsear('claude', test_spaces, ronda=3)
print(f"No spaces: positions={len(r1.parsed_positions)}")

# With spaces in keys (Claude does this)
test_with_spaces = 'json{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "acepta"}]}'
r2 = parser.parsear('claude', test_with_spaces, ronda=3)
print(f"With spaces: positions={len(r2.parsed_positions)}")

# The actual text from ronda 4 shows: 
# Texto: json{" puntos": [{" titulo": "Información insuficiente...
# Let's test the EXACT format
test_exact = 'json{"puntos": [{"titulo": "Informacion insuficiente", "texto": "Acepto", "posicion": "acepta"}]}'
r3 = parser.parsear('claude', test_exact, ronda=4)
print(f"Exact ronda 4: positions={len(r3.parsed_positions)}")

# Now check: does json.loads handle spaces in keys?
try:
    parsed = json.loads('{"puntos": [{"titulo": "Test"}]}')
    print(f"\njson.loads with spaces: OK, keys={list(parsed.keys())}")
except Exception as e:
    print(f"\njson.loads with spaces: ERROR {e}")

# Check: what does the parser actually see?
# The response from ronda 3 shows:
# "json{" puntos": [{" titulo": "Reconocimiento de limitación de información en ronda anterior", " texto": "Acepto la observación de ChatGPT: la respuest..."
# The output was truncated. Let's check the FULL text of what Claude sent

# Actually, the issue might be different. Let me check the raw response text.
# From the test log, Claude's response starts with:
# "json{" puntos": [{" titulo": "Reconocimiento de limitación de información en ronda anterior", " texto": "Acepto la observación de ChatGPT: la respuest..."
# And the parser got 0 positions.
# But the PREVIEW was truncated at 150 chars. Let's see if the full response is actually the prompt echoed back.

# Let me check what _extraer_json does with the exact format
test_raw = 'json{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "acepta"}]}'
json_result = parser._extraer_json(test_raw)
print(f"\n_extraer_json: {json_result}")
print(f"  type: {type(json_result)}")
if json_result:
    print(f"  has 'puntos': {'puntos' in json_result}")
    if 'puntos' in json_result:
        print(f"  puntos count: {len(json_result['puntos'])}")

# Check echo detection
test_echo = 'json{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "acepta"}]}'
is_echo = parser._es_eco_del_prompt(test_echo)
print(f"\n_echo detection: {is_echo}")
