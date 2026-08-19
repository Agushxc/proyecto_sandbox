# -*- coding: utf-8 -*-
"""Debug Claude JSON - check what _extraer_json_con_tracking actually finds."""
import sys, os, json
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_81b0c405.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

texto = data['rondas'][0]['texto']  # Claude ronda 1
print(f"Texto length: {len(texto)}")
print(f"First 100: {repr(texto[:100])}")
print(f"Last 50: {repr(texto[-50:])}")

# Check brace balance
opens = texto.count('{')
closes = texto.count('}')
print(f"Opens: {opens}, Closes: {closes}, Diff: {opens - closes}")

# Try _extraer_json_con_tracking manually
for idx in range(len(texto)):
    if texto[idx] == '{':
        profundidad = 0
        dentro_cadena = False
        escape = False
        for i in range(idx, len(texto)):
            c = texto[i]
            if escape:
                escape = False
                continue
            if c == '\\':
                escape = True
                continue
            if c == '"' and not escape:
                dentro_cadena = not dentro_cadena
                continue
            if dentro_cadena:
                continue
            if c == '{':
                profundidad += 1
            elif c == '}':
                profundidad -= 1
                if profundidad == 0:
                    candidato = texto[idx:i+1]
                    print(f"\nFound complete JSON at index {idx}, length {len(candidato)}")
                    print(f"First 80: {repr(candidato[:80])}")
                    print(f"Last 30: {repr(candidato[-30:])}")
                    result = parser._parsear_json_seguro(candidato)
                    print(f"Parse result: {result is not None}")
                    if result:
                        print(f"Keys: {list(result.keys())}")
                        if 'puntos' in result:
                            print(f"Puntos: {len(result['puntos'])}")
                            for p in result['puntos'][:3]:
                                print(f"  - titulo: {p.get('titulo', 'N/A')[:50]}")
                                print(f"    posicion: {p.get('posicion', 'N/A')}")
                                print(f"    accepta_puntos: {p.get('accepta_puntos', [])}")
                                print(f"    rechaza_puntos: {p.get('rechaza_puntos', [])}")
                    break
        break  # Only check first {
