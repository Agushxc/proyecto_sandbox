# -*- coding: utf-8 -*-
"""Debug Claude's JSON parsing - gets 0 positions despite valid JSON."""
import sys, os, json
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_81b0c405.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

for ronda_data in data['rondas']:
    if ronda_data['ia'] == 'claude' and ronda_data['texto']:
        texto = ronda_data['texto']
        print(f"Ronda {ronda_data['ronda']}:")
        print(f"  First 80: {repr(texto[:80])}")
        print(f"  Length: {len(texto)}")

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
                for p in json_result['puntos'][:2]:
                    print(f"    - {p.get('titulo', 'NO TITLE')[:50]}")

        # Full parse
        parsed = parser.parsear('claude', texto, ronda=ronda_data['ronda'])
        print(f"  Parsed: exito={parsed.exito}, positions={len(parsed.parsed_positions)}, es_eco={parsed.es_eco}")
        print(f"  Error: {parsed.error}")
        print()
