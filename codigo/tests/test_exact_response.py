# -*- coding: utf-8 -*-
"""Test with the EXACT ChatGPT response from the saved debate."""
import sys, os, json
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

# Load the actual saved debate to get the real ChatGPT response
with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_fb98a7f5.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

for ronda_data in data['rondas']:
    if ronda_data['ia'] == 'chatgpt' and ronda_data['texto']:
        texto = ronda_data['texto']
        print(f"Ronda {ronda_data['ronda']}:")
        print(f"  Texto length: {len(texto)}")
        print(f"  Starts with: {texto[:30]}")
        
        # Check echo detection
        is_echo = parser._es_eco_del_prompt(texto)
        print(f"  es_eco: {is_echo}")
        
        # Check JSON extraction
        json_result = parser._extraer_json(texto)
        print(f"  _extraer_json: {json_result is not None}")
        if json_result:
            print(f"  Keys: {list(json_result.keys())}")
            if 'puntos' in json_result:
                print(f"  Puntos count: {len(json_result['puntos'])}")
        
        # Full parse
        parsed = parser.parsear('chatgpt', texto, ronda=ronda_data['ronda'])
        print(f"  Parsed: exito={parsed.exito}, positions={len(parsed.parsed_positions)}, es_eco={parsed.es_eco}")
        print(f"  Error: {parsed.error}")
        print()
