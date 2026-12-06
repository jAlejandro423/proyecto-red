"""Pruebas de la variante rondas (sección 3.5.2): fallas, políticas y modelos."""

import random

import pytest

from modelos_monitor import variante_2
from src.conjunta import Cobertura
from src.modelo import Caso, Nodo, UtilidadLog, UtilidadTabla
from src.rondas import (
    POLITICAS,
    comparar,
    ejecutar_politica,
    ejecutar_rondas,
    matriz_fallas_fijada,
    matriz_fallas_sorteada,
    tope_ronda,
)


def caso_v2():
    caso, topes, T, fallan = variante_2()
    fallas = matriz_fallas_fijada(fallan, [n.id for n in caso.nodos])
    return caso, topes, T, fallas


def ids(caso, indices):
    return [caso.nodos[i].id for i in indices]


# ---------- valores de referencia: variante_2.json (sección 2.8.7) ----------

ESPERADO = {
    "por_ronda": {"uniforme": 400, "concentrada": 389, "decreciente": 376},
    "acumulada": {"uniforme": 338, "concentrada": 389, "decreciente": 340},
}
GANADORA = {"por_ronda": "uniforme", "acumulada": "concentrada"}


@pytest.mark.parametrize("modelo", ["por_ronda", "acumulada"])
def test_variante_2_totales_y_ganadora(modelo):
    caso, topes, T, fallas = caso_v2()
    resultados = ejecutar_rondas(caso, topes, T, fallas, POLITICAS, modelo)
    assert [r.politica for r in resultados] == list(POLITICAS)
    assert {r.politica: r.utilidad_total for r in resultados} == ESPERADO[modelo]
    comparacion, ganadora, empate = comparar(resultados)
    assert comparacion == ESPERADO[modelo]
    assert ganadora == GANADORA[modelo]
    assert empate == []


DETALLE = {
    "uniforme": [
        ({"N05": 1, "N06": 1, "N07": 1, "N08": 1}, 102, 102),
        ({"N05": 1, "N06": 1, "N07": 1, "N08": 1}, 102, 76),
        ({"N10": 3, "N05": 1, "N06": 1, "N07": 1}, 196, 160),
    ],
    "concentrada": [
        ({"N01": 1, "N02": 1, "N03": 1, "N04": 1}, 30, 30),
        ({"N05": 3, "N06": 3, "N07": 3, "N08": 3}, 232, 232),
        ({"N10": 3, "N09": 3}, 127, 127),
    ],
    "decreciente": [
        ({"N01": 1, "N02": 1, "N03": 1, "N04": 1}, 30, 30),
        ({"N05": 2, "N06": 2, "N07": 2, "N08": 2}, 178, 178),
        ({"N10": 2, "N05": 1, "N06": 1, "N07": 1}, 168, 132),
    ],
}


@pytest.mark.parametrize("politica", POLITICAS)
def test_variante_2_detalle_por_ronda(politica):
    caso, topes, T, fallas = caso_v2()
    for modelo, columna in (("por_ronda", 1), ("acumulada", 2)):
        r = ejecutar_politica(caso, topes, T, fallas, politica, modelo)
        assert len(r.rondas) == 3
        for ronda, esperado in zip(r.rondas, DETALLE[politica]):
            asignacion = {caso.nodos[i].id: x for i, x in ronda.asignacion.items()}
            assert asignacion == esperado[0]
            assert ids(caso, ronda.seleccion) == list(esperado[0])  # orden de elección
            assert ronda.utilidad == esperado[columna]


def test_variante_2_uniforme_ronda_1_excluye_topes_cero():
    caso, topes, T, fallas = caso_v2()
    r = ejecutar_politica(caso, topes, T, fallas, "uniforme", "por_ronda")
    ronda = r.rondas[0]
    assert ids(caso, ronda.fallan) == ["N09", "N10"]
    # N01–N04 no fallan pero su tope es ⌊1/3⌋ = 0: no son candidatos.
    assert ids(caso, ronda.disponibles) == ["N05", "N06", "N07", "N08"]
    assert all(ronda.topes[i] > 0 for i in ronda.seleccion)


# ---------- topes por política ----------


def test_tope_ronda():
    assert [tope_ronda("uniforme", 7, 3, t) for t in (1, 2, 3)] == [2, 3, 7]
    assert tope_ronda("concentrada", 7, 3, 1) == 7
    assert tope_ronda("decreciente", 7, 3, 1) == 4
    assert tope_ronda("decreciente", 1, 3, 2) == 1
    assert tope_ronda("decreciente", 0, 3, 2) == 0
    with pytest.raises(ValueError):
        tope_ronda("otra", 1, 1, 1)


# ---------- fallas ----------


def test_matriz_sorteada_determinista():
    a = matriz_fallas_sorteada(7, 0.3, 4, 6)
    b = matriz_fallas_sorteada(7, 0.3, 4, 6)
    assert a == b
    assert len(a) == 4 and all(len(f) == 6 for f in a)
    rng = random.Random(7)
    assert a == tuple(tuple(rng.random() < 0.3 for _ in range(6)) for _ in range(4))
    assert matriz_fallas_sorteada(7, 0.0, 2, 3) == ((False,) * 3,) * 2
    assert matriz_fallas_sorteada(7, 1.0, 2, 3) == ((True,) * 3,) * 2


def test_matriz_fijada_compara_como_texto():
    m = matriz_fallas_fijada([["1", "B"], []], [1, "A", "B"])
    assert m == ((True, False, True), (False, False, False))


# ---------- propiedades generales ----------


def caso_aleatorio(rng):
    N = rng.randint(1, 7)
    U = rng.randint(1, 8)
    nodos = []
    for i in range(N):
        cubre = tuple(sorted(rng.sample(range(U), rng.randint(0, min(3, U)))))
        if rng.random() < 0.5:
            valores, actual, paso = [rng.choice([0.0, 1.0])], None, rng.randint(1, 9)
            actual = valores[0]
            for _ in range(rng.randint(0, 5)):
                actual += paso
                valores.append(actual)
                paso = rng.randint(0, paso)
            u = UtilidadTabla(tuple(valores))
        else:
            u = UtilidadLog(rng.uniform(0.5, 5), rng.uniform(0.1, 2))
        nodos.append(Nodo(i, cubre, u))
    caso = Caso("r", N, rng.randint(1, N), rng.randint(0, 12), U, (1.0,) * U, tuple(nodos), Cobertura())
    topes = tuple(rng.randint(0, 8) for _ in range(N))
    T = rng.randint(1, 4)
    return caso, topes, T


@pytest.mark.parametrize("semilla", range(60))
def test_propiedades(semilla):
    rng = random.Random(semilla)
    caso, topes, T = caso_aleatorio(rng)
    fallas = matriz_fallas_sorteada(semilla, rng.choice([0.0, 0.2, 0.5]), T, caso.N)
    for modelo in ("por_ronda", "acumulada"):
        resultados = ejecutar_rondas(caso, topes, T, fallas, POLITICAS, modelo)
        for r in resultados:
            gastado = [0] * caso.N
            participo = set()
            for t, ronda in enumerate(r.rondas, start=1):
                assert ronda.ronda == t
                assert set(ronda.fallan) == {i for i in range(caso.N) if fallas[t - 1][i]}
                # Disponibles: no fallan y tope > 0; la selección sale solo de ellos.
                assert set(ronda.seleccion) <= set(ronda.disponibles)
                assert len(ronda.seleccion) == min(caso.k, len(ronda.disponibles))
                for i in ronda.disponibles:
                    assert not fallas[t - 1][i]
                    assert tope_ronda(r.politica, topes[i] - gastado[i], T, t) > 0
                for i in ronda.seleccion:
                    assert 0 < ronda.topes[i]
                    assert ronda.asignacion[i] <= ronda.topes[i]
                assert sum(ronda.asignacion.values()) <= caso.B
                for i, x in ronda.asignacion.items():
                    gastado[i] += x
                participo |= set(ronda.seleccion)
                assert ronda.restante == tuple(topes[i] - gastado[i] for i in range(caso.N))
                if modelo == "acumulada":
                    assert ronda.acumulado == tuple(gastado)
                else:
                    assert ronda.acumulado is None
            assert all(gastado[i] <= topes[i] for i in range(caso.N))
            if modelo == "acumulada":
                # La suma de las rondas es exactamente Σ u_i(X_final) de los que participaron.
                esperado = sum(caso.nodos[i].utilidad.valor(gastado[i]) for i in participo)
                assert r.utilidad_total == pytest.approx(esperado, abs=1e-9)
            else:
                esperado = sum(
                    caso.nodos[i].utilidad.valor(x) for ronda in r.rondas for i, x in ronda.asignacion.items()
                )
                assert r.utilidad_total == pytest.approx(esperado, abs=1e-9)


def test_misma_matriz_para_todas_las_politicas_y_determinismo():
    rng = random.Random(3)
    caso, topes, T = caso_aleatorio(rng)
    fallas = matriz_fallas_sorteada(11, 0.3, T, caso.N)
    a = ejecutar_rondas(caso, topes, T, fallas, POLITICAS, "por_ronda")
    b = ejecutar_rondas(caso, topes, T, fallas, POLITICAS, "por_ronda")
    assert a == b
    for r in a:
        assert [ronda.fallan for ronda in r.rondas] == [ronda.fallan for ronda in a[0].rondas]


def test_acumulada_cuenta_u0_una_vez():
    u = UtilidadTabla((5.0, 8.0, 10.0))
    caso = Caso("u0", 1, 1, 1, 1, (1.0,), (Nodo("A", (0,), u),), Cobertura())
    sin_fallas = ((False,), (False,))
    r = ejecutar_politica(caso, (2,), 2, sin_fallas, "concentrada", "acumulada")
    # Ronda 1: u(0) + [u(1) − u(0)] = 8; ronda 2: u(2) − u(1) = 2. Total u(2) = 10.
    assert [ronda.utilidad for ronda in r.rondas] == [8.0, 2.0]
    assert r.utilidad_total == 10.0
    p = ejecutar_politica(caso, (2,), 2, sin_fallas, "concentrada", "por_ronda")
    assert p.utilidad_total == 16.0  # u(1) + u(1)


def test_comparar_empate_y_una_politica():
    caso = Caso("e", 1, 1, 1, 1, (1.0,), (Nodo("A", (0,), UtilidadTabla((0.0, 1.0))),), Cobertura())
    fallas = ((False,),)
    resultados = ejecutar_rondas(caso, (1,), 1, fallas, POLITICAS, "por_ronda")
    comparacion, ganadora, empate = comparar(resultados)
    assert comparacion == {"uniforme": 1.0, "concentrada": 1.0, "decreciente": 1.0}
    assert ganadora == "uniforme"
    assert empate == ["uniforme", "concentrada", "decreciente"]
    solo = ejecutar_rondas(caso, (1,), 1, fallas, ("decreciente",), "por_ronda")
    assert comparar(solo) == ({"decreciente": 1.0}, "decreciente", [])


def test_traza_por_politica_y_ronda():
    caso, topes, T, fallas = caso_v2()
    traza = []
    ejecutar_rondas(caso, topes, T, fallas, ("uniforme",), "acumulada", traza)
    assert len(traza) == 1 and traza[0]["politica"] == "uniforme"
    rondas = traza[0]["rondas"]
    assert [r["ronda"] for r in rondas] == [1, 2, 3]
    assert rondas[0]["fallan"] == ["N09", "N10"]
    assert rondas[0]["disponibles"] == ["N05", "N06", "N07", "N08"]
    assert rondas[0]["topes"] == {"N05": 1, "N06": 1, "N07": 1, "N08": 1}
    assert rondas[0]["seleccion"] and rondas[0]["reparto"]
