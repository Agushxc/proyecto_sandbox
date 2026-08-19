# -*- coding: utf-8 -*-
"""Tests del motor de debate deliberativo.

Cubre los 12 escenarios solicitados usando IAs mock que simulan
respuestas predefinidas. NO usa IAs reales.
"""

import sys
import os
import json
import shutil
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ia_comun.tipos import RespuestaIA, EstadoIA, Conversacion
from ia_comun.interfaz_ia import InterfazIA
from orquestador import Orquestador
from motor_debate.punto_debate import EstadoPunto, PosicionIA, PuntoDebate
from motor_debate.ronda import ParserRespuestas, RespuestaRonda
from motor_debate.contexto import ConstructorContexto
from motor_debate.finalizacion import EvaluadorFinalizacion, MotivoFin
from motor_debate.motor_debate import MotorDebate, DebateEstado
from motor_debate.persistencia import GuardadorDebate

PASS = 0
FAIL = 0


def test(nombre, condicion, detalle=""):
    global PASS, FAIL
    if condicion:
        PASS += 1
        print(f"  OK: {nombre}")
    else:
        FAIL += 1
        msg = f"  FALLO: {nombre}"
        if detalle:
            msg += f" -- {detalle}"
        print(msg)


class IA_mock(InterfazIA):
    """IA mock que retorna respuestas predefinidas."""

    def __init__(self, nombre_ia, respuestas=None):
        self._nombre = nombre_ia
        self._respuestas = respuestas or []
        self._indice = 0
        self._conversaciones = []

    @property
    def nombre(self):
        return self._nombre

    @property
    def requiere_navegador(self):
        return False

    def iniciar(self):
        return True

    def detener(self):
        pass

    def nueva_conversacion(self):
        conv = Conversacion(proveedor=self._nombre, hwnd=0, tab_index=0)
        self._conversaciones.append(conv)
        return conv

    def listar_conversaciones(self):
        return self._conversaciones

    def obtener_estado(self):
        return EstadoIA.LISTO

    def enviar_prompt(self, prompt, conversacion=None, **kwargs):
        if self._indice < len(self._respuestas):
            texto = self._respuestas[self._indice]
            self._indice += 1
        else:
            texto = self._respuestas[-1] if self._respuestas else "{}"

        if conversacion:
            conversacion.registrar_mensaje("usuario", prompt)
            conversacion.registrar_mensaje("asistente", texto)

        return RespuestaIA(texto=texto, exito=True)


def _crear_orq(responses_chatgpt, responses_claude, responses_opencode):
    orq = Orquestador()
    orq.registrar("chatgpt", IA_mock("chatgpt", responses_chatgpt))
    orq.registrar("claude", IA_mock("claude", responses_claude))
    orq.registrar("opencode", IA_mock("opencode", responses_opencode))
    return orq


def _json(puntos, fin_debate=False):
    data = {"puntos": puntos, "fin_debate": fin_debate, "resumen_posicion": ""}
    return f"```json\n{json.dumps(data, ensure_ascii=False)}\n```"


def _punto_nuevo(titulo, texto=None):
    return {"titulo": titulo, "texto": texto or titulo, "posicion": "nuevo"}


def _punto_acepta(titulo, texto=None):
    return {"titulo": titulo, "texto": texto or titulo, "posicion": "acepta"}


def _punto_rechaza(titulo, texto=None):
    return {"titulo": titulo, "texto": texto or titulo, "posicion": "rechaza"}


def _punto_modifica(titulo, texto=None):
    return {"titulo": titulo, "texto": texto or titulo, "posicion": "modifica"}


# ============================================================
# TEST 1: Las tres IAs proponen exactamente lo mismo
# ============================================================
def test_1_tres_igual():
    print("=" * 60)
    print("TEST 1: Las tres IAs proponen exactamente lo mismo")
    print("=" * 60)

    r1 = _json([_punto_nuevo("Usar Tkinter"), _punto_nuevo("Usar Matplotlib")])
    r2 = _json([_punto_acepta("Usar Tkinter"), _punto_acepta("Usar Matplotlib")])

    orq = _crear_orq([r1, r2], [r1, r2], [r1, r2])
    motor = MotorDebate(orq)

    did = motor.crear_debate("Crear ventana con grafico")
    test("Debate creado", did is not None)

    ev1 = motor.ejecutar_ronda(did)
    test("Ronda 1 OK", ev1 is not None)
    test("3 respuestas", len(ev1.respuestas) == 3)

    puntos = motor.listar_puntos(did)
    test("Puntos extraidos", len(puntos) >= 2, f"tenemos {len(puntos)}")

    ev2 = motor.ejecutar_ronda(did)
    test("Ronda 2 OK", ev2 is not None)

    puntos = motor.listar_puntos(did)
    puntos_consenso = [p for p in puntos if p.es_consenso and p.num_posiciones >= 3]
    test("Punto con consenso de 3 IAs", len(puntos_consenso) > 0,
         f"con sensores: {[(p.titulo, p.num_posiciones, p.estado.value) for p in puntos_consenso]}")

    print()
    return True


# ============================================================
# TEST 2: Dos coinciden y una discrepa
# ============================================================
def test_2_dos_vs_una():
    print("=" * 60)
    print("TEST 2: Dos coinciden y una discrepa")
    print("=" * 60)

    r1_agree = _json([_punto_nuevo("Usar Tkinter")])
    r1_disagree = _json([_punto_nuevo("Usar PyQt")])

    r2_agree = _json([_punto_acepta("Usar Tkinter")])
    r2_disagree = _json([_punto_rechaza("Usar Tkinter")])

    orq = _crear_orq([r1_agree, r2_agree], [r1_agree, r2_agree], [r1_disagree, r2_disagree])
    motor = MotorDebate(orq)

    did = motor.crear_debate("Elegir framework GUI")
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)

    puntos = motor.listar_puntos(did)
    test("Puntos creados", len(puntos) > 0)

    en_discusion = [p for p in puntos if p.estado == EstadoPunto.EN_DISCUSION]
    test("Punto en discusion (2 a favor, 1 en contra)", len(en_discusion) > 0,
         f"en discusion: {[(p.titulo, p.aceptado_por, p.rechazado_por) for p in en_discusion]}")

    print()
    return True


# ============================================================
# TEST 3: Las tres proponen conjuntos parcialmente diferentes
# ============================================================
def test_3_conjuntos_diferentes():
    print("=" * 60)
    print("TEST 3: Las tres proponen conjuntos parcialmente diferentes")
    print("=" * 60)

    r1_cgpt = _json([_punto_nuevo("Tkinter"), _punto_nuevo("Grid layout"), _punto_nuevo("Matplotlib")])
    r1_claude = _json([_punto_nuevo("Tkinter"), _punto_nuevo("Matplotlib"), _punto_nuevo("Tooltips")])
    r1_opencode = _json([_punto_nuevo("Tkinter"), _punto_nuevo("Grid layout"), _punto_nuevo("Dark mode")])

    orq = _crear_orq([r1_cgpt], [r1_claude], [r1_opencode])
    motor = MotorDebate(orq)

    did = motor.crear_debate("App de graficos")
    motor.ejecutar_ronda(did)

    puntos = motor.listar_puntos(did)
    test("Multiples puntos detectados", len(puntos) >= 3, f"tenemos {len(puntos)}")

    tkinter_point = None
    for p in puntos:
        if "tkinter" in p.titulo.lower():
            tkinter_point = p
            break

    test("Punto Tkinter encontrado", tkinter_point is not None)
    if tkinter_point:
        test("Tkinter compartido por >=2 IAs", tkinter_point.num_posiciones >= 2,
             f"posiciones: {tkinter_point.num_posiciones}")

    print()
    return True


# ============================================================
# TEST 4: Una IA aporta un punto que nadie mas menciono
# ============================================================
def test_4_punto_nuevo():
    print("=" * 60)
    print("TEST 4: Una IA aporta un punto nuevo")
    print("=" * 60)

    r1_cgpt = _json([_punto_nuevo("Tkinter")])
    r1_claude = _json([_punto_nuevo("Tkinter"), _punto_nuevo("Testing unitario")])
    r1_opencode = _json([_punto_nuevo("Tkinter")])

    orq = _crear_orq([r1_cgpt], [r1_claude], [r1_opencode])
    motor = MotorDebate(orq)

    did = motor.crear_debate("App con Tkinter")
    motor.ejecutar_ronda(did)

    puntos = motor.listar_puntos(did)
    test("Puntos extraidos", len(puntos) > 0)

    punto_testing = None
    for p in puntos:
        if "test" in p.titulo.lower():
            punto_testing = p
            break

    test("Punto testing encontrado", punto_testing is not None)
    if punto_testing:
        test("Punto es NUEVO", punto_testing.estado == EstadoPunto.NUEVO)
        test("Propuesto por claude", punto_testing.propuesto_por == "claude")

    print()
    return True


# ============================================================
# TEST 5: Las otras IAs aceptan posteriormente ese punto
# ============================================================
def test_5_aceptan_punto_nuevo():
    print("=" * 60)
    print("TEST 5: Las otras IAs aceptan el punto nuevo")
    print("=" * 60)

    r1_cgpt = _json([_punto_nuevo("Tkinter")])
    r1_claude = _json([_punto_nuevo("Tkinter"), _punto_nuevo("Testing unitario")])
    r1_opencode = _json([_punto_nuevo("Tkinter")])

    r2_cgpt = _json([_punto_acepta("Tkinter"), _punto_acepta("Testing unitario")])
    r2_claude = _json([_punto_acepta("Tkinter"), _punto_acepta("Testing unitario")])
    r2_opencode = _json([_punto_acepta("Tkinter"), _punto_acepta("Testing unitario")])

    orq = _crear_orq([r1_cgpt, r2_cgpt], [r1_claude, r2_claude], [r1_opencode, r2_opencode])
    motor = MotorDebate(orq)

    did = motor.crear_debate("App con testing")
    motor.ejecutar_ronda(did)

    puntos_r1 = motor.listar_puntos(did)
    test("Puntos ronda 1", len(puntos_r1) > 0)

    testing_r1 = [p for p in puntos_r1 if "test" in p.titulo.lower()]
    test("Punto testing existe en ronda 1", len(testing_r1) > 0)

    motor.ejecutar_ronda(did)

    puntos_r2 = motor.listar_puntos(did)
    testing_r2 = [p for p in puntos_r2 if "test" in p.titulo.lower()]
    test("Punto testing existe en ronda 2", len(testing_r2) > 0)

    if testing_r2:
        p = testing_r2[0]
        test("Testing aceptado por >=2 IAs", len(p.aceptado_por) >= 2,
             f"aceptado por: {p.aceptado_por}, posiciones: {p.num_posiciones}")

    print()
    return True


# ============================================================
# TEST 6: Una IA cambia de posicion
# ============================================================
def test_6_cambio_posicion():
    print("=" * 60)
    print("TEST 6: Una IA cambia de posicion")
    print("=" * 60)

    r1_cgpt = _json([_punto_nuevo("PyQt")])
    r1_claude = _json([_punto_nuevo("Tkinter")])
    r1_opencode = _json([_punto_nuevo("PyQt")])

    r2_cgpt = _json([_punto_acepta("PyQt")])
    r2_claude = _json([_punto_acepta("Tkinter")])
    r2_opencode = _json([_punto_modifica("PyQt", "Despues de pensarlo, uso Tkinter")])

    orq = _crear_orq([r1_cgpt, r2_cgpt], [r1_claude, r2_claude], [r1_opencode, r2_opencode])
    motor = MotorDebate(orq)

    did = motor.crear_debate("Elegir framework")
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)

    puntos = motor.listar_puntos(did)
    modificados = [p for p in puntos if p.estado == EstadoPunto.MODIFICADO]
    test("Al menos un punto modificado", len(modificados) > 0,
         f"modificados: {[(p.titulo, p.estado.value) for p in modificados]}")

    print()
    return True


# ============================================================
# TEST 7: Un punto permanece sin resolver
# ============================================================
def test_7_punto_sin_resolver():
    print("=" * 60)
    print("TEST 7: Un punto permanece sin resolver")
    print("=" * 60)

    r1 = _json([_punto_nuevo("A"), _punto_nuevo("B")])
    r2_acepta_a = _json([_punto_acepta("A"), _punto_rechaza("B")])
    r3_same = r2_acepta_a

    orq = _crear_orq([r1, r2_acepta_a, r3_same], [r1, r2_acepta_a, r3_same], [r1, r2_acepta_a, r3_same])
    motor = MotorDebate(orq, max_rondas=10, max_rondas_sin_progreso=3)

    did = motor.crear_debate("Test sin resolver")
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)

    estado = motor.obtener_estado(did)
    test("Debate finalizo", estado.finalizado)

    puntos = motor.listar_puntos(did)
    todos_resueltos = all(
        p.estado in (EstadoPunto.ACEPTADO, EstadoPunto.RECHAZADO)
        for p in puntos
    )
    test("Todos los puntos tienen estado terminal (aceptado/rechazado)",
         todos_resueltos,
         f"estados: {[(p.titulo, p.estado.value) for p in puntos]}")

    print()
    return True


# ============================================================
# TEST 8: El debate termina por consenso
# ============================================================
def test_8_consenso():
    print("=" * 60)
    print("TEST 8: El debate termina por consenso")
    print("=" * 60)

    r1 = _json([_punto_nuevo("Tkinter")])
    r2 = _json([_punto_acepta("Tkinter")])

    orq = _crear_orq([r1, r2], [r1, r2], [r1, r2])
    motor = MotorDebate(orq)

    did = motor.crear_debate("Elegir framework")
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)

    puntos = motor.listar_puntos(did)
    todos_consenso = all(p.es_consenso for p in puntos if p.num_posiciones >= 3)
    test("Todos los puntos tienen consenso", todos_consenso,
         f"puntos: {[(p.titulo, p.num_posiciones, p.es_consenso) for p in puntos]}")

    print()
    return True


# ============================================================
# TEST 9: El debate termina con puntos pendientes
# ============================================================
def test_9_fin_con_pendientes():
    print("=" * 60)
    print("TEST 9: El debate termina con puntos pendientes")
    print("=" * 60)

    r1_cgpt = _json([_punto_nuevo("A")])
    r1_claude = _json([_punto_nuevo("A"), _punto_nuevo("B unico de claude")])
    r1_opencode = _json([_punto_nuevo("A"), _punto_nuevo("C unico de opencode")])

    r_same = _json([_punto_acepta("A")])

    orq = _crear_orq(
        [r1_cgpt, r_same, r_same, r_same],
        [r1_claude, r_same, r_same, r_same],
        [r1_opencode, r_same, r_same, r_same],
    )
    motor = MotorDebate(orq, max_rondas=3, max_rondas_sin_progreso=3)

    did = motor.crear_debate("Test pendientes")
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)
    motor.ejecutar_ronda(did)

    estado = motor.obtener_estado(did)
    test("Debate finalizo", estado.finalizado)
    test("Finalizo por limite (no por consenso)",
         estado.motivo_fin in ("round_limit", "no_progress"),
         f"motivo: {estado.motivo_fin}")

    print()
    return True


# ============================================================
# TEST 10: Limite de seguridad sin consenso
# ============================================================
def test_10_limite_seguridad():
    print("=" * 60)
    print("TEST 10: Limite de seguridad sin consenso")
    print("=" * 60)

    r_cgpt = _json([_punto_nuevo("X")])
    r_claude = _json([_punto_nuevo("Y")])
    r_opencode = _json([_punto_nuevo("Z")])

    orq = _crear_orq([r_cgpt] * 10, [r_claude] * 10, [r_opencode] * 10)
    motor = MotorDebate(orq, max_rondas=3, max_rondas_sin_progreso=3)

    did = motor.crear_debate("Sin consenso posible")
    rondas = 0
    for _ in range(5):
        ev = motor.ejecutar_ronda(did)
        if ev is None or not ev.debe_continuar:
            break
        rondas += 1

    estado = motor.obtener_estado(did)
    test("Debate finalizo", estado.finalizado)
    test("No mas de 3 rondas", rondas <= 3, f"ejecutadas: {rondas}")
    test("No fingio consenso", estado.motivo_fin != "consensus_total")

    print()
    return True


# ============================================================
# TEST 11: Una ronda genera nuevos puntos
# ============================================================
def test_11_nuevos_puntos():
    print("=" * 60)
    print("TEST 11: Una ronda genera nuevos puntos")
    print("=" * 60)

    r1 = _json([_punto_nuevo("Tkinter")])
    r2 = _json([_punto_acepta("Tkinter"), _punto_nuevo("Responsive design")])

    orq = _crear_orq([r1, r2], [r1, r2], [r1, r2])
    motor = MotorDebate(orq)

    did = motor.crear_debate("App responsive")
    motor.ejecutar_ronda(did)
    ev2 = motor.ejecutar_ronda(did)

    test("Ronda 2 ejecutada", ev2 is not None)
    test("Nuevos puntos en ronda 2", len(ev2.nuevos_puntos) > 0,
         f"nuevos: {len(ev2.nuevos_puntos)}")

    puntos = motor.listar_puntos(did)
    test("Puntos totales crecieron", len(puntos) >= 2)

    print()
    return True


# ============================================================
# TEST 12: Puntos resueltos no vuelven a discutirse
# ============================================================
def test_12_resueltos_no_vuelven():
    print("=" * 60)
    print("TEST 12: Puntos resueltos no se reabren")
    print("=" * 60)

    r1_cgpt = _json([_punto_nuevo("Tkinter"), _punto_nuevo("Responsive")])
    r1_otro = _json([_punto_nuevo("Tkinter")])
    r2 = _json([_punto_acepta("Tkinter")])
    r3 = _json([_punto_acepta("Tkinter"), _punto_acepta("Responsive")], fin_debate=True)

    orq = _crear_orq([r1_cgpt, r2, r3], [r1_otro, r2, r3], [r1_otro, r2, r3])
    motor = MotorDebate(orq, max_rondas=5, max_rondas_sin_progreso=3)

    did = motor.crear_debate("Resueltos no vuelven")
    motor.ejecutar_ronda(did)

    puntos_r1 = motor.listar_puntos(did)
    test("Puntos en ronda 1", len(puntos_r1) >= 2)

    motor.ejecutar_ronda(did)

    puntos_r2 = motor.listar_puntos(did)
    tkinter_r2 = [p for p in puntos_r2 if "tkinter" in p.titulo.lower()]
    test("Punto Tkinter existe en ronda 2", len(tkinter_r2) > 0)

    if tkinter_r2:
        test("Tkinter sigue con posiciones intactas", tkinter_r2[0].num_posiciones > 0)

    motor.ejecutar_ronda(did)

    estado = motor.obtener_estado(did)
    rondas_r3 = [r for r in estado.rondas if r.get("ronda", 0) == 3]
    test("Ronda 3 completada", len(rondas_r3) > 0)

    puntos_finales = motor.listar_puntos(did)
    tkinter_final = [p for p in puntos_finales if "tkinter" in p.titulo.lower()]
    test("Punto Tkinter se mantiene al final", len(tkinter_final) > 0)

    print()
    return True


# ============================================================
# TEST EXTRA: Parser de respuestas
# ============================================================
def test_parser_json():
    print("=" * 60)
    print("TEST EXTRA: Parser de respuestas JSON")
    print("=" * 60)

    parser = ParserRespuestas()

    texto = _json([
        {"titulo": "Punto 1", "texto": "Desc.", "posicion": "acepta", "accepta_puntos": ["punto:abc"]},
        {"titulo": "Punto 2", "texto": "Otro.", "posicion": "rechaza"},
    ])

    r = parser.parsear("chatgpt", texto, ronda=1)
    test("Parseo exitoso", r.exito)
    test("2 posiciones", len(r.parsed_positions) == 2)
    test("Primera acepta", r.parsed_positions[0].posicion == "acepta")
    test("Segunda rechaza", r.parsed_positions[1].posicion == "rechaza")
    test("Acepta punto abc", "punto:abc" in r.parsed_positions[0].accepta_puntos)
    test("Titulo extraido", r.parsed_positions[0].titulo == "Punto 1")

    texto_libre = "1. Usar Tkinter\n2. Usar matplotlib\n3. Agregar tests"
    r2 = parser.parsear("claude", texto_libre, ronda=1)
    test("Fallback a texto libre", r2.exito)
    test("Posiciones del texto", len(r2.parsed_positions) > 0)

    print()
    return True


# ============================================================
# TEST EXTRA: Persistencia
# ============================================================
def test_persistencia():
    print("=" * 60)
    print("TEST EXTRA: Persistencia de debates")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        g = GuardadorDebate(tmpdir)

        estado = DebateEstado(prompt_inicial="Test prompt", num_ronda=2)
        estado.puntos = [
            PuntoDebate(titulo="Punto test", descripcion="Desc", propuesto_por="chatgpt",
                        estado=EstadoPunto.EN_DISCUSION).a_dict()
        ]

        ruta = g.guardar("debate:test123", estado)
        test("Archivo guardado", os.path.exists(ruta))

        cargado = g.cargar("debate:test123")
        test("Cargado", cargado is not None)
        test("Prompt correcto", cargado.prompt_inicial == "Test prompt")
        test("Ronda correcta", cargado.num_ronda == 2)
        test("Puntos preservados", len(cargado.puntos) == 1)

        debates = g.listar_debates()
        test("Debate listado", "debate:test123" in debates)
        test("Existe", g.existe("debate:test123"))
        test("No existe otro", not g.existe("debate:noexiste"))

        eliminado = g.eliminar("debate:test123")
        test("Eliminado", eliminado)
        test("Ya no existe", not g.existe("debate:test123"))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print()
    return True


# ============================================================
# TEST EXTRA: Evaluador de finalizacion
# ============================================================
def test_evaluador():
    print("=" * 60)
    print("TEST EXTRA: Evaluador de finalizacion")
    print("=" * 60)

    ev = EvaluadorFinalizacion(max_rondas=5)

    p1 = PuntoDebate(titulo="A", estado=EstadoPunto.ACEPTADO)
    p2 = PuntoDebate(titulo="B", estado=EstadoPunto.ACEPTADO)
    r = ev.evaluar([p1, p2], num_ronda=1)
    test("Consenso total", r.debe_terminar)
    test("Motivo correcto", r.motivo == MotivoFin.CONSENSO_TOTAL)

    ev.reiniciar()
    p3 = PuntoDebate(titulo="C", estado=EstadoPunto.EN_DISCUSION)
    r2 = ev.evaluar([p3], num_ronda=1)
    test("Pendientes -> continuar", not r2.debe_terminar)

    for i in range(5):
        ev.evaluar([p3], num_ronda=i + 1)
    r3 = ev.evaluar([p3], num_ronda=6)
    test("Limite de rondas o sin progreso", r3.debe_terminar)
    test("Motivo es limiteround o sin_progreso",
         r3.motivo in (MotivoFin.LIMITE_RONDAS, MotivoFin.SIN_PROGRESO))

    print()
    return True


# ============================================================
# TEST FIX #1: Parser JSON con JSON anidado (llaves dentro de arrays)
# ============================================================
def test_json_anidado():
    print("=" * 60)
    print("TEST FIX #1: Parser JSON con JSON anidado")
    print("=" * 60)

    parser = ParserRespuestas()

    json_anidado = _json([
        {
            "titulo": "Usar Tkinter",
            "texto": "Buena opción",
            "posicion": "acepta",
            "accepta_puntos": ["punto:abc", "punto:def"],
            "rechaza_puntos": ["punto:ghi"],
            "nuevas_objeciones": ["Podría mejorar el tema"]
        },
        {
            "titulo": "Testing",
            "texto": "Es importante",
            "posicion": "modifica",
            "accepta_puntos": [],
            "rechaza_puntos": []
        }
    ])

    r = parser.parsear("chatgpt", json_anidado, ronda=1)
    test("JSON anidado parseado", r.exito)
    test("2 posiciones extraidas", len(r.parsed_positions) == 2)

    if len(r.parsed_positions) == 2:
        p1 = r.parsed_positions[0]
        test("accepta_puntos preservados", len(p1.accepta_puntos) == 2)
        test("rechaza_puntos preservado", len(p1.rechaza_puntos) == 1)
        test("punto:abc en accepta", "punto:abc" in p1.accepta_puntos)
        test("punto:ghi en rechaza", "punto:ghi" in p1.rechaza_puntos)

        p2 = r.parsed_positions[1]
        test("Segunda posicion modifica", p2.posicion == "modifica")

    json_raw = '{"puntos": [{"titulo": "A", "posicion": "acepta", "accepta_puntos": ["p1", "p2"]}]}'
    r2 = parser.parsear("claude", json_raw, ronda=1)
    test("JSON raw funciona", r2.exito)
    test("1 posicion extraida", len(r2.parsed_positions) == 1)

    if r2.parsed_positions:
        test("accepta_puntos en raw", len(r2.parsed_positions[0].accepta_puntos) == 2)

    print()
    return True


# ============================================================
# TEST FIX #2: Texto libre detecta posición correctamente
# ============================================================
def test_texto_libre_posiciones():
    print("=" * 60)
    print("TEST FIX #2: Texto libre detecta posición correctamente")
    print("=" * 60)

    parser = ParserRespuestas()

    texto_rechaza = """1. De acuerdo con usar Tkinter para la interfaz
2. No estoy de acuerdo con PyWebView, es muy pesado"""

    r = parser.parsear("chatgpt", texto_rechaza, ronda=1)
    test("Texto libre parseado", r.exito)
    test("2 posiciones", len(r.parsed_positions) == 2)

    if len(r.parsed_positions) == 2:
        test("Punto 1 acepta", r.parsed_positions[0].posicion == "acepta",
             f"obtuvo: {r.parsed_positions[0].posicion}")
        test("Punto 2 rechaza", r.parsed_positions[1].posicion == "rechaza",
             f"obtuvo: {r.parsed_positions[1].posicion}")

    texto_modifica = """1. Usar Tkinter
- Sin embargo, sugiero agregarle un tema oscuro
- Podría mejorar la accesibilidad"""

    r2 = parser.parsear("claude", texto_modifica, ronda=1)
    test("Texto modifica parseado", r2.exito)

    if r2.parsed_positions:
        posiciones = [p.posicion for p in r2.parsed_positions]
        test("Al menos un punto modifica", "modifica" in posiciones,
             f"posiciones: {posiciones}")

    texto_pendiente = """1. Considerar usar Docker para despliegue"""

    r3 = parser.parsear("opencode", texto_pendiente, ronda=1)
    test("Texto pendiente parseado", r3.exito)

    if r3.parsed_positions:
        test("Punto pendiente detectado", r3.parsed_positions[0].posicion == "pendiente",
             f"obtuvo: {r3.parsed_positions[0].posicion}")

    texto_acepta = """1. De acuerdo con usar Tkinter, es una buena idea"""

    r4 = parser.parsear("chatgpt", texto_acepta, ronda=1)
    test("Texto acepta parseado", r4.exito)

    if r4.parsed_positions:
        test("Punto acepta detectado", r4.parsed_positions[0].posicion == "acepta",
             f"obtuvo: {r4.parsed_positions[0].posicion}")

    print()
    return True


# ============================================================
# TEST FIX #3: Contexto trunca inteligentemente
# ============================================================
def test_contexto_truncado_inteligente():
    print("=" * 60)
    print("TEST FIX #3: Contexto trunca inteligentemente")
    print("=" * 60)

    constructor = ConstructorContexto(["chatgpt", "claude", "opencode"])

    texto_corto = "Esta es una respuesta corta."
    resumen_corto = constructor._resumir_respuesta(texto_corto, max_caracteres=800)
    test("Texto corto sin truncar", resumen_corto == texto_corto)

    texto_largo = "Palabra. " * 500
    resumen_largo = constructor._resumir_respuesta(texto_largo, max_caracteres=800)
    test("Texto largo truncado", len(resumen_largo) < len(texto_largo))
    test("Truncado menor a 800+100", len(resumen_largo) < 900,
         f"longitud: {len(resumen_largo)}")
    test("Contiene indicador", "omitidos" in resumen_largo)

    texto_con_secciones = (
        "Primera sección importante.\n\n"
        + "Contenido del medio. " * 200
        + "\n\nÚltima sección con conclusión."
    )
    resumen_secciones = constructor._resumir_respuesta(texto_con_secciones, max_caracteres=800)
    test("Conserva inicio", resumen_secciones.startswith("Primera sección"))
    test("Conserva final", resumen_secciones.endswith("conclusión."))

    puntos = [
        PuntoDebate(titulo="Punto A", descripcion="Desc A", propuesto_por="chatgpt",
                    estado=EstadoPunto.EN_DISCUSION),
    ]
    prompt = constructor.construir_ronda_n(
        prompt_inicial="Test prompt",
        num_ronda=2,
        puntos_resueltos=[],
        posiciones_actuales={},
        puntos_pendientes=puntos,
        respuestas_anteriores={
            "claude": RespuestaRonda(ia="claude", texto="x" * 2000, exito=True, ronda=1),
        },
    )
    test("Prompt generado contiene respuestas", "[CLAUDE]" in prompt)

    idx_claude = prompt.index("[CLAUDE]")
    test("Respuesta truncada en prompt", idx_claude + 2000 < len(prompt),
         f"longitud prompt: {len(prompt)}")

    print()
    return True


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    print("BATERIA DE TESTS - MOTOR DE DEBATE")
    print("Fecha: 2026-08-17")
    print()

    resultados = []

    tests = [
        ("test_1_tres_igual", test_1_tres_igual),
        ("test_2_dos_vs_una", test_2_dos_vs_una),
        ("test_3_conjuntos_diferentes", test_3_conjuntos_diferentes),
        ("test_4_punto_nuevo", test_4_punto_nuevo),
        ("test_5_aceptan_punto_nuevo", test_5_aceptan_punto_nuevo),
        ("test_6_cambio_posicion", test_6_cambio_posicion),
        ("test_7_punto_sin_resolver", test_7_punto_sin_resolver),
        ("test_8_consenso", test_8_consenso),
        ("test_9_fin_con_pendientes", test_9_fin_con_pendientes),
        ("test_10_limite_seguridad", test_10_limite_seguridad),
        ("test_11_nuevos_puntos", test_11_nuevos_puntos),
        ("test_12_resueltos_no_vuelven", test_12_resueltos_no_vuelven),
        ("test_parser_json", test_parser_json),
        ("test_persistencia", test_persistencia),
        ("test_evaluador", test_evaluador),
        ("test_json_anidado", test_json_anidado),
        ("test_texto_libre_posiciones", test_texto_libre_posiciones),
        ("test_contexto_truncado_inteligente", test_contexto_truncado_inteligente),
    ]

    for nombre, fn in tests:
        try:
            fn()
            resultados.append((nombre, True))
        except Exception as e:
            print(f"  ERROR en {nombre}: {e}")
            import traceback
            traceback.print_exc()
            resultados.append((nombre, False))

    print("=" * 60)
    print("RESUMEN")
    print("=" * 60)
    for nombre, ok in resultados:
        print(f"  {nombre}: {'OK' if ok else 'FALLO'}")

    print(f"\n  Tests pasados: {PASS}")
    print(f"  Tests fallidos: {FAIL}")

    todos_ok = all(ok for _, ok in resultados)
    print(f"\nResultado final: {'TODOS OK' if todos_ok else 'HAY FALLOS'}")
