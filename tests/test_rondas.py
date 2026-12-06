"""Pruebas de la variante rondas (sección 3.5.2): presupuesto total, arrastre, fallas,
políticas y modelos."""

import random

import pytest

from modelos_monitor import variante_2
from src.conjunta import Cobertura
from src.modelo import Caso, Nodo, UtilidadLog, UtilidadTabla
from src.rondas import (
    POLITICAS,
    asignados,
    comparar,
    ejecutar_politica,
    ejecutar_rondas,
    matriz_fallas_fijada,
    matriz_fallas_sorteada,
)


def caso_v2():
    caso, topes, T, fallan = variante_2()
    fallas = matriz_fallas_fijada(fallan, [n.id for n in caso.nodos])
    return caso, topes, T, fallas


def ids(caso, indices):
    return [caso.nodos[i].id for i in indices]


def test_politicas_son_dos():
    assert POLITICAS == ("uniforme", "concentrada")


# ---------- lo asignado a cada ronda ----------


def test_asignados_variante_2():
    assert asignados("uniforme", 15, 3) == [5, 5, 5]
    # S = 6: ⌊15·3/6⌋ = 7, ⌊15·2/6⌋ = 5 y la última recibe 15 − 12 = 3.
    assert asignados("concentrada", 15, 3) == [7, 5, 3]


def test_asignados_ultima_ronda_recibe_el_resto():
    assert asignados("uniforme", 10, 3) == [3, 3, 4]
    assert asignados("uniforme", 2, 3) == [0, 0, 2]  # B < T
    assert asignados("concentrada", 2, 3) == [1, 0, 1]
    assert asignados("uniforme", 0, 4) == [0, 0, 0, 0]
    assert asignados("concentrada", 0, 2) == [0, 0]
    assert asignados("uniforme", 7, 1) == [7]
    assert asignados("concentrada", 7, 1) == [7]
    assert asignados("concentrada", 90, 3) == [45, 30, 15]
    with pytest.raises(ValueError):
        asignados("decreciente", 1, 1)


@pytest.mark.parametrize("semilla", range(40))
def test_asignados_suman_B_y_no_son_negativos(semilla):
    rng = random.Random(semilla)
    B, T = rng.randint(0, 200), rng.randint(1, 12)
    for politica in POLITICAS:
        a = asignados(politica, B, T)
        assert len(a) == T and sum(a) == B and min(a) >= 0
    S = T * (T + 1) // 2
    assert asignados("concentrada", B, T)[:-1] == [B * (T - t + 1) // S for t in range(1, T)]


# ---------- valores de referencia: variante_2.json (sección 2.8.7) ----------

ESPERADO = {
    "por_ronda": {"uniforme": 344, "concentrada": 326},
    "acumulada": {"uniforme": 324, "concentrada": 326},
}
GANADORA = {"por_ronda": "uniforme", "acumulada": "concentrada"}


@pytest.mark.parametrize("modelo", ["por_ronda", "acumulada"])
def test_variante_2_totales_y_ganadora(modelo):
    caso, topes, T, fallas = caso_v2()
    assert caso.B == 15  # el total de las T rondas
    resultados = ejecutar_rondas(caso, topes, T, fallas, POLITICAS, modelo)
    assert [r.politica for r in resultados] == list(POLITICAS)
    assert {r.politica: r.utilidad_total for r in resultados} == ESPERADO[modelo]
    comparacion, ganadora, empate = comparar(resultados)
    assert comparacion == ESPERADO[modelo]
    assert ganadora == GANADORA[modelo]
    assert empate == []


# (asignado, disponible, asignación en orden de selección, utilidad, sobrante)
DETALLE = {
    ("uniforme", "por_ronda"): [
        (5, 5, {"N01": 1, "N02": 1, "N03": 1, "N04": 1}, 30, 1),
        (5, 6, {"N05": 2, "N06": 2, "N07": 1, "N08": 1}, 143, 0),
        (5, 5, {"N10": 3, "N05": 1, "N06": 1, "N07": 0}, 171, 0),
    ],
    ("concentrada", "por_ronda"): [
        (7, 7, {"N01": 1, "N02": 1, "N03": 1, "N04": 1}, 30, 3),
        (5, 8, {"N05": 2, "N06": 2, "N07": 2, "N08": 2}, 178, 0),
        (3, 3, {"N10": 3, "N05": 0, "N06": 0, "N07": 0}, 118, 0),
    ],
    ("uniforme", "acumulada"): [
        (5, 5, {"N01": 1, "N02": 1, "N03": 1, "N04": 1}, 30, 1),
        (5, 6, {"N05": 2, "N06": 2, "N07": 1, "N08": 1}, 143, 0),
        (5, 5, {"N10": 3, "N05": 1, "N06": 0, "N07": 1}, 151, 0),
    ],
    ("concentrada", "acumulada"): [
        (7, 7, {"N01": 1, "N02": 1, "N03": 1, "N04": 1}, 30, 3),
        (5, 8, {"N05": 2, "N06": 2, "N07": 2, "N08": 2}, 178, 0),
        (3, 3, {"N10": 3, "N05": 0, "N06": 0, "N07": 0}, 118, 0),
    ],
}


@pytest.mark.parametrize("politica,modelo", list(DETALLE))
def test_variante_2_detalle_por_ronda(politica, modelo):
    caso, topes, T, fallas = caso_v2()
    r = ejecutar_politica(caso, topes, T, fallas, politica, modelo)
    assert r.asignado == tuple(a for a, *_ in DETALLE[politica, modelo])
    assert r.presupuesto_sin_usar == 0
    assert len(r.rondas) == 3
    for ronda, (a, disponible, asignacion, utilidad, sobrante) in zip(r.rondas, DETALLE[politica, modelo]):
        assert ronda.asignado == a
        assert ronda.disponible == disponible
        assert {caso.nodos[i].id: x for i, x in ronda.asignacion.items()} == asignacion
        assert ids(caso, ronda.seleccion) == list(asignacion)  # orden de elección
        assert ronda.utilidad == utilidad
        assert ronda.sobrante == sobrante
        assert ronda.presupuesto_usado == disponible - sobrante


def test_variante_2_candidatos_y_topes_restantes():
    caso, topes, T, fallas = caso_v2()
    r = ejecutar_politica(caso, topes, T, fallas, "uniforme", "por_ronda")
    ronda = r.rondas[0]
    assert ids(caso, ronda.fallan) == ["N09", "N10"]
    # Ya no hay tope por política: todos los que no fallan y tienen R_i > 0 son candidatos.
    assert ids(caso, ronda.disponibles) == ["N01", "N02", "N03", "N04", "N05", "N06", "N07", "N08"]
    assert {caso.nodos[i].id: R for i, R in ronda.topes.items()} == {"N01": 1, "N02": 1, "N03": 1, "N04": 1}
    # En la ronda 3, N01–N04 fallan; los demás conservan R_i > 0.
    assert "N01" not in ids(caso, r.rondas[2].disponibles)


# ---------- arrastre y presupuesto ----------


def un_nodo(valores, tope, B, k=1):
    u = UtilidadTabla(tuple(float(v) for v in valores))
    return Caso("a", 1, k, B, 1, (1.0,), (Nodo("A", (0,), u),), Cobertura()), (tope,)


def test_lo_que_no_se_gasta_pasa_a_la_ronda_siguiente():
    caso, topes = un_nodo([0, 5, 9, 12, 14], 4, 4)
    # Ronda 1: el único nodo falla, sobra todo; ronda 2 recibe los 4 restantes.
    fallas = ((True,), (False,))
    r = ejecutar_politica(caso, topes, 2, fallas, "uniforme", "por_ronda")
    assert [(x.asignado, x.disponible, x.presupuesto_usado, x.sobrante) for x in r.rondas] == [
        (2, 2, 0, 2),
        (2, 4, 4, 0),
    ]
    assert r.utilidad_total == 14.0 and r.presupuesto_sin_usar == 0


def test_sobrante_final_es_presupuesto_sin_usar():
    caso, topes = un_nodo([0, 5, 9], 2, 6)  # tope 2, B = 6
    r = ejecutar_politica(caso, topes, 3, ((False,),) * 3, "uniforme", "por_ronda")
    assert [x.presupuesto_usado for x in r.rondas] == [2, 0, 0]
    assert r.rondas[1].disponibles == ()  # R_i = 0: deja de ser candidato
    assert r.presupuesto_sin_usar == 4 == r.rondas[-1].sobrante


def test_B_cero_y_B_menor_que_T():
    caso, topes = un_nodo([0, 5, 9], 2, 0)
    r = ejecutar_politica(caso, topes, 3, ((False,),) * 3, "concentrada", "por_ronda")
    assert r.asignado == (0, 0, 0) and r.utilidad_total == 0.0 and r.presupuesto_sin_usar == 0
    caso, topes = un_nodo([0, 5, 9], 2, 2)
    r = ejecutar_politica(caso, topes, 3, ((False,),) * 3, "uniforme", "por_ronda")
    assert r.asignado == (0, 0, 2)
    assert [x.presupuesto_usado for x in r.rondas] == [0, 0, 2]
    assert r.utilidad_total == 9.0


def test_politica_desconocida():
    caso, topes = un_nodo([0, 1], 1, 1)
    with pytest.raises(ValueError):
        ejecutar_politica(caso, topes, 1, ((False,),), "decreciente", "por_ronda")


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
    caso = Caso("r", N, rng.randint(1, N), rng.randint(0, 30), U, (1.0,) * U, tuple(nodos), Cobertura())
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
            assert sum(r.asignado) == caso.B and list(r.asignado) == asignados(r.politica, caso.B, T)
            gastado = [0] * caso.N
            participo = set()
            sobrante = 0
            for t, ronda in enumerate(r.rondas, start=1):
                assert ronda.ronda == t
                assert ronda.asignado == r.asignado[t - 1]
                assert ronda.disponible == ronda.asignado + sobrante
                assert set(ronda.fallan) == {i for i in range(caso.N) if fallas[t - 1][i]}
                # Candidatos: no fallan y R_i > 0; la selección sale solo de ellos.
                assert set(ronda.disponibles) == {
                    i for i in range(caso.N) if not fallas[t - 1][i] and topes[i] - gastado[i] > 0
                }
                assert set(ronda.seleccion) <= set(ronda.disponibles)
                assert len(ronda.seleccion) == min(caso.k, len(ronda.disponibles))
                for i in ronda.seleccion:
                    assert ronda.topes[i] == topes[i] - gastado[i]
                    assert ronda.asignacion[i] <= ronda.topes[i]
                usado = sum(ronda.asignacion.values())
                assert usado == ronda.presupuesto_usado <= ronda.disponible
                sobrante = ronda.disponible - usado
                assert ronda.sobrante == sobrante
                for i, x in ronda.asignacion.items():
                    gastado[i] += x
                participo |= set(ronda.seleccion)
                assert ronda.restante == tuple(topes[i] - gastado[i] for i in range(caso.N))
                if modelo == "acumulada":
                    assert ronda.acumulado == tuple(gastado)
                else:
                    assert ronda.acumulado is None
            assert r.presupuesto_sin_usar == sobrante
            assert sum(gastado) + sobrante == caso.B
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
    caso = Caso("u0", 1, 1, 2, 1, (1.0,), (Nodo("A", (0,), u),), Cobertura())
    sin_fallas = ((False,), (False,))
    r = ejecutar_politica(caso, (2,), 2, sin_fallas, "uniforme", "acumulada")
    # Ronda 1: u(0) + [u(1) − u(0)] = 8; ronda 2: u(2) − u(1) = 2. Total u(2) = 10.
    assert [ronda.utilidad for ronda in r.rondas] == [8.0, 2.0]
    assert r.utilidad_total == 10.0
    p = ejecutar_politica(caso, (2,), 2, sin_fallas, "uniforme", "por_ronda")
    assert p.utilidad_total == 16.0  # u(1) + u(1)


def test_comparar_empate_y_una_politica():
    caso = Caso("e", 1, 1, 1, 1, (1.0,), (Nodo("A", (0,), UtilidadTabla((0.0, 1.0))),), Cobertura())
    fallas = ((False,),)
    resultados = ejecutar_rondas(caso, (1,), 1, fallas, POLITICAS, "por_ronda")
    comparacion, ganadora, empate = comparar(resultados)
    assert comparacion == {"uniforme": 1.0, "concentrada": 1.0}
    assert ganadora == "uniforme"
    assert empate == ["uniforme", "concentrada"]
    solo = ejecutar_rondas(caso, (1,), 1, fallas, ("concentrada",), "por_ronda")
    assert comparar(solo) == ({"concentrada": 1.0}, "concentrada", [])


def test_traza_por_politica_y_ronda():
    caso, topes, T, fallas = caso_v2()
    traza = []
    ejecutar_rondas(caso, topes, T, fallas, ("uniforme",), "acumulada", traza)
    assert len(traza) == 1 and traza[0]["politica"] == "uniforme"
    assert traza[0]["asignado"] == [5, 5, 5]
    rondas = traza[0]["rondas"]
    assert [r["ronda"] for r in rondas] == [1, 2, 3]
    assert [(r["asignado"], r["disponible"], r["sobrante"]) for r in rondas] == [(5, 5, 1), (5, 6, 0), (5, 5, 0)]
    assert rondas[0]["fallan"] == ["N09", "N10"]
    assert rondas[0]["disponibles"] == ["N01", "N02", "N03", "N04", "N05", "N06", "N07", "N08"]
    assert rondas[0]["topes"]["N05"] == 3
    assert rondas[0]["seleccion"] and rondas[0]["reparto"]
