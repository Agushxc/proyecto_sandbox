# -*- coding: utf-8 -*-
"""Debug truncated JSON extraction step by step."""
import sys, os, json
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_fb98a7f5.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

texto = data['rondas'][0]['texto']
print(f"Texto length: {len(texto)}")
print(f"First 50: {repr(texto[:50])}")
print(f"Last 50: {repr(texto[-50:])}")

# Find first {
idx = texto.find('{')
print(f"First {{ at index: {idx}")

# Try manual brace closing
subtexto = texto[idx:]
opens = subtexto.count('{')
closes = subtexto.count('}')
print(f"opens={opens}, closes={closes}")

# Close the braces
candidato = subtexto + "}" * (opens - closes)
print(f"Candidate length: {len(candidato)}")
print(f"Last 30 of candidate: {repr(candidato[-30:])}")

# Try parsing
try:
    parsed = json.loads(candidato)
    print(f"json.loads OK: {list(parsed.keys())}")
except json.JSONDecodeError as e:
    print(f"json.loads FAILED: {e}")
    # Try the alternative: cut at last valid }
    idx_last_close = candidato.rfind("}")
    if idx_last_close > 0:
        candidato_cortado = candidato[:idx_last_close + 1]
        print(f"\nTrying cortado (len={len(candidato_cortado)})...")
        try:
            parsed2 = json.loads(candidato_cortado)
            print(f"OK: {list(parsed2.keys())}")
        except json.JSONDecodeError as e2:
            print(f"Still failed: {e2}")
            # Try more aggressive cutting
            for i in range(len(candidato_cortado), 0, -1):
                try:
                    parsed3 = json.loads(candidato_cortado[:i])
                    print(f"OK at length {i}: {list(parsed3.keys())}")
                    break
                except:
                    continue
