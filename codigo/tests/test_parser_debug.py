# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

# Simulate ChatGPT-style (JSON prefix, no code block)
test_chatgpt = 'JSON{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "nuevo"}]}'
r1 = parser.parsear('chatgpt', test_chatgpt, ronda=1)
print(f'ChatGPT prefix style: exito={r1.exito}, positions={len(r1.parsed_positions)}')

# Simulate Claude-style
test_claude = 'json{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "nuevo"}]}'
r2 = parser.parsear('claude', test_claude, ronda=1)
print(f'Claude prefix style: exito={r2.exito}, positions={len(r2.parsed_positions)}')

# Simulate markdown block (OpenCode style)
test_opencode = '```json\n{"puntos": [{"titulo": "Test", "texto": "Desc", "posicion": "nuevo"}]}\n```'
r3 = parser.parsear('opencode', test_opencode, ronda=1)
print(f'OpenCode markdown style: exito={r3.exito}, positions={len(r3.parsed_positions)}')

# Test raw extraction directly
print()
print('Raw extraction:')
raw1 = parser._extraer_json_con_tracking(test_chatgpt)
print(f'  ChatGPT prefix: {raw1}')
raw2 = parser._extraer_json_con_tracking(test_claude)
print(f'  Claude prefix: {raw2}')
raw3 = parser._extraer_json(test_chatgpt)
print(f'  _extraer_json ChatGPT: {raw3}')

# Test with spaces in keys (Claude sometimes does this)
test_spaces = 'json{"puntos": [{"titulo": "Test"}]}'
raw_spaces = parser._extraer_json(test_spaces)
print(f'  Spaces in keys: {raw_spaces}')
