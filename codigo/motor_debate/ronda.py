# -*- coding: utf-8 -*-
"""Ronda de debate y parser de respuestas estructuradas.

Una ronda consiste en enviar un prompt a las 3 IAs y recopilar
sus respuestas. El parser extrae las posiciones individuales
sobre cada punto de discusión de la respuesta de cada IA.

El parser busca JSON estructurado en la respuesta. Si no lo
encuentra, usa heurísticas para extraer puntos del texto libre.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from .punto_debate import PosicionIA


@dataclass
class RespuestaRonda:
    """Respuesta de una IA en una ronda concreta."""

    ia: str = ""
    texto: str = ""
    exito: bool = True
    error: str = ""
    ronda: int = 0
    parsed_positions: list = field(default_factory=list)
    nuevas_objeciones: list = field(default_factory=list)
    signal_fin: bool = False
    es_eco: bool = False


@dataclass
class RondaResultado:
    """Resultado completo de una ronda de debate."""

    numero: int = 0
    prompt: str = ""
    respuestas: dict = field(default_factory=dict)
    posiciones_extraidas: dict = field(default_factory=dict)
    nuevos_puntos: list = field(default_factory=list)
    signal_fin: list = field(default_factory=list)

    @property
    def todas_exitosas(self) -> bool:
        return all(r.exito for r in self.respuestas.values())

    @property
    def ias_que_senalan_fin(self) -> list[str]:
        return [
            ia for ia, resp in self.respuestas.items()
            if resp.signal_fin
        ]


class ParserRespuestas:
    """Extrae posiciones estructuradas de las respuestas de las IAs.

    Busca JSON en la respuesta con el formato:
    {
        "puntos": [
            {
                "titulo": "...",
                "texto": "...",
                "posicion": "acepta|rechaza|modifica|nuevo",
                "punto_referencia": "id_del_punto_existente (si aplica)",
                "accepta_puntos": ["id1", "id2"],
                "rechaza_puntos": ["id1", "id2"],
                "nuevas_objeciones": ["objecion1", "objecion2"]
            }
        ],
        "fin_debate": false,
        "resumen_posicion": "..."
    }

    Si no encuentra JSON válido, usa extracción heurística.
    """

    def parsear(self, ia: str, texto: str, ronda: int = 0) -> RespuestaRonda:
        """Parsea la respuesta de una IA y extrae posiciones.

        Args:
            ia: Nombre de la IA (chatgpt, claude, opencode).
            texto: Texto completo de la respuesta.
            ronda: Número de ronda actual.

        Returns:
            RespuestaRonda con posiciones extraídas.
        """
        resultado = RespuestaRonda(ia=ia, texto=texto, ronda=ronda)

        if not texto or not texto.strip():
            resultado.exito = False
            resultado.error = "Respuesta vacía"
            return resultado

        if self._es_eco_del_prompt(texto):
            resultado.exito = False
            resultado.es_eco = True
            resultado.error = "La IA devolvió el prompt en vez de responder"
            return resultado

        parsed = self._extraer_json(texto)

        if parsed is not None:
            self._procesar_json(resultado, parsed)
        else:
            self._procesar_texto_libre(resultado, texto)

        return resultado

    def _extraer_json(self, texto: str) -> Optional[dict]:
        """Intenta extraer JSON de la respuesta.

        Busca en orden:
        1. Bloque de código markdown (```json ... ```)
        2. Cualquier bloque de código (``` ... ```)
        3. JSON completo con tracking de llaves (soporta anidamiento)
        4. JSON truncado (llaves desbalanceadas)
        """
        match = re.search(r"```json\s*\n(.*?)\n\s*```", texto, re.DOTALL)
        if match:
            return self._parsear_json_seguro(match.group(1))

        match = re.search(r"```\s*\n(.*?)\n\s*```", texto, re.DOTALL)
        if match:
            return self._parsear_json_seguro(match.group(1))

        resultado = self._extraer_json_con_tracking(texto)
        if resultado is not None:
            return resultado

        resultado_truncado = self._extraer_json_truncado(texto)
        if resultado_truncado is not None:
            return resultado_truncado

        return None

    def _extraer_json_truncado(self, texto: str) -> Optional[dict]:
        """Extrae JSON truncado cortando en el último objeto completo.

        Cuando la respuesta se corta antes de completar el JSON,
        busca el último cierre de objeto (},] o }]) y cierra la estructura.
        """
        texto_limpio = texto.strip()
        prefijo_json = texto_limpio.lower().startswith("json")
        if prefijo_json:
            json_start = texto_limpio.find("{")
            if json_start >= 0:
                texto_limpio = texto_limpio[json_start:]

        if not texto_limpio.startswith("{"):
            return None

        for i in range(len(texto_limpio) - 1, 0, -1):
            if texto_limpio[i] == '}' and i + 1 < len(texto_limpio):
                siguiente = texto_limpio[i + 1]
                if siguiente in (',', ']', '}', ' ', '\n', '\r'):
                    candidato = texto_limpio[:i + 1]

                    opens_array = candidato.count('[')
                    closes_array = candidato.count(']')
                    opens_obj = candidato.count('{')
                    closes_obj = candidato.count('}')

                    if closes_obj >= opens_obj and closes_array >= opens_array:
                        result = self._parsear_json_seguro(candidato)
                        if result and isinstance(result, dict) and "puntos" in result:
                            return result

                    candidato_cerrar = candidato
                    for _ in range(opens_array - closes_array):
                        candidato_cerrar += "]"
                    for _ in range(opens_obj - closes_obj):
                        candidato_cerrar += "}"

                    result = self._parsear_json_seguro(candidato_cerrar)
                    if result and isinstance(result, dict) and "puntos" in result:
                        return result

        return None

    def _es_eco_del_prompt(self, texto: str) -> bool:
        """Detecta si la respuesta es un eco del prompt en vez de una respuesta real.

        Señales de eco:
        - Contiene fragments largos del prompt original (>50 chars consecutivos)
        - El texto coincide significativamente con patrones de instrucciones
        - No contiene contenido sustantivo más allá de las instrucciones
        """
        texto_lower = texto.lower().strip()

        instrucciones_clave = [
            "eres uno de tres programadores",
            "responde en json dentro de un bloque",
            "el json debe tener esta estructura",
            "importante: responde en json",
            "no asumas que las otras",
            "identifica todos los aspectos",
        ]

        coincide_instrucciones = sum(
            1 for inst in instrucciones_clave
            if inst in texto_lower
        )

        if coincide_instrucciones >= 2:
            tiene_contenido_real = bool(
                re.search(r"(?:puntos|posicion|acepta|rechaza|modifica|nuevo)", texto_lower)
            )

            if not tiene_contenido_real:
                return True

            lineas = texto.strip().split("\n")
            lineas_sustantivas = 0
            for linea in lineas:
                linea_l = linea.strip().lower()
                if not linea_l:
                    continue
                es_instruccion = any(
                    inst in linea_l
                    for inst in instrucciones_clave
                )
                es_ejemplo = bool(re.match(r"^(1\.|2\.|3\.|4\.|5\.|\-|\*|{|\}|\"|\[|\])", linea_l))
                if not es_instruccion and not es_ejemplo:
                    lineas_sustantivas += 1

            if lineas_sustantivas <= 1:
                return True

        return False

    def _extraer_json_con_tracking(self, texto: str) -> Optional[dict]:
        """Extrae JSON usando tracking de llaves para soportar anidamiento.

        Busca cada '{' en el texto, trackea profundidad de llaves,
        y verifica si el objeto resultante contiene "puntos".
        """
        for inicio_busqueda in range(len(texto)):
            if texto[inicio_busqueda] != "{":
                continue

            profundidad = 0
            dentro_cadena = False
            escape = False

            for i in range(inicio_busqueda, len(texto)):
                c = texto[i]

                if escape:
                    escape = False
                    continue

                if c == "\\":
                    escape = True
                    continue

                if c == '"' and not escape:
                    dentro_cadena = not dentro_cadena
                    continue

                if dentro_cadena:
                    continue

                if c == "{":
                    profundidad += 1
                elif c == "}":
                    profundidad -= 1
                    if profundidad == 0:
                        candidato = texto[inicio_busqueda : i + 1]
                        result = self._parsear_json_seguro(candidato)
                        if result and isinstance(result, dict) and "puntos" in result:
                            return result
                        break

        return None

    @staticmethod
    def _normalizar_claves(obj):
        """Normaliza claves de dicts quitando espacios extra."""
        if isinstance(obj, dict):
            return {
                k.strip(): ParserRespuestas._normalizar_claves(v)
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [ParserRespuestas._normalizar_claves(item) for item in obj]
        return obj

    def _parsear_json_seguro(self, texto_json: str) -> Optional[dict]:
        """Parsea JSON manejando errores comunes."""
        texto_limpio = texto_json.strip()
        try:
            resultado = json.loads(texto_limpio)
            return self._normalizar_claves(resultado)
        except json.JSONDecodeError:
            pass

        texto_limpio = re.sub(r",\s*([}\]])", r"\1", texto_limpio)
        texto_limpio = re.sub(r"'", '"', texto_limpio)
        try:
            resultado = json.loads(texto_limpio)
            return self._normalizar_claves(resultado)
        except json.JSONDecodeError:
            return None

    def _procesar_json(self, resultado: RespuestaRonda, parsed: dict):
        """Procesa JSON estructurado en posiciones."""
        resultado.signal_fin = parsed.get("fin_debate", False)

        puntos = parsed.get("puntos", [])
        for punto in puntos:
            if not isinstance(punto, dict):
                continue

            titulo = punto.get("titulo", "").strip()
            if not titulo:
                continue

            pos = PosicionIA(
                ia=resultado.ia,
                posicion=punto.get("posicion", "acepta"),
                titulo=titulo,
                texto_completo=punto.get("texto", titulo),
                ronda=resultado.ronda,
                punto_referencia=punto.get("punto_referencia", ""),
                accepta_puntos=punto.get("accepta_puntos", []),
                rechaza_puntos=punto.get("rechaza_puntos", []),
            )
            resultado.parsed_positions.append(pos)

        objeciones = parsed.get("nuevas_objeciones", [])
        resultado.nuevas_objeciones = [
            o for o in objeciones if isinstance(o, str) and o.strip()
        ]

    def _procesar_texto_libre(
        self, resultado: RespuestaRonda, texto: str
    ):
        """Extracción heurística cuando no hay JSON válido.

        Detecta posición (acepta/rechaza/modifica/pendiente) por palabras clave.
        Si no hay evidencia clara, marca como pendiente.
        """
        lineas = texto.strip().split("\n")
        punto_actual = None
        texto_punto = []

        for linea in lineas:
            linea_limpia = linea.strip()
            if not linea_limpia:
                if punto_actual and texto_punto:
                    texto_punto.append("")
                continue

            es_nuevo_punto = bool(
                re.match(r"^(\d+[\.\)]\s+|\-\s+|\*\s+)", linea_limpia)
            )

            if es_nuevo_punto:
                if punto_actual and texto_punto:
                    texto_completo = "\n".join(texto_punto).strip()
                    posicion = self._inferir_posicion(texto_completo)
                    resultado.parsed_positions.append(
                        PosicionIA(
                            ia=resultado.ia,
                            posicion=posicion,
                            texto_completo=texto_completo,
                            ronda=resultado.ronda,
                        )
                    )

                punto_actual = re.sub(r"^(\d+[\.\)]\s+|\-\s+|\*\s+)", "", linea_limpia)
                texto_punto = [punto_actual]
            elif punto_actual:
                texto_punto.append(linea_limpia)

        if punto_actual and texto_punto:
            texto_completo = "\n".join(texto_punto).strip()
            posicion = self._inferir_posicion(texto_completo)
            resultado.parsed_positions.append(
                PosicionIA(
                    ia=resultado.ia,
                    posicion=posicion,
                    texto_completo=texto_completo,
                    ronda=resultado.ronda,
                )
            )

        texto_lower = texto.lower()
        senales_fin = [
            "no hay nada nuevo que agregar",
            "estoy de acuerdo con todo",
            "las tres propuestas son equivalentes",
            "no tengo objeciones",
            "el debate puede finalizar",
        ]
        resultado.signal_fin = any(s in texto_lower for s in senales_fin)

    def _inferir_posicion(self, texto: str) -> str:
        """Infiere la posición de un punto en texto libre.

        Analiza palabras clave para determinar si el texto expresa:
        - acepta: acuerdo, confirmación
        - rechaza: desacuerdo, objeción
        - modifica: sugerencia de cambio
        - pendiente: sin evidencia clara
        """
        texto_lower = texto.lower()

        patron_rechaza = re.compile(
            r"\b("
            r"no\s+(?:estoy\s+)?de\s+acuerdo|"
            r"incorrecto|error|problema|"
            r"rechaz|descart|opongo|objecion|objeto|"
            r"no\s+(?:es|funciona|vale|tiene\s+sentido|cumple)|"
            r"en\s+desacuerdo|"
            r"preocupacion|"
            r"no\s+lo\s+(?:usaria|recomendaria)|"
            r"mejor\s+(?:no|evitar)|"
            r"risco|peligro|"
            r"no\s+(?:aporta|resuelve|mejora)"
            r")\b"
        )

        patron_modifica = re.compile(
            r"\b("
            r"sin\s+embargo|no obstante|"
            r"podria\s+(?:mejor|agregar|incluir|añadir|cambiar|modificar|ajustar)|"
            r"sugiero|propongo|recomiendo|"
            r"seria\s+(?:mejor|ideal|preferible)|"
            r"una\s+alternativa|"
            r"complementar|complemento|"
            r"agregar|añadir|incluir|"
            r"modificar|cambiar|ajustar|"
            r"pero|aunque|excepto|"
            r"con\s+(?:la\s+)?condicion|"
            r"siempre\s+que|"
            r"dependiendo\s+de|"
            r"parte\s+de\s+acuerdo|"
            r"no\s+totalmente|"
            r"matiz|"
            r"version\s+alternativa"
            r")\b"
        )

        patron_acepta = re.compile(
            r"\b("
            r"de\s+acuerdo|correcto|exacto|bien|excelente|"
            r"concuerdo|coincido|totalmente|"
            r"acepto|apoyo|respaldo|"
            r"si|afirmativo|"
            r"buena\s+(?:idea|opcion|propuesta|sugerencia)|"
            r"me\s+(?:gusta|parece| parece\s+bien|encanta)|"
            r"sound|good|great|perfect|"
            r"valido|pertinente|relevante|"
            r"tambien\s+(?:lo|la|pienso|opino|creo)|"
            r"comparto|"
            r"este\s+punto\s+es\s+importante|"
            r"todo\s+correcto|"
            r"no\s+(?:tengo|hay)\s+(?:objecion|problema|duda)"
            r")\b"
        )

        rechazos = len(patron_rechaza.findall(texto_lower))
        modificaciones = len(patron_modifica.findall(texto_lower))
        aceptos = len(patron_acepta.findall(texto_lower))

        max_rechazos = max(rechazos, modificaciones, aceptos)
        if max_rechazos == 0:
            return "pendiente"

        if rechazos > 0 and rechazos >= modificaciones and rechazos >= aceptos:
            return "rechaza"

        if modificaciones > 0 and modificaciones > rechazos and modificaciones >= aceptos:
            return "modifica"

        if aceptos > 0 and aceptos > rechazos and aceptos > modificaciones:
            return "acepta"

        return "pendiente"

    def _normalizar_texto(self, texto: str) -> str:
        """Normaliza texto para comparación."""
        texto = texto.lower().strip()
        texto = re.sub(r"[^\w\s]", " ", texto)
        texto = re.sub(r"\s+", " ", texto)
        return texto

    def normalizar_texto(self, texto: str) -> str:
        """Normaliza texto para comparación (método público)."""
        return self._normalizar_texto(texto)

    def coinsiden_titulos(self, titulo1: str, titulo2: str, umbral: float = 0.5) -> bool:
        """Determina si dos titulos refieren al mismo punto."""
        t1 = self._normalizar_texto(titulo1)
        t2 = self._normalizar_texto(titulo2)

        if t1 == t2:
            return True

        if t1 in t2 or t2 in t1:
            return True

        palabras1 = set(t1.split())
        palabras2 = set(t2.split())

        if not palabras1 or not palabras2:
            return False

        interseccion = palabras1 & palabras2
        union = palabras1 | palabras2
        similitud = len(interseccion) / len(union)

        return similitud >= umbral
