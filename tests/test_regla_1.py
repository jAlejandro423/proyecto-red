"""Pruebas de la regla 1 de la sustentación individual.

- Rondas: en el subconjunto de la ronda se prueba sacar un nodo que no falló y meter
  otro que no falló; si la utilidad de la ronda sube, se acepta.
- Grafo (competencia): se prueba pasar una unidad de un nodo a un vecino; si la
  utilidad total sube, se acepta.
"""

import random

import pytest

from test_rondas import caso_aleatorio
from src.conjunta import Cobertura
from src.modelo import Caso, Nodo, UtilidadTabla
from src.rondas import POLITICAS, ejecutar_politica, ejecutar_rondas, matriz_fallas_sorteada
from src.vecinos import repartir_competencia, valor_competencia, vecindad


def tabla(*v):
    return UtilidadTabla(tuple(float(x) for x in v))


# ---------- rondas ----------


def caso_cambio():
    """k = 1. A cubre más (f = 2) pero solo aprovecha una unidad; B cubre menos (f = 1)
    y aprovecha las tres. El voraz de la Parte 2 elige A; la regla 1 cambia A por B."""
    nodos = (Nodo("A", (0, 1), tabla(0, 1, 1, 1)), Nodo("B", (0,), tabla(0, 3, 5, 6)))
    return Caso("regla1", 2, 1, 3, 2, (1.0, 1.0), nodos, Cobertura())


def test_rondas_cambia_el_seleccionado_si_sube_la_utilidad_de_la_ronda():
    caso = caso_cambio()
    traza = []
    r = ejecutar_politica(caso, (5, 5), 1, ((False, False),), "uniforme", "por_ronda", traza)
    ronda = r.rondas[0]
    assert ronda.seleccion == (1,)
    assert ronda.asignacion == {1: 3} and ronda.utilidad == 6
    assert ronda.utilidad_conjunta == 1
    regla = traza[0]["regla_1"]
    # El voraz eligió A (utilidad de ronda 1); se probó un cambio y se aceptó.
    assert regla[0] == {"utilidad_antes": 1.0, "evaluados": 1, "cambio": {"sale": "A", "entra": "B", "utilidad": 6.0}}
    assert regla[-1]["cambio"] is None and len(regla) == 2


def test_rondas_no_mete_un_nodo_que_fallo():
    caso = caso_cambio()
    r = ejecutar_politica(caso, (5, 5), 1, ((False, True),), "uniforme", "por_ronda")
    assert r.rondas[0].seleccion == (0,) and r.rondas[0].utilidad == 1


@pytest.mark.parametrize("semilla", range(40))
def test_rondas_la_regla_nunca_baja_y_termina_en_optimo_local(semilla):
    rng = random.Random(semilla)
    caso, topes, T = caso_aleatorio(rng)
    fallas = matriz_fallas_sorteada(semilla, rng.choice([0.0, 0.2, 0.5]), T, caso.N)
    for modelo in ("por_ronda", "acumulada"):
        for politica in POLITICAS:
            traza = []
            r = ejecutar_politica(caso, topes, T, fallas, politica, modelo, traza)
            for ronda, paso in zip(r.rondas, traza):
                regla = paso["regla_1"]
                assert regla[-1]["cambio"] is None
                valores = [e["utilidad_antes"] for e in regla]
                assert valores == sorted(valores) and len(set(valores)) == len(valores)
                assert ronda.utilidad == pytest.approx(valores[-1], abs=1e-9)
                assert set(ronda.seleccion) <= set(ronda.disponibles)
                assert len(set(ronda.seleccion)) == len(ronda.seleccion)
    # Determinismo.
    assert ejecutar_rondas(caso, topes, T, fallas, POLITICAS, "por_ronda") == ejecutar_rondas(
        caso, topes, T, fallas, POLITICAS, "por_ronda"
    )


# ---------- grafo (competencia) ----------


def test_grafo_pasa_una_unidad_a_un_vecino():
    # Cadena N0 – N1 – N2, γ = 1, B = 4. El voraz da (0, 1, 3) con V = 8.5;
    # pasar la unidad de N1 a N2 da (0, 0, 4) con V = 11.
    caso = Caso(
        "v", 3, 3, 4, 0, (),
        (Nodo("N0", (), tabla(0, 0, 6, 10, 10)), Nodo("N1", (), tabla(0, 4, 5, 8, 10)), Nodo("N2", (), tabla(0, 4, 6, 10, 11))),
    )
    v = vecindad(3, [(0, 1), (1, 2)])
    traza = []
    r = repartir_competencia(caso, [0, 1, 2], v, 1.0, (None, None, None), traza)
    assert r.asignacion == {0: 0, 1: 0, 2: 4} and r.utilidad_total == 11
    assert r.presupuesto_usado == 4 and r.presupuesto_sin_usar == 0
    regla = [e for e in traza if "regla_1" in e]
    assert regla[0]["V_antes"] == 8.5
    assert regla[0]["movimiento"] == {"de": "N1", "a": "N2", "V": 11.0}
    assert regla[-1]["movimiento"] is None and len(regla) == 2


def test_grafo_control_de_la_guia_un_paso_no_mejora():
    # (2, 0) vale 7 y pasar una unidad da (1, 1) = 5.5: la regla 1 no lo acepta.
    caso = Caso("v", 2, 2, 2, 0, (), (Nodo("A", (), tabla(0, 6, 7)), Nodo("B", (), tabla(0, 5, 9))))
    v = vecindad(2, [(0, 1)])
    traza = []
    r = repartir_competencia(caso, [0, 1], v, 1.0, (None, None), traza)
    assert r.asignacion == {0: 2, 1: 0} and r.utilidad_total == 7
    assert traza[-1] == {"regla_1": "pasar una unidad a un vecino", "V_antes": 7.0, "evaluados": 1, "movimiento": None}


@pytest.mark.parametrize("semilla", range(60))
def test_grafo_optimo_local_y_topes(semilla):
    rng = random.Random(500 + semilla)
    N = rng.randint(2, 6)
    B = rng.randint(0, 8)
    nodos = []
    for i in range(N):
        valores = [0]
        for _ in range(B):
            valores.append(valores[-1] + rng.randint(0, 6))
        nodos.append(Nodo(f"N{i}", (), tabla(*valores)))
    caso = Caso("v", N, N, B, 0, (), tuple(nodos))
    aristas = [(i, j) for i in range(N) for j in range(i + 1, N) if rng.random() < 0.5]
    v = vecindad(N, aristas)
    topes = tuple(rng.choice([None, rng.randint(0, 4)]) for _ in range(N))
    A = list(range(N))
    gamma = rng.choice([0.0, 0.5, 1.0])
    r = repartir_competencia(caso, A, v, gamma, topes)
    x = r.asignacion
    assert sum(x.values()) == r.presupuesto_usado <= B
    assert all(topes[j] is None or x[j] <= topes[j] for j in A)
    # Ningún paso de una unidad a un vecino mejora V.
    for i in A:
        for j in v[i]:
            if x[i] > 0 and (topes[j] is None or x[j] < topes[j]):
                y = dict(x)
                y[i] -= 1
                y[j] += 1
                assert valor_competencia(caso, A, v, gamma, y) <= r.utilidad_total
