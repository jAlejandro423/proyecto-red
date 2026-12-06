"""Pruebas de la variante costos (sección 3.5.1): voraz modificado y exacto limitado."""

import itertools
import math
import random

import pytest

from modelos_monitor import variante_1
from src.conjunta import Cobertura, Influencia
from src.costos import (
    COTA_COSTOS,
    seleccion_optima_costos,
    seleccionar_con_costos,
    trabajo_exacto_costos,
)
from src.modelo import Caso, Nodo, UtilidadTabla

CERO = UtilidadTabla((0.0,))


def caso_cobertura(cubres, universo=None, pesos=None):
    universo = universo if universo is not None else 1 + max((e for c in cubres for e in c), default=-1)
    pesos = pesos if pesos is not None else (1.0,) * universo
    return Caso(
        nombre="prueba",
        N=len(cubres),
        k=0,
        B=0,
        universo=universo,
        pesos_universo=tuple(pesos),
        nodos=tuple(Nodo(f"N{i}", tuple(c), CERO) for i, c in enumerate(cubres)),
        conjunta=Cobertura(),
    )


# ---------- valores de referencia: variante_1.json (sección 2.8.7) ----------


def test_variante_1_voraz_por_razon_y_ganador():
    caso, costos, P = variante_1()
    traza = []
    r = seleccionar_con_costos(caso, costos, P, traza)
    ids = [caso.nodos[i].id for i in r.indices]
    assert ids == ["N01", "N08", "N05", "N02"]
    assert r.utilidad_conjunta == 12
    assert r.costo_total == 12
    assert r.ganador == "razon"
    assert r.individual is not None and caso.nodos[r.individual].id == "N05"
    assert r.f_individual == 4
    pasos = [p for p in traza if "paso" in p]
    agregados = [p["elegido"] for p in pasos if p["agregado"]]
    assert agregados == ["N01", "N08", "N05", "N02"]
    # Las razones de los agregados: 1.5, 1.5 (empate resuelto por el orden), 0.8, 0.667.
    razones = [p["razon"] for p in pasos if p["agregado"]]
    assert razones[:3] == [1.5, 1.5, 0.8]
    assert razones[3] == pytest.approx(2 / 3)
    assert pasos[0]["razones"]["N08"] == 1.5  # empate exacto con N01, gana el primero


def test_variante_1_optimo_y_trabajo():
    caso, costos, P = variante_1()
    assert trabajo_exacto_costos(caso) == 2**10 * (10 + 28)
    f_opt, indices = seleccion_optima_costos(caso, costos, P)
    assert f_opt == 12
    assert sorted(caso.nodos[i].id for i in indices) == ["N01", "N02", "N05", "N08"]
    # Único óptimo.
    optimos = [
        S
        for r in range(11)
        for S in itertools.combinations(range(10), r)
        if sum(costos[i] for i in S) <= P and caso.conjunta.valor(caso, S) == 12
    ]
    assert len(optimos) == 1


# ---------- reglas del voraz modificado ----------


def test_descarta_el_que_no_cabe_y_sigue():
    # El de mejor razón (0) cuesta 5 > P - gastado; se descarta y se toman los otros.
    caso = caso_cobertura([[0, 1, 2, 3, 4, 5], [6], [7]])
    r = seleccionar_con_costos(caso, (5.0, 1.0, 1.0), 2)
    assert r.indices == (1, 2)
    assert r.costo_total == 2
    assert r.utilidad_conjunta == 2


def test_gana_el_mejor_individual():
    # Voraz por razón: 0 (razón 1) y luego 1 no cabe → f = 1. Individual: 1, f = 10.
    caso = caso_cobertura([[0], list(range(1, 11))])
    r = seleccionar_con_costos(caso, (1.0, 10.0), 10)
    assert r.ganador == "individual"
    assert r.indices == (1,)
    assert r.utilidad_conjunta == 10
    assert r.costo_total == 10


def test_empate_entre_razon_e_individual_gana_razon():
    caso = caso_cobertura([[0, 1]])
    r = seleccionar_con_costos(caso, (1.0,), 1)
    assert r.ganador == "razon"
    assert r.indices == (0,)


def test_ningun_nodo_cabe():
    caso = caso_cobertura([[0], [1]])
    r = seleccionar_con_costos(caso, (3.0, 4.0), 2)
    assert r.indices == ()
    assert r.utilidad_conjunta == 0
    assert r.costo_total == 0
    assert r.individual is None
    assert r.ganador == "razon"
    assert seleccion_optima_costos(caso, (3.0, 4.0), 2) == (0.0, ())


def test_presupuesto_cero_y_k_no_se_usa():
    caso = caso_cobertura([[0], [1], [2]])
    assert seleccionar_con_costos(caso, (1.0, 1.0, 1.0), 0).indices == ()
    # k = 0 en el caso: los costos mandan, no el cupo.
    assert len(seleccionar_con_costos(caso, (1.0, 1.0, 1.0), 3).indices) == 3


def test_razon_exacta_sin_redondeo():
    # 0.1 + 0.2 frente a 0.3 con costo 1: la razón mayor en coma flotante gana.
    caso = caso_cobertura([[0], [1]], pesos=(0.3, 0.1 + 0.2))
    r = seleccionar_con_costos(caso, (1.0, 1.0), 1)
    assert r.indices == (1,)


def test_influencia_en_el_voraz_con_costos():
    inf = Influencia.desde_aristas((1.0, 2.0, 3.0), [(0, 1, 0.5), (1, 2, 0.5)])
    caso = Caso("inf", 3, 0, 0, 0, (), tuple(Nodo(i, (), CERO) for i in range(3)), inf)
    r = seleccionar_con_costos(caso, (1.0, 1.0, 1.0), 1)
    # f({1}) = 2 + 0.5·1 + 0.5·3 = 4 y f({2}) = 3 + 0.5·2 = 4: empate exacto, gana el primero.
    assert r.indices == (1,)
    assert trabajo_exacto_costos(caso) == 2**3 * (3 + 4)


@pytest.mark.parametrize("semilla", range(150))
def test_garantia_contra_fuerza_bruta(semilla):
    rng = random.Random(semilla)
    N = rng.randint(1, 8)
    U = rng.randint(1, 10)
    cubres = [rng.sample(range(U), rng.randint(0, min(U, 4))) for _ in range(N)]
    pesos = [rng.choice([1.0, 2.0, 0.5, 3.0]) for _ in range(U)]
    caso = caso_cobertura(cubres, U, pesos)
    costos = tuple(float(rng.randint(1, 6)) for _ in range(N))
    P = rng.randint(0, 15)
    r = seleccionar_con_costos(caso, costos, P)
    assert r.costo_total <= P
    assert sum(costos[i] for i in r.indices) == r.costo_total
    assert math.isclose(r.utilidad_conjunta, caso.conjunta.valor(caso, r.indices), abs_tol=1e-9)
    f_opt, S = seleccion_optima_costos(caso, costos, P)
    assert sum(costos[i] for i in S) <= P
    assert r.utilidad_conjunta <= f_opt + 1e-9
    assert r.utilidad_conjunta >= COTA_COSTOS * f_opt - 1e-9


def test_cota():
    assert COTA_COSTOS == pytest.approx(0.5 * (1 - 1 / math.e))
