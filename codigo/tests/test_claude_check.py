# -*- coding: utf-8 -*-
"""Check Claude's actual response text from saved debate."""
import json, sys

with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_81b0c405.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

for r in d['rondas']:
    if r['ia'] == 'claude':
        texto = r['texto']
        print(f"Ronda {r['ronda']}: texto_len={len(texto)}, exito={r['exito']}")
        if texto:
            print(f"  first100: {repr(texto[:100])}")
            # Check if tracking works
            for idx in range(min(10, len(texto))):
                if texto[idx] == '{':
                    print(f"  First {{ found at index {idx}")
                    break
            else:
                print(f"  NO {{ found in text!")
        else:
            print("  EMPTY TEXT!")
        print()
