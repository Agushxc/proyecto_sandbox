# -*- coding: utf-8 -*-
"""Verify Claude JSON is now parsed correctly with key normalization."""
import json, sys
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_81b0c405.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

for r in d['rondas']:
    if r['ia'] == 'claude' and r['texto']:
        texto = r['texto']
        parsed = parser.parsear('claude', texto, ronda=r['ronda'])
        print(f"Ronda {r['ronda']}: positions={len(parsed.parsed_positions)}")
        for p in parsed.parsed_positions[:3]:
            print(f"  - [{p.posicion}] {p.titulo[:60]}")
            if p.accepta_puntos:
                print(f"    accepta: {p.accepta_puntos}")
            if p.rechaza_puntos:
                print(f"    rechaza: {p.rechaza_puntos}")
        print()
