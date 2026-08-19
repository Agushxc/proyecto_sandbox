# -*- coding: utf-8 -*-
"""Constructor de contexto para rondas de debate.

Construye los prompts que cada IA recibe en cada ronda,
incluyendo solo la información relevante y necesaria.

Ronda 1: Prompt original + instrucciones de análisis.
Ronda N: Estado del debate + puntos pendientes + respuestas previas + instrucciones.
"""

from typing import Optional

from .punto_debate import EstadoPunto, PuntoDebate
from .ronda import RespuestaRonda


class ConstructorContexto:
    """Construye prompts contextualizados para cada ronda del debate."""

    FORMATO_RESPUESTA = """IMPORTANTE: Responde en JSON dentro de un bloque de código markdown (```json).
El JSON debe tener esta estructura:
{
    "puntos": [
        {
            "titulo": "título breve del punto",
            "texto": "descripción detallada del punto (1-3 oraciones)",
            "posicion": "acepta|rechaza|modifica|nuevo",
            "punto_referencia": "id_del_punto_si_es_respuesta_a_otro (opcional)",
            "accepta_puntos": ["id1", "id2"],
            "rechaza_puntos": ["id3"],
            "nuevas_objeciones": ["objeción nueva si la hay"]
        }
    ],
    "fin_debate": false,
    "resumen_posicion": "resumen breve de tu posición general"
}

REGLAS:
- Cada punto DISTINTO que menciones debe ser un elemento separado en "puntos".
- Si aceptas un punto existente, usa "posicion": "acepta" y pon su id en "accepta_puntos".
- Si rechazas un punto existente, usa "posicion": "rechaza" y justifica en "texto".
- Si modificas un punto, usa "posicion": "modifica" y describe el cambio.
- Si propones algo nuevo que nadie mencionó, usa "posicion": "nuevo".
- Si consideras que el debate puede finalizar, pon "fin_debate": true.
- NO agrupes múltiples ideas en un solo punto.
- Sé conciso pero completo en cada punto."""

    def __init__(self, nombres_ias: list[str]):
        self._nombres_ias = nombres_ias

    def construir_ronda_1(self, prompt_inicial: str) -> str:
        """Construye el prompt para la primera ronda.

        En la ronda 1, cada IA analiza el problema original
        y propone sus puntos sin conocer las respuestas de otras.
        """
        return f"""Eres uno de tres programadores/analistas independientes participando en un debate técnico.

Tu tarea: Analizar el siguiente problema y proponer una solución completa.

PROBLEMA:
{prompt_inicial}

INSTRUCCIONES:
1. Analiza el problema desde tu perspectiva como experto.
2. Identifica TODOS los aspectos relevantes: arquitectura, implementación, UX, rendimiento, mantenibilidad, etc.
3. Propón soluciones concretas para cada aspecto.
4. Sé específico: menciona libraries, patrones, estructuras de archivos, etc.
5. No asumas que las otras IAs propondrán lo mismo. Piensa independientemente.

{self.FORMATO_RESPUESTA}"""

    def construir_ronda_n(
        self,
        prompt_inicial: str,
        num_ronda: int,
        puntos_resueltos: list[PuntoDebate],
        posiciones_actuales: dict[str, dict],
        puntos_pendientes: list[PuntoDebate],
        respuestas_anteriores: dict[str, RespuestaRonda],
        historial_posiciones: Optional[dict] = None,
    ) -> str:
        """Construye el prompt para rondas subsecuentes.

        Incluye:
        - El prompt original
        - Estado actual del debate (puntos resueltos y pendientes)
        - Respuestas de las otras IAs de la ronda anterior
        - Instrucciones para analizar, aceptar/rechazar y proponer
        """
        partes = []

        partes.append(
            f"Eres uno de tres programadores/analistas independientes. "
            f"Esta es la ronda {num_ronda} de un debate técnico."
        )
        partes.append(f"\nPROBLEMA ORIGINAL:\n{prompt_inicial}")

        if puntos_resueltos:
            partes.append("\n--- PUNTOS YA RESUELTOS (consenso alcanzado) ---")
            for p in puntos_resueltos[-3:]:
                aceptos = ", ".join(p.aceptado_por) if p.aceptado_por else "todos"
                partes.append(
                    f"  [{p.id}] {p.titulo}\n"
                    f"    Descripción: {p.descripcion[:150]}\n"
                    f"    Aceptado por: {aceptos}"
                )
            if len(puntos_resueltos) > 3:
                partes.append(
                    f"  [... {len(puntos_resueltos) - 3} puntos resueltos anteriores omitidos ...]"
                )

        if puntos_pendientes:
            partes.append("\n--- PUNTOS EN DISCUSIÓN ---")
            puntos_a_mostrar = puntos_pendientes[-10:]
            for p in puntos_a_mostrar:
                partes.append(self._formato_punto_discusion(p, historial_posiciones))
            if len(puntos_pendientes) > 10:
                partes.append(
                    f"  [... {len(puntos_pendientes) - 10} puntos anteriores omitidos ...]"
                )

        if respuestas_anteriores:
            partes.append("\n--- RESPUESTAS DE LAS OTRAS IAs (ronda anterior) ---")
            for ia, resp in respuestas_anteriores.items():
                if resp.exito:
                    resumen = self._resumir_respuesta(resp.texto)
                    partes.append(f"\n[{ia.upper()}]:\n{resumen}")

        partes.append(f"""
INSTRUCCIONES PARA LA RONDA {num_ronda}:
1. Revisa los puntos en discusión y las posiciones de las otras IAs.
2. Para CADA punto en discusión, indica si lo aceptas, rechazas o modifies.
3. Si detectas errores u omisiones en las propuestas de otras IAs, señálalos.
4. Conserva ideas válidas aunque solamente una IA las haya propuesto.
5. Si tienes un nuevo punto que nadie mencionó, agrégarlo.
6. Justifica cualquier cambio de posición.
7. Si consideras que todos los puntos están resueltos, indica fin_debate: true.

{self.FORMATO_RESPUESTA}""")

        return "\n".join(partes)

    def _formato_punto_discusion(
        self,
        punto: PuntoDebate,
        historial_posiciones: Optional[dict] = None,
    ) -> str:
        """Formatea un punto de discusión para el prompt."""
        lineas = [
            f"\n  [{punto.id}] {punto.titulo} "
            f"(propuesto por {punto.propuesto_por}, "
            f"estado: {punto.estado.value})"
        ]
        lineas.append(f"    Descripción: {punto.descripcion}")

        if punto.posiciones:
            lineas.append("    Posiciones:")
            for ia, pos in punto.posiciones.items():
                simbolo = {"acepta": "+", "rechaza": "-", "modifica": "~"}.get(
                    pos.posicion, "?"
                )
                lineas.append(
                    f"      {simbolo} [{ia}]: {pos.posicion}"
                    f" — {pos.texto_completo[:100]}"
                )

        if historial_posiciones and punto.id in historial_posiciones:
            hist = historial_posiciones[punto.id]
            if len(hist) > 1:
                lineas.append("    Evolución:")
                for entrada in hist[-2:]:
                    lineas.append(
                        f"      Ronda {entrada.get('ronda', '?')}: "
                        f"{entrada.get('ia', '?')} → {entrada.get('posicion', '?')}"
                    )

        return "\n".join(lineas)

    def _resumir_respuesta(self, texto: str, max_caracteres: int = 300) -> str:
        """Resume una respuesta manteniendo información importante.

        Estrategia:
        - Si la respuesta es corta (≤ max_caracteres), la retorna completa.
        - Si es larga, conserva el inicio (donde suelen estar las posiciones)
          y el final (donde suelen estar las conclusiones), con indicador
          de contenido omitido en el medio.
        """
        if len(texto) <= max_caracteres:
            return texto

        mitad = max_caracteres // 2
        texto_inicio = texto[:mitad]
        texto_fin = texto[-mitad:]

        for fin_sentencia in ["\n\n", "\n", ". ", " "]:
            corte = texto_inicio.rfind(fin_sentencia)
            if corte > max_caracteres // 4:
                texto_inicio = texto_inicio[:corte + 1]
                break

        for inicio_sentencia in ["\n\n", "\n", ". ", " "]:
            corte = texto_fin.find(inicio_sentencia)
            if corte != -1 and corte < len(texto_fin) // 2:
                texto_fin = texto_fin[corte + 1:]
                break

        omitidos = len(texto) - len(texto_inicio) - len(texto_fin)
        return f"{texto_inicio}\n\n[... {omitidos} caracteres omitidos ...]\n\n{texto_fin}"

    def construir_prompt_final(
        self,
        prompt_inicial: str,
        puntos_finales: list[PuntoDebate],
    ) -> str:
        """Construye un prompt para que cada IA genere la solución final."""
        partes = [
            "El debate ha concluido. A continuación se presenta la solución "
            "consensuada o los puntos finales. Por favor, genera la implementación "
            "completa basándote en estos puntos.\n",
            f"PROBLEMA ORIGINAL:\n{prompt_inicial}\n",
            "SOLUCIÓN CONSENSUADA:",
        ]

        for i, p in enumerate(puntos_finales, 1):
            partes.append(
                f"\n{i}. {p.titulo}\n   {p.descripcion}"
            )
            if p.posiciones:
                partes.append("   Posiciones:")
                for ia, pos in p.posiciones.items():
                    partes.append(f"     - {ia}: {pos.posicion}")

        return "\n".join(partes)
