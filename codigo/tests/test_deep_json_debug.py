# -*- coding: utf-8 -*-
"""Deep debug of JSON extraction with JSON prefix."""
import sys, os, json
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from motor_debate.ronda import ParserRespuestas

parser = ParserRespuestas()

with open(r'C:\proyecto_sandbox\codigo\tests\debates_reales\debate_fb98a7f5.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

for ronda_data in data['rondas']:
    if ronda_data['ia'] == 'chatgpt' and ronda_data['texto']:
        texto = ronda_data['texto']
        print(f"Ronda {ronda_data['ronda']}:")
        print(f"  First 10 chars repr: {repr(texto[:10])}")
        print(f"  Last 10 chars repr: {repr(texto[-10:])}")
        
        # Check if there's a closing brace
        print(f"  Contains opening brace: {'{' in texto}")
        print(f"  Contains closing brace: {'}' in texto}")
        
        # Count braces
        opens = texto.count('{')
        closes = texto.count('}')
        print(f"  Opening braces: {opens}")
        print(f"  Closing braces: {closes}")
        
        # Try manual brace tracking
        start = texto.find('{')
        if start >= 0:
            depth = 0
            in_string = False
            escape = False
            end = -1
            for i in range(start, len(texto)):
                c = texto[i]
                if escape:
                    escape = False
                    continue
                if c == '\\':
                    escape = True
                    continue
                if c == '"':
                    in_string = not in_string
                    continue
                if in_string:
                    continue
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        end = i
                        break
            print(f"  Brace tracking: start={start}, end={end}")
            if end > start:
                candidate = texto[start:end+1]
                print(f"  Candidate length: {len(candidate)}")
                try:
                    parsed = json.loads(candidate)
                    print(f"  json.loads OK, keys={list(parsed.keys())}")
                    if 'puntos' in parsed:
                        print(f"  puntos count: {len(parsed['puntos'])}")
                except json.JSONDecodeError as e:
                    print(f"  json.loads FAILED: {e}")
        print()
