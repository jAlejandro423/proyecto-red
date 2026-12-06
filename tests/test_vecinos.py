"""Pruebas de vecinos_aditivo y vecinos_competencia (secciones 3.5.3 y 3.5.4)."""

import math
import random

import pytest

from modelos_monitor import variante_3
from src.exactos import voraz_coincide
from src.modelo import H_POR_DEFECTO, Caso, Nodo, UtilidadAgrupada, UtilidadLog, UtilidadTabla
from src.seleccion import seleccionar
from src.vecinos import (
    aristas_entre,
    grados,
    repartir_aditivo,
    repartir_competencia,
    reparto_optimo_aditivo,
    reparto_optimo_competencia,
    trabajo_dp_aditivo,
    trabajo_enumeracion,
    valor_competencia,
    vecindad,
)


def tabla(*v):
    return UtilidadTabla(tuple(float(x) for x in v))


def caso_simple(utilidades, B, ids=None):
    ids = ids or [f"N{i}" for i in range(len(utilidades))]
    return Caso("v", len(utilidades), len(utilidades), B, 0, (), tuple(Nodo(i, (), u) for i, u in zip(ids, utilidades)))


def por_id(caso, asignacion):
    return {caso.nodos[i].id: x for i, x in asignacion.items() if x > 0}


# ---------- vecindad ----------


def test_vecindad_sin_direccion_ni_repetidas():
    v = vecindad(4, [(0, 1), (1, 0), (1, 2), (2, 1), (3, 3)])
    assert v == (frozenset({1}), frozenset({0, 2}), frozenset({1}), frozenset())
    assert grados(v, [0, 1, 2, 3]) == {0: 1, 1: 2, 2: 1, 3: 0}
    assert grados(v, [0, 2]) == {0: 0, 2: 0}  # N_A(i) = N(i) ∩ A
    assert aristas_entre(v, [0, 1, 2]) == 2
    assert aristas_entre(v, [0, 2]) == 0


# ---------- valores de referencia: variante_3.json, aditivo (sección 2.8.7) ----------


def test_variante_3_aditivo():
    caso, aristas, gamma, h, topes = variante_3("aditivo")
    v = vecindad(caso.N, aristas)
    A = list(range(caso.N))
    d = grados(v, A)
    assert {caso.nodos[i].id: g for i, g in d.items()} == {
        "N01": 2, "N02": 3, "N03": 3, "N04": 3, "N05": 4,
        "N06": 3, "N07": 3, "N08": 3, "N09": 3, "N10": 1,
    }
    r = repartir_aditivo(caso, A, v, gamma, h, topes)
    assert por_id(caso, r.reparto.asignacion) == {
        "N02": 1, "N03": 1, "N04": 1, "N05": 2, "N07": 1, "N08": 1, "N09": 1,
    }
    assert r.reparto.utilidad_total == 118
    assert r.grados == d
    assert trabajo_dp_aditivo(len(A), caso.B) == 640
    assert reparto_optimo_aditivo(r.caso_agrupado, A) == 118


# ---------- valores de referencia: variante_3.json, competencia (sección 2.8.7) ----------


def test_variante_3_competencia_es_contraejemplo():
    caso, aristas, gamma, _, topes = variante_3("competencia")
    v = vecindad(caso.N, aristas)
    A = list(range(caso.N))
    traza = []
    r = repartir_competencia(caso, A, v, gamma, topes, traza)
    assert por_id(caso, r.asignacion) == {"N10": 2}
    assert r.utilidad_total == 16
    # Primera unidad: Δ(N10) = 12 frente a 11 de N09; segunda: Δ(N10) = 4, Δ(N09) = −0.5.
    assert traza[0]["asignada_a"] == "N10" and traza[0]["ganancia"] == 12
    assert traza[0]["ganancias"]["N09"] == 11
    assert traza[1]["asignada_a"] == "N10" and traza[1]["ganancia"] == 4
    assert traza[1]["ganancias"]["N09"] == -0.5
    assert aristas_entre(v, A) == 14
    assert trabajo_enumeracion(caso.B, len(A), 14) == 1584
    optimo, x = reparto_optimo_competencia(caso, A, v, gamma, topes)
    assert optimo == 18
    assert por_id(caso, x) == {"N09": 2}
    assert r.utilidad_total / optimo == pytest.approx(16 / 18)


# ---------- aditivo: propiedades ----------


def test_utilidad_agrupada_trunca_todo_en_el_tope():
    U = UtilidadAgrupada(tabla(0, 4, 6, 7), tabla(0, 3, 5, 6), 2.0, tope=2)
    assert [U.valor(x) for x in range(5)] == [0, 10, 16, 16, 16]
    assert [U.ganancia(x) for x in range(4)] == [10, 6, 0, 0]
    sin_tope = UtilidadAgrupada(tabla(0, 4), H_POR_DEFECTO, 1.0)
    assert sin_tope.valor(3) == pytest.approx(4 + math.log(4))


def test_h_por_defecto_es_ln_1_mas_x():
    caso = caso_simple([tabla(0, 1), tabla(0, 1)], 2)
    v = vecindad(2, [(0, 1)])
    r = repartir_aditivo(caso, [0, 1], v, 0.5, None, (None, None))
    assert r.reparto.utilidad_total == pytest.approx(2 * (1 + 0.5 * math.log(2)))


def test_aditivo_solo_entre_los_participantes():
    # A = {0, 2}: la arista 0–1 no cuenta porque 1 no participa.
    caso = caso_simple([tabla(0, 1), tabla(0, 9), tabla(0, 1)], 1)
    v = vecindad(3, [(0, 1), (0, 2)])
    r = repartir_aditivo(caso, [0, 2], v, 1.0, tabla(0, 1), (None, None, None))
    assert r.grados == {0: 1, 2: 1}
    assert set(r.reparto.asignacion) == {0, 2}


@pytest.mark.parametrize("semilla", range(80))
def test_aditivo_igual_a_la_dp_y_respeta_topes(semilla):
    rng = random.Random(semilla)
    N = rng.randint(1, 6)
    utilidades = []
    for _ in range(N):
        if rng.random() < 0.5:
            vals, paso, actual = [0.0], rng.randint(1, 9), 0.0
            for _ in range(rng.randint(0, 5)):
                actual += paso
                vals.append(actual)
                paso = rng.randint(0, paso)
            utilidades.append(UtilidadTabla(tuple(vals)))
        else:
            utilidades.append(UtilidadLog(rng.uniform(0.5, 4), rng.uniform(0.1, 2)))
    caso = caso_simple(utilidades, rng.randint(0, 10))
    aristas = [(i, j) for i in range(N) for j in range(i + 1, N) if rng.random() < 0.5]
    v = vecindad(N, aristas)
    A = sorted(rng.sample(range(N), rng.randint(1, N)))
    topes = tuple(rng.choice([None, 0, 1, 2, 3, 5]) for _ in range(N))
    h = rng.choice([None, tabla(0, 3, 5, 6)])
    r = repartir_aditivo(caso, A, v, rng.uniform(0, 1), h, topes)
    for i, x in r.reparto.asignacion.items():
        assert topes[i] is None or x <= topes[i]
    assert voraz_coincide(r.reparto.utilidad_total, reparto_optimo_aditivo(r.caso_agrupado, A))


# ---------- competencia: propiedades ----------


def test_competencia_b_cero_y_factor():
    caso = caso_simple([tabla(2, 5)], 0)
    v = vecindad(1, [])
    r = repartir_competencia(caso, [0], v, 0.3, (None,))
    assert r.asignacion == {0: 0}
    assert r.utilidad_total == 2  # u(0) con factor 1
    assert valor_competencia(caso, [0], v, 0.3, {0: 0}) == 2


def test_competencia_para_cuando_ninguna_ganancia_es_positiva():
    # Dos vecinos con γ = 1 y B = 2: la segunda unidad en el otro baja V.
    caso = caso_simple([tabla(0, 10, 10), tabla(0, 10, 10)], 2)
    v = vecindad(2, [(0, 1)])
    r = repartir_competencia(caso, [0, 1], v, 1.0, (None, None))
    assert r.asignacion == {0: 1, 1: 0}
    assert r.presupuesto_usado == 1 and r.presupuesto_sin_usar == 1
    assert r.utilidad_total == 10


@pytest.mark.parametrize("semilla", range(80))
def test_competencia_topes_y_brecha(semilla):
    rng = random.Random(semilla)
    N = rng.randint(1, 5)
    utilidades = []
    for _ in range(N):
        vals, paso, actual = [rng.choice([0.0, 1.0])], rng.randint(1, 9), 0.0
        actual = vals[0]
        for _ in range(rng.randint(0, 4)):
            actual += paso
            vals.append(actual)
            paso = rng.randint(0, paso)
        utilidades.append(UtilidadTabla(tuple(vals)))
    caso = caso_simple(utilidades, rng.randint(0, 6))
    aristas = [(i, j) for i in range(N) for j in range(i + 1, N) if rng.random() < 0.5]
    v = vecindad(N, aristas)
    A = sorted(rng.sample(range(N), rng.randint(1, N)))
    topes = tuple(rng.choice([None, 0, 1, 2, 3]) for _ in range(N))
    gamma = rng.uniform(0, 1)
    r = repartir_competencia(caso, A, v, gamma, topes)
    assert set(r.asignacion) == set(A)
    for i, x in r.asignacion.items():
        assert topes[i] is None or x <= topes[i]
    assert sum(r.asignacion.values()) == r.presupuesto_usado <= caso.B
    assert r.utilidad_total == pytest.approx(valor_competencia(caso, A, v, gamma, r.asignacion))
    optimo, x = reparto_optimo_competencia(caso, A, v, gamma, topes)
    assert sum(x.values()) <= caso.B
    assert all(topes[i] is None or x[i] <= topes[i] for i in A)
    assert optimo == pytest.approx(valor_competencia(caso, A, v, gamma, x))
    assert r.utilidad_total <= optimo + 1e-9


# ---------- k en vecinos_* del camino B: primero la selección base ----------


def test_con_k_se_reparte_solo_entre_los_seleccionados():
    caso, aristas, gamma, h, topes = variante_3("aditivo")
    # Coberturas inventadas para tener f: el voraz base elige 3 nodos.
    from dataclasses import replace

    from src.conjunta import Cobertura

    cubres = [(0,), (1, 2), (3,), (4, 5, 6), (7,), (8,), (9,), (10, 11), (12,), (13,)]
    nodos = tuple(replace(n, cubre=c) for n, c in zip(caso.nodos, cubres))
    caso_k = replace(caso, nodos=nodos, k=3, universo=14, pesos_universo=(1.0,) * 14, conjunta=Cobertura())
    S = seleccionar(caso_k)
    assert [caso.nodos[i].id for i in S.indices] == ["N04", "N02", "N08"]
    v = vecindad(caso.N, aristas)
    r = repartir_aditivo(caso_k, S.indices, v, gamma, h, topes)
    assert set(r.reparto.asignacion) == set(S.indices)
    assert r.grados == {i: len(v[i] & set(S.indices)) for i in S.indices}
