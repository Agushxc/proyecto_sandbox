# -*- coding: utf-8 -*-
"""Motor de debate deliberativo.

Orquesta el ciclo completo de un debate entre 3 IAs:
1. Envia el prompt inicial y recopila propuestas.
2. Extrae puntos individuales de cada respuesta.
3. En rondas subsiguientes, presenta los puntos y respuestas
   a cada IA para que analicen, acepten, rechazen o modifiquen.
4. Actualiza el estado del debate con cada ronda.
5. Evalua condiciones de finalizacion.
6. Produce un resultado final con puntos resueltos y pendientes.

NO implementa votacion simple. Cada punto se rastrea individualmente
con las posiciones de cada IA. Un punto con 2 a favor y 1 en contra
no se descarta: la objecion se analiza.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

from orquestador import Orquestador, Debate

from .punto_debate import EstadoPunto, PosicionIA, PuntoDebate
from .ronda import RespuestaRonda, RondaResultado, ParserRespuestas
from .contexto import ConstructorContexto
from .finalizacion import EvaluadorFinalizacion, ResultadoFinalizacion, MotivoFin

logger = logging.getLogger("motor_debate")


@dataclass
class DebateEstado:
    """Estado completo y serializable de un debate."""

    prompt_inicial: str = ""
    num_ronda: int = 0
    puntos: list = field(default_factory=list)
    rondas: list = field(default_factory=list)
    finalizado: bool = False
    motivo_fin: str = ""
    resumen_final: str = ""


@dataclass
class RondaEvento:
    """Evento devuelto al caller despues de cada ronda."""

    num_ronda: int = 0
    respuestas: dict = field(default_factory=dict)
    posiciones: dict = field(default_factory=dict)
    nuevos_puntos: list = field(default_factory=list)
    puntos_actualizados: list = field(default_factory=list)
    debe_continuar: bool = True
    resultado_finalizacion: Optional[ResultadoFinalizacion] = None

    @property
    def resumen(self) -> str:
        lineas = [f"--- Ronda {self.num_ronda} ---"]
        for ia, resp in self.respuestas.items():
            if isinstance(resp, RespuestaRonda):
                estado = "OK" if resp.exito else f"ERROR: {resp.error}"
                n_pos = len(resp.parsed_positions)
                lineas.append(f"  {ia}: {estado} ({n_pos} posiciones)")
            else:
                lineas.append(f"  {ia}: {resp}")

        if self.nuevos_puntos:
            lineas.append(f"  Nuevos puntos: {len(self.nuevos_puntos)}")

        if self.resultado_finalizacion:
            lineas.append(f"  Evaluacion: {self.resultado_finalizacion}")

        return "\n".join(lineas)


class MotorDebate:
    """Motor principal de deliberacion entre 3 IAs.

    Coordina el ciclo de debate usando el Orquestador existente.
    Agrega context-building inteligente, extraccion de puntos, y
    evaluacion de finalizacion sobre la infraestructura base.

    Uso:
        motor = MotorDebate(orquestador)
        debate_id = motor.crear_debate("Quiero una ventana de Tkinter...")
        resultado = motor.ejecutar_debate_completo(debate_id)
        print(resultado.resumen_final)
    """

    MAX_PUNTOS_POR_DEBATE = 50

    def __init__(
        self,
        orquestador: Orquestador,
        max_rondas: int = 15,
        max_rondas_sin_progreso: int = 3,
    ):
        self._orquestador = orquestador
        self._parser = ParserRespuestas()
        self._constructor = ConstructorContexto(
            list(orquestador.integraciones_disponibles)
        )
        self._evaluador = EvaluadorFinalizacion(
            max_rondas=max_rondas,
            max_rondas_sin_progreso=max_rondas_sin_progreso,
        )
        self._debates: dict[str, DebateEstado] = {}
        self._debates_orquestador: dict[str, Debate] = {}
        self._permitir_fin_ronda_1: set[str] = set()

    def crear_debate(self, prompt_inicial: str) -> Optional[str]:
        """Crea un nuevo debate y retorna su ID.

        Args:
            prompt_inicial: El problema o prompt a debatir.

        Returns:
            ID del debate, o None si fallo la creacion.
        """
        debate_orq = self._orquestador.crear_debate("")
        if debate_orq is None:
            logger.error("No se pudo crear el debate en el orquestador.")
            return None

        estado = DebateEstado(prompt_inicial=prompt_inicial)
        self._debates[debate_orq.id] = estado
        self._debates_orquestador[debate_orq.id] = debate_orq
        self._evaluador.reiniciar()

        logger.info(f"Debate creado: {debate_orq.id}")
        return debate_orq.id

    def ejecutar_ronda(self, debate_id: str) -> Optional[RondaEvento]:
        """Ejecuta una ronda del debate.

        Returns:
            RondaEvento con el resultado de la ronda, o None si hay error.
        """
        estado = self._debates.get(debate_id)
        debate_orq = self._debates_orquestador.get(debate_id)

        if estado is None or debate_orq is None:
            logger.error(f"Debate no encontrado: {debate_id}")
            return None

        if estado.finalizado:
            logger.warning(f"Debate {debate_id} ya finalizo.")
            return None

        estado.num_ronda += 1
        num = estado.num_ronda

        logger.info(f"Debate {debate_id} -- Ronda {num}")

        puntos = self._cargar_puntos(estado)
        puntos_resueltos = [
            p for p in puntos
            if p.estado in (EstadoPunto.ACEPTADO, EstadoPunto.RECHAZADO)
        ]
        puntos_pendientes = [
            p for p in puntos
            if p.estado not in (EstadoPunto.ACEPTADO, EstadoPunto.RECHAZADO)
        ]

        if num == 1:
            prompt_unico = self._constructor.construir_ronda_1(estado.prompt_inicial)
            resultados = self._orquestador.enviar_a_todas(debate_orq, prompt_unico)
            prompts_por_ia = {ia: prompt_unico for ia in resultados}
        else:
            historial = self._construir_historial_posiciones(estado)
            respuestas_ronda_ant = self._obtener_respuestas_anteriores(estado)
            resultados = {}
            prompts_por_ia = {}
            for ia_nombre in debate_orq.conversaciones:
                prompt_ia = self._constructor.construir_ronda_n(
                    prompt_inicial=estado.prompt_inicial,
                    num_ronda=num,
                    puntos_resueltos=puntos_resueltos,
                    posiciones_actuales=self._posiciones_a_dict(puntos),
                    puntos_pendientes=puntos_pendientes,
                    respuestas_anteriores=respuestas_ronda_ant,
                    historial_posiciones=historial,
                    ia_actual=ia_nombre,
                )
                prompts_por_ia[ia_nombre] = prompt_ia
                resultados[ia_nombre] = self._orquestador.enviar(
                    ia_nombre, prompt_ia, debate=debate_orq
                )

        respuestas_ronda: dict[str, RespuestaRonda] = {}
        max_reintentos = 2
        for ia, resp_orq in resultados.items():
            if resp_orq.exito:
                parsed = self._parser.parsear(ia, resp_orq.texto, num)
                if parsed.es_eco and max_reintentos > 0:
                    logger.warning(f"{ia}: eco del prompt detectado, reintentando...")
                    resp_retry = self._orquestador.enviar(
                        ia, prompts_por_ia[ia], debate=debate_orq
                    )
                    if resp_retry.exito:
                        parsed = self._parser.parsear(ia, resp_retry.texto, num)
                        max_reintentos -= 1
                respuestas_ronda[ia] = parsed
            else:
                respuestas_ronda[ia] = RespuestaRonda(
                    ia=ia, texto="", exito=False,
                    error=resp_orq.error, ronda=num,
                )

        nuevos_detectados = self._detectar_nuevos_puntos(
            respuestas_ronda, puntos, num
        )
        self._actualizar_puntos_con_posiciones(
            puntos, respuestas_ronda, num
        )
        self._detectar_coincidencias(puntos)

        estado.puntos = [p.a_dict() for p in puntos]

        for ia, resp in respuestas_ronda.items():
            estado.rondas.append({
                "ronda": num,
                "ia": ia,
                "texto": resp.texto,
                "exito": resp.exito,
                "posiciones": [
                    {
                        "titulo": p.titulo,
                        "posicion": p.posicion,
                        "texto_completo": p.texto_completo,
                    }
                    for p in resp.parsed_positions
                ],
            })

        nuevos_en_ronda = [p for p in puntos if p.ronda_creacion == num]
        round_result = RondaResultado(
            numero=num,
            respuestas=respuestas_ronda,
            nuevos_puntos=[p.a_dict() for p in nuevos_en_ronda],
            signal_fin=[
                ia for ia, resp in respuestas_ronda.items()
                if resp.signal_fin
            ],
        )
        resultado_fin = self._evaluador.evaluar(puntos, num, round_result)

        if num == 1 and len(puntos) > 0:
            if debate_id not in self._permitir_fin_ronda_1:
                resultado_fin.debe_terminar = False

        evento = RondaEvento(
            num_ronda=num,
            respuestas=respuestas_ronda,
            posiciones=self._extraer_posiciones(respuestas_ronda),
            nuevos_puntos=[p.a_dict() for p in puntos if p.ronda_creacion == num],
            puntos_actualizados=[],
            debe_continuar=not resultado_fin.debe_terminar,
            resultado_finalizacion=resultado_fin,
        )

        if resultado_fin.debe_terminar:
            estado.finalizado = True
            estado.motivo_fin = resultado_fin.motivo.value
            estado.resumen_final = self._generar_resumen(estado, puntos)
            self._permitir_fin_ronda_1.discard(debate_id)
            logger.info(f"Debate finalizado: {resultado_fin.motivo.value}")

        logger.info(
            f"Ronda {num} completa: "
            f"{len(evento.nuevos_puntos)} nuevos puntos"
        )

        return evento

    def ejecutar_debate_completo(self, debate_id: str) -> Optional[DebateEstado]:
        """Ejecuta el debate completo hasta la finalizacion.

        Returns:
            DebateEstado con el resultado final.
        """
        estado = self._debates.get(debate_id)
        if estado is None:
            return None

        while not estado.finalizado:
            evento = self.ejecutar_ronda(debate_id)
            if evento is None:
                break
            if not evento.debe_continuar:
                break

        return estado

    def obtener_estado(self, debate_id: str) -> Optional[DebateEstado]:
        """Retorna el estado actual de un debate."""
        return self._debates.get(debate_id)

    def listar_puntos(self, debate_id: str) -> list[PuntoDebate]:
        """Retorna los puntos de un debate."""
        estado = self._debates.get(debate_id)
        if estado is None:
            return []
        return self._cargar_puntos(estado)

    def _cargar_puntos(self, estado: DebateEstado) -> list[PuntoDebate]:
        """Convierte los puntos serializados en objetos PuntoDebate."""
        return [
            PuntoDebate.desde_dict(p) if isinstance(p, dict) else p
            for p in estado.puntos
        ]

    def _extraer_posiciones(
        self, respuestas: dict[str, RespuestaRonda]
    ) -> dict[str, list[PosicionIA]]:
        """Extrae todas las posiciones de las respuestas de la ronda."""
        posiciones = {}
        for ia, resp in respuestas.items():
            if resp.exito and resp.parsed_positions:
                posiciones[ia] = resp.parsed_positions
        return posiciones

    def _detectar_nuevos_puntos(
        self,
        respuestas: dict[str, RespuestaRonda],
        puntos_existentes: list[PuntoDebate],
        num_ronda: int,
    ) -> list[PuntoDebate]:
        """Detecta puntos nuevos que ninguna IA habia propuesto.

        Acumula los nuevos puntos localmente para que si dos IAs
        proponen lo mismo en la misma ronda, solo se cree un punto.
        Tambien agrega posiciones de IAs que proponen el mismo punto.
        """
        nuevos = []
        todos_los_titulos = set()
        titulo_a_punto = {}

        for existente in puntos_existentes:
            norm = self._parser.normalizar_texto(existente.titulo)
            todos_los_titulos.add(norm)
            titulo_a_punto[norm] = existente

        for ia, resp in respuestas.items():
            if not resp.exito:
                continue
            for pos in resp.parsed_positions:
                if pos.posicion != "nuevo":
                    continue

                titulo_para_match = pos.titulo or pos.texto_completo
                punto_match = None

                for existente in puntos_existentes:
                    if self._parser.coinsiden_titulos(
                        titulo_para_match, existente.titulo
                    ):
                        punto_match = existente
                        break

                if punto_match is None:
                    for norm, punto in titulo_a_punto.items():
                        if self._parser.coinsiden_titulos(
                            titulo_para_match, norm
                        ):
                            punto_match = punto
                            break

                if punto_match is not None:
                    if ia not in punto_match.posiciones:
                        punto_match.agregar_posicion(PosicionIA(
                            ia=ia,
                            posicion="acepta",
                            titulo=titulo_para_match,
                            texto_completo=pos.texto_completo,
                            ronda=num_ronda,
                        ))
                    continue

                titulo = pos.titulo or pos.texto_completo[:100]
                if len(titulo) > 100:
                    titulo += "..."

                punto = PuntoDebate(
                    titulo=titulo,
                    descripcion=pos.texto_completo,
                    propuesto_por=ia,
                    estado=EstadoPunto.NUEVO,
                    ronda_creacion=num_ronda,
                )
                punto.agregar_posicion(PosicionIA(
                    ia=ia,
                    posicion="nuevo",
                    titulo=titulo,
                    texto_completo=pos.texto_completo,
                    ronda=num_ronda,
                ))
                nuevos.append(punto)
                norm = self._parser.normalizar_texto(titulo)
                todos_los_titulos.add(norm)
                titulo_a_punto[norm] = punto

        for nuevo in nuevos:
            puntos_existentes.append(nuevo)

        return nuevos

    def _actualizar_puntos_con_posiciones(
        self,
        puntos: list[PuntoDebate],
        respuestas: dict[str, RespuestaRonda],
        num_ronda: int,
    ):
        """Actualiza puntos existentes con las posiciones de la ronda actual.

        Para cada respuesta de IA:
        - Si la IA acepta/rechaza/modifica un punto existente, se actualiza.
        - Usa titulo para matching, con fallback a punto_referencia.
        """
        for ia, resp in respuestas.items():
            if not resp.exito:
                continue
            for pos in resp.parsed_positions:
                if pos.posicion not in ("acepta", "rechaza", "modifica"):
                    continue

                punto_match = self._buscar_punto_por_posicion(pos, puntos)

                if punto_match is not None:
                    punto_match.agregar_posicion(PosicionIA(
                        ia=ia,
                        posicion=pos.posicion,
                        titulo=pos.titulo,
                        texto_completo=pos.texto_completo,
                        ronda=num_ronda,
                        punto_referencia=pos.punto_referencia,
                        accepta_puntos=pos.accepta_puntos,
                        rechaza_puntos=pos.rechaza_puntos,
                    ))

    def _buscar_punto_por_posicion(
        self, pos: PosicionIA, puntos: list[PuntoDebate]
    ) -> Optional[PuntoDebate]:
        """Busca un punto existente que coincida con la posicion dada."""
        if pos.punto_referencia:
            for punto in puntos:
                if punto.id == pos.punto_referencia:
                    return punto

        if pos.titulo:
            mejor_match = None
            mejor_score = 0.0
            for punto in puntos:
                if self._parser.coinsiden_titulos(pos.titulo, punto.titulo):
                    score = self._similitud_titulos(pos.titulo, punto.titulo)
                    if score > mejor_score:
                        mejor_score = score
                        mejor_match = punto
            if mejor_match is not None:
                return mejor_match

        for punto in puntos:
            if self._parser.coinsiden_titulos(
                pos.texto_completo, punto.titulo
            ):
                return punto

        return None

    def _similitud_titulos(self, t1: str, t2: str) -> float:
        """Calcula similitud entre dos titulos (0.0 a 1.0)."""
        n1 = set(self._parser.normalizar_texto(t1).split())
        n2 = set(self._parser.normalizar_texto(t2).split())
        if not n1 or not n2:
            return 0.0
        interseccion = n1 & n2
        union = n1 | n2
        return len(interseccion) / len(union) if union else 0.0

    def _detectar_coincidencias(self, puntos: list[PuntoDebate]):
        """Detecta puntos que son esencialmente el mismo tema y los fusiona."""
        a_eliminar = set()

        for i in range(len(puntos)):
            if puntos[i].id in a_eliminar:
                continue
            for j in range(i + 1, len(puntos)):
                if puntos[j].id in a_eliminar:
                    continue

                if self._parser.coinsiden_titulos(
                    puntos[i].titulo, puntos[j].titulo, umbral=0.6
                ):
                    for ia, pos in puntos[j].posiciones.items():
                        if ia not in puntos[i].posiciones:
                            pos.punto_referencia = puntos[i].id
                            puntos[i].agregar_posicion(pos)
                    a_eliminar.add(puntos[j].id)

        if a_eliminar:
            for punto in puntos:
                if punto.id not in a_eliminar:
                    for pos in punto.posiciones.values():
                        if pos.punto_referencia in a_eliminar:
                            pos.punto_referencia = punto.id
            puntos[:] = [p for p in puntos if p.id not in a_eliminar]

    def _construir_historial_posiciones(
        self, estado: DebateEstado
    ) -> dict:
        """Construye el historial de posiciones por punto."""
        titulo_a_id = {p["titulo"]: p["id"] for p in estado.puntos if "titulo" in p and "id" in p}
        historial: dict[str, list] = {}
        for ronda_data in estado.rondas:
            ia = ronda_data.get("ia", "")
            ronda_num = ronda_data.get("ronda", 0)
            for pos_data in ronda_data.get("posiciones", []):
                titulo = pos_data.get("titulo", "")
                punto_id = titulo_a_id.get(titulo)
                if not punto_id:
                    continue
                historial.setdefault(punto_id, []).append({
                    "ia": ia,
                    "ronda": ronda_num,
                    "posicion": pos_data.get("posicion", ""),
                })
        return historial

    def _obtener_respuestas_anteriores(
        self, estado: DebateEstado
    ) -> dict[str, RespuestaRonda]:
        """Obtiene las respuestas de la ultima ronda."""
        respuestas = {}
        ultima_ronda = estado.num_ronda - 1

        for ronda_data in estado.rondas:
            if ronda_data.get("ronda") != ultima_ronda:
                continue

            ia = ronda_data.get("ia", "")
            respuestas[ia] = RespuestaRonda(
                ia=ia,
                texto=ronda_data.get("texto", ""),
                exito=ronda_data.get("exito", True),
                ronda=ultima_ronda,
            )

        return respuestas

    def _posiciones_a_dict(self, puntos: list[PuntoDebate]) -> dict:
        """Convierte las posiciones de los puntos a un diccionario."""
        result = {}
        for punto in puntos:
            result[punto.id] = {
                ia: pos.posicion
                for ia, pos in punto.posiciones.items()
            }
        return result

    def generar_especificacion(
        self, debate_id: str
    ) -> Optional["Especificacion"]:
        """Genera la especificacion de implementacion desde un debate terminado.

        Returns:
            Especificacion con la clasificacion de puntos y prompt
            de implementacion, o None si el debate no existe.
        """
        from .especificacion import GeneradorDeEspecificacion

        estado = self._debates.get(debate_id)
        if estado is None:
            return None

        gen = GeneradorDeEspecificacion()
        return gen.generar(debate_id, estado)

    def _generar_resumen(
        self, estado: DebateEstado, puntos: list[PuntoDebate]
    ) -> str:
        """Genera un resumen del estado final del debate."""
        lineas = []
        lineas.append("=" * 60)
        lineas.append("RESUMEN DEL DEBATE")
        lineas.append("=" * 60)
        lineas.append(f"Prompt: {estado.prompt_inicial[:200]}")
        lineas.append(f"Total de rondas: {estado.num_ronda}")
        lineas.append(f"Motivo de finalizacion: {estado.motivo_fin}")
        lineas.append("")

        aceptados = [p for p in puntos if p.estado == EstadoPunto.ACEPTADO]
        rechazados = [p for p in puntos if p.estado == EstadoPunto.RECHAZADO]
        pendientes = [
            p for p in puntos
            if p.estado not in (EstadoPunto.ACEPTADO, EstadoPunto.RECHAZADO)
        ]

        if aceptados:
            lineas.append("PUNTOS ACEPTADOS (consenso):")
            for p in aceptados:
                aceptos = ", ".join(p.aceptado_por) or "todos"
                lineas.append(f"  [OK] [{p.id}] {p.titulo}")
                lineas.append(f"    Aceptado por: {aceptos}")

        if rechazados:
            lineas.append("\nPUNTOS RECHAZADOS:")
            for p in rechazados:
                rechazos = ", ".join(p.rechazado_por)
                lineas.append(f"  [XX] [{p.id}] {p.titulo}")
                lineas.append(f"    Rechazado por: {rechazos}")

        if pendientes:
            lineas.append("\nPUNTOS PENDIENTES (sin resolver):")
            for p in pendientes:
                lineas.append(
                    f"  [??] [{p.id}] {p.titulo} "
                    f"(estado: {p.estado.value})"
                )
                for ia, pos in p.posiciones.items():
                    lineas.append(f"    - {ia}: {pos.posicion}")

        if not aceptados and not rechazados and not pendientes:
            lineas.append("No se identificaron puntos de discusion.")

        lineas.append("")
        if not pendientes:
            lineas.append(
                "Todos los puntos fueron resueltos por consenso."
            )
        else:
            lineas.append(
                f"El debate finalizo con {len(pendientes)} "
                f"puntos pendientes."
            )

        return "\n".join(lineas)
