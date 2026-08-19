# -*- coding: utf-8 -*-
"""Verify truncated JSON extraction works with real ChatGPT response."""
import sys, os, json
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_fb98a7f5.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

for ronda_data in data['rondas']:
    if ronda_data['ia'] == 'chatgpt' and ronda_data['texto']:
        texto = ronda_data['texto']
        opens = texto.count('{')
        closes = texto.count('}')
        print(f"Ronda {ronda_data['ronda']}: opens={opens}, closes={closes}, diff={opens-closes}")

        json_result = parser._extraer_json(texto)
        print(f"  _extraer_json: {json_result is not None}")
        if json_result:
            if 'puntos' in json_result:
                print(f"  Puntos: {len(json_result['puntos'])}")
                for p in json_result['puntos'][:3]:
                    print(f"    - [{p.get('posicion')}] {p.get('titulo')}")
                if len(json_result['puntos']) > 3:
                    print(f"    ... y {len(json_result['puntos'])-3} mas")

        parsed = parser.parsear('chatgpt', texto, ronda=ronda_data['ronda'])
        print(f"  Parsed: positions={len(parsed.parsed_positions)}")
        print()
