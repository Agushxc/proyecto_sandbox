# -*- coding: utf-8 -*-
import sys, os, time
sys.path.insert(0, r'C:\proyecto_sandbox\codigo')
from claude_integration import ClaudeIntegration, ClaudeConfig

claude = ClaudeIntegration(config=ClaudeConfig(nombre='claude', timeout_respuesta=60, tiempo_estabilizacion=3))
ok = claude.iniciar()
print(f'iniciar: {ok}')

if ok:
    conv = claude.nueva_conversacion()
    print(f'conv: {conv.id}')
    
    resp = claude.enviar_prompt('Deci solamente: HOLA_CLAUDE', conversacion=conv)
    print(f'Simple prompt - exito: {resp.exito}, texto: {resp.texto[:100]}')

    resp2 = claude.enviar_prompt(
        'Proponi 3 ideas para mejorar una app de Tkinter. '
        'Respondi en JSON con estructura puntos titulo posicion nuevo',
        conversacion=conv
    )
    print(f'Debate prompt - exito: {resp2.exito}, texto: {resp2.texto[:300]}')
