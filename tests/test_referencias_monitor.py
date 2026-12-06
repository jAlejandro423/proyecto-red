"""Valores de referencia de la sección 2.8.7, leyendo los archivos del monitor con el
adaptador (camino B) y el caso de la docente con `--variantes` (camino A)."""

import copy
import json

import pytest

from modelos_monitor import VARIANTES
from src.costos import seleccion_optima_costos
from src.lector import leer_caso, leer_entrada
from src.rondas import POLITICAS
from src.variantes import (
    DatosCostos,
    DatosRondas,
    DatosVecinos,
    Opciones,
    VARIANTES_CAMINO_A,
    armar_camino_a,
    ejecutar,
)
from src.vecinos import reparto_optimo_aditivo, reparto_optimo_competencia, vecindad

DOCENTE = VARIANTES.parent / "entrada_G2_red_15_nodos.json"


def subcasos(archivo, opciones=None):
    return {s.clave: s for s in leer_entrada(VARIANTES / archivo, opciones).subcasos}


def ids(caso, indices):
    return [caso.nodos[i].id for i in indices]


# ---------- camino B ----------


def test_variante_1():
    d = subcasos("variante_1.json")[None].datos
    r = ejecutar(d)
    assert r.variante == "costos"
    assert ids(d.caso, r.seleccion.indices) == ["N01", "N08", "N05", "N02"]
    assert r.seleccion.utilidad_conjunta == 12 and r.seleccion.costo_total == 12
    assert r.seleccion.ganador == "razon"
    assert d.caso.nodos[r.seleccion.individual].id == "N05" and r.seleccion.f_individual == 4
    assert r.reparto is None
    optimo, _ = seleccion_optima_costos(d.caso, d.costos, d.P)
    assert optimo == 12


@pytest.mark.parametrize(
    "modelo, esperado, ganadora",
    [
        ("por_ronda", {"uniforme": 344, "concentrada": 326}, "uniforme"),
        ("acumulada", {"uniforme": 324, "concentrada": 326}, "concentrada"),
    ],
)
def test_variante_2(modelo, esperado, ganadora):
    d = subcasos("variante_2.json", Opciones(modelo_rondas=modelo))[None].datos
    r = ejecutar(d)
    comparacion, gana, empate = r.comparacion
    assert comparacion == esperado and gana == ganadora and empate == []
    assert [p.politica for p in r.politicas] == list(POLITICAS)


def test_variante_3_aditivo():
    d = subcasos("variante_3.json")["aditivo"].datos
    r = ejecutar(d)
    assert r.variante == "vecinos_aditivo" and r.seleccion is None
    grados = {d.caso.nodos[i].id: g for i, g in r.reparto.grados.items()}
    assert grados == {"N01": 2, "N02": 3, "N03": 3, "N04": 3, "N05": 4, "N06": 3, "N07": 3, "N08": 3, "N09": 3, "N10": 1}
    asignacion = {d.caso.nodos[i].id: x for i, x in r.reparto.reparto.asignacion.items() if x}
    assert asignacion == {"N02": 1, "N03": 1, "N04": 1, "N05": 2, "N07": 1, "N08": 1, "N09": 1}
    assert r.reparto.reparto.utilidad_total == pytest.approx(118)
    assert reparto_optimo_aditivo(r.reparto.caso_agrupado, r.participantes) == pytest.approx(118)


def test_variante_3_competencia():
    d = subcasos("variante_3.json")["competencia"].datos
    r = ejecutar(d)
    asignacion = {d.caso.nodos[i].id: x for i, x in r.reparto.asignacion.items() if x}
    assert asignacion == {"N09": 2} and r.reparto.utilidad_total == pytest.approx(18)
    h1 = {d.caso.nodos[i].id: x for i, x in r.h1.asignacion.items() if x}
    assert h1 == {"N10": 2} and r.h1.utilidad_total == pytest.approx(16)
    assert r.busqueda.iteraciones == 1 and r.busqueda.movimientos[0].tipo == "transferir"
    v = vecindad(d.caso.N, d.aristas)
    optimo, x = reparto_optimo_competencia(d.caso, r.participantes, v, d.gamma, d.topes)
    assert optimo == pytest.approx(18)
    assert {d.caso.nodos[i].id: u for i, u in x.items() if u} == {"N09": 2}


def test_control_competencia():
    """Ejemplo de control de la guía (sección 0 del plan): H1 = 7, H2 = 9 = óptimo."""
    d = subcasos("control_competencia.json")[None].datos
    r = ejecutar(d)
    assert r.variante == "vecinos_competencia"
    assert {d.caso.nodos[i].id: x for i, x in r.h1.asignacion.items()} == {"A": 2, "B": 0}
    assert r.h1.utilidad_total == pytest.approx(7)
    assert {d.caso.nodos[i].id: x for i, x in r.reparto.asignacion.items()} == {"A": 0, "B": 2}
    assert r.reparto.utilidad_total == pytest.approx(9)
    v = vecindad(d.caso.N, d.aristas)
    optimo, _ = reparto_optimo_competencia(d.caso, r.participantes, v, d.gamma, d.topes)
    assert optimo == pytest.approx(9)


# ---------- camino A (caso de la docente con --variantes) ----------


def leido_docente(**cambios):
    leido = leer_caso(DOCENTE)
    if not cambios:
        return leido
    datos = copy.deepcopy(leido.datos)
    for clave, valor in cambios.items():
        if clave == "parametros":
            datos["parametros"].update(valor)
        else:
            datos[clave] = valor
    from src.lector import leer_datos

    return leer_datos(datos, "entrada_G2_red_15_nodos")


def test_camino_a_todas_las_variantes():
    armadas = armar_camino_a(leido_docente(), VARIANTES_CAMINO_A, Opciones())
    assert [a.variante for a in armadas] == list(VARIANTES_CAMINO_A)
    assert all(a.estado == "ok" for a in armadas), [(a.variante, a.motivo, a.errores) for a in armadas]
    por_variante = {a.variante: a.datos for a in armadas}

    costos = por_variante["costos"]
    assert isinstance(costos, DatosCostos) and costos.P == 24 and costos.con_reparto
    assert costos.costos == tuple(float(n["costo_participacion"]) for n in leer_caso(DOCENTE).datos["nodos"])

    rondas = por_variante["rondas"]
    assert isinstance(rondas, DatosRondas)
    assert rondas.T == 3 and rondas.topes == (18,) * 15 and rondas.politicas == POLITICAS
    assert rondas.caso.B == 90 and rondas.B_por_ronda == 30
    assert rondas.modo_fallas == "sorteadas" and (rondas.q, rondas.semilla) == (0.1, 42)

    for variante, gamma in (("vecinos_aditivo", 0.5), ("vecinos_competencia", 0.3)):
        d = por_variante[variante]
        assert isinstance(d, DatosVecinos) and d.gamma == gamma and d.h is None and d.k == 5
        r = ejecutar(d)
        assert ids(d.caso, r.participantes) == ["N11", "N14", "N09", "N15", "N13"]
        assert sum(r.reparto.reparto.asignacion.values() if variante == "vecinos_aditivo" else r.reparto.asignacion.values()) <= 30

    for d in por_variante.values():
        ejecutar(d)


def test_camino_a_formato_propio_no_aplica():
    leido = leer_caso(VARIANTES.parent / "ejemplo_01.json")
    armadas = armar_camino_a(leido, ("costos", "vecinos_aditivo"), Opciones())
    assert [(a.estado, a.motivo) for a in armadas] == [("no_aplica", "requiere el formato de la docente")] * 2


def test_camino_a_campo_ausente_no_aplica():
    datos = copy.deepcopy(leer_caso(DOCENTE).datos)
    del datos["parametros"]["numero_rondas"]
    del datos["nodos"][3]["costo_participacion"]
    from src.lector import leer_datos

    armadas = armar_camino_a(leer_datos(datos, "x"), ("costos", "rondas", "vecinos_aditivo"), Opciones())
    estados = {a.variante: (a.estado, a.motivo) for a in armadas}
    assert estados["costos"] == ("no_aplica", "falta nodos[3].costo_participacion")
    assert estados["rondas"] == ("no_aplica", "falta parametros.numero_rondas")
    assert estados["vecinos_aditivo"][0] == "ok"


def test_camino_a_errores_invalidan_solo_su_variante():
    leido = leido_docente(variantes={"gamma_aditivo": 2, "q": 0.5})
    datos = copy.deepcopy(leido.datos)
    datos["nodos"][0]["costo_participacion"] = 0
    from src.lector import leer_datos

    armadas = armar_camino_a(leer_datos(datos, "x"), VARIANTES_CAMINO_A, Opciones())
    estados = {a.variante: a for a in armadas}
    assert estados["costos"].estado == "invalido" and [e.codigo for e in estados["costos"].errores] == ["E18"]
    assert estados["vecinos_aditivo"].estado == "invalido"
    assert [e.codigo for e in estados["vecinos_aditivo"].errores] == ["E21"]
    assert estados["rondas"].estado == "ok" and estados["rondas"].datos.q == 0.5
    assert estados["vecinos_competencia"].estado == "ok"


def test_camino_a_variantes_tiene_prioridad():
    fallas = [["N01"], [], ["N02", "N03"]]
    leido = leido_docente(
        variantes={"politica": "Concentrada", "modelo_rondas": "acumulada", "semilla": 7, "gamma_competencia": 0.9, "fallas": fallas}
    )
    opciones = Opciones(politica="uniforme", semilla=1, gamma_competencia=0.1)
    estados = {a.variante: a.datos for a in armar_camino_a(leido, VARIANTES_CAMINO_A, opciones)}
    rondas = estados["rondas"]
    assert rondas.politicas == ("concentrada",) and rondas.modelo == "acumulada"
    assert rondas.modo_fallas == "fijadas" and rondas.fallas[0][0] and rondas.fallas[2][1]
    assert estados["vecinos_competencia"].gamma == 0.9
    assert estados["vecinos_aditivo"].gamma == 0.5


def test_camino_a_opciones_de_la_linea_de_comandos():
    opciones = Opciones(q=0.3, semilla=5, politica="concentrada", gamma_aditivo=0.2)
    estados = {a.variante: a.datos for a in armar_camino_a(leido_docente(), VARIANTES_CAMINO_A, opciones)}
    assert (estados["rondas"].q, estados["rondas"].semilla) == (0.3, 5)
    assert estados["rondas"].politicas == ("concentrada",)
    assert estados["vecinos_aditivo"].gamma == 0.2


def test_datos_crudos_solo_en_la_docente():
    assert leer_caso(DOCENTE).datos == json.loads(DOCENTE.read_text(encoding="utf-8"))
    assert leer_caso(VARIANTES.parent / "ejemplo_01.json").datos is None


def test_camino_a_decreciente_es_e21():
    leido = leido_docente(variantes={"politica": "decreciente"})
    estados = {a.variante: a for a in armar_camino_a(leido, ("rondas", "costos"), Opciones())}
    assert estados["rondas"].estado == "invalido"
    assert [e.codigo for e in estados["rondas"].errores] == ["E21"]
    assert estados["costos"].estado == "ok"


@pytest.mark.parametrize(
    "modelo, esperado, ganadora",
    [
        ("por_ronda", {"uniforme": 272.0605985053442, "concentrada": 263.927279236059}, "uniforme"),
        ("acumulada", {"uniforme": 171.69756780900173, "concentrada": 173.50669798253438}, "concentrada"),
    ],
)
def test_camino_a_rondas_docente(modelo, esperado, ganadora):
    """Caso de la docente con `--variantes rondas`: B = 30 × 3 = 90 en total, con arrastre,
    fallas sorteadas con q = 0.1 y semilla = 42."""
    d = armar_camino_a(leido_docente(), ("rondas",), Opciones(modelo_rondas=modelo))[0].datos
    r = ejecutar(d)
    comparacion, gana, empate = r.comparacion
    assert comparacion == pytest.approx(esperado, abs=1e-9) and gana == ganadora and empate == []
    for p in r.politicas:
        assert p.asignado == ((30, 30, 30) if p.politica == "uniforme" else (45, 30, 15))
        assert p.presupuesto_sin_usar == 0
        gastado = [0] * d.caso.N
        for ronda in p.rondas:
            for i, x in ronda.asignacion.items():
                gastado[i] += x
        assert sum(gastado) == 90 and max(gastado) <= 18
    primera = r.politicas[0].rondas[0]
    assert ids(d.caso, primera.seleccion) == ["N11", "N14", "N09", "N15", "N12"]
