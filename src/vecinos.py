"""Variante nodos relacionados (secciones 3.5.3 y 3.5.4): aditivo y competencia.

El grafo de relación no tiene dirección. `A` es el conjunto de participantes: los
seleccionados por la Parte 2 o todos los nodos (`A = V`). Solo cuentan las aristas
entre participantes: `N_A(i) = N(i) ∩ A` y `d_A(i) = |N_A(i)|`. Ningún nodo recibe
más que su tope. Los algoritmos no hacen E/S.
"""

import math
from dataclasses import dataclass, replace

from src.exactos import reparto_optimo
from src.modelo import H_POR_DEFECTO, Caso, UtilidadAgrupada
from src.reparto import ResultadoReparto, repartir


def vecindad(N: int, aristas) -> tuple[frozenset, ...]:
    """`N(i)` de cada posición: aristas sin dirección, sin lazos y sin repetidas."""
    vecinos = [set() for _ in range(N)]
    for a, b in aristas:
        if a != b:
            vecinos[a].add(b)
            vecinos[b].add(a)
    return tuple(frozenset(v) for v in vecinos)


def grados(vecinos, A) -> dict[int, int]:
    """`d_A(i) = |N(i) ∩ A|` para cada `i ∈ A`, en el orden de `A`."""
    participantes = set(A)
    return {i: len(vecinos[i] & participantes) for i in A}


def aristas_entre(vecinos, A) -> int:
    """`|E_A|`: aristas con los dos extremos en `A`."""
    return sum(grados(vecinos, A).values()) // 2


# ---------- vecinos_aditivo (sección 3.5.3) ----------


@dataclass(frozen=True)
class ResultadoAditivo:
    """`reparto` es el de la Parte 1 sobre `U_j`; `caso_agrupado` tiene las `U_j` de
    los participantes en lugar de sus utilidades, para la DP de verificación."""

    reparto: ResultadoReparto
    grados: dict[int, int]
    caso_agrupado: Caso


def repartir_aditivo(caso: Caso, A, vecinos, gamma: float, h, topes, traza: list | None = None) -> ResultadoAditivo:
    """Reparte `B` entre `A` con `U_j(x) = u_j(min(x, T_j)) + γ · d_A(j) · h(min(x, T_j))`.

    `h = None` usa `ln(1 + x)`. `U_j` es creciente y cóncava, así que el voraz de la
    Parte 1 es óptimo y conserva `O(N + B log k)`.
    """
    h = H_POR_DEFECTO if h is None else h
    d = grados(vecinos, A)
    nodos = list(caso.nodos)
    for j in A:
        nodos[j] = replace(nodos[j], utilidad=UtilidadAgrupada(caso.nodos[j].utilidad, h, gamma * d[j], topes[j]))
    agrupado = replace(caso, nodos=tuple(nodos))
    return ResultadoAditivo(repartir(agrupado, list(A), traza), d, agrupado)


def trabajo_dp_aditivo(k: int, B: int) -> int:
    """Trabajo estimado de la DP de verificación: `ops = k · B²`."""
    return k * B * B


def reparto_optimo_aditivo(caso_agrupado: Caso, A) -> float:
    """Óptimo del reparto agrupado por la DP de la Parte 1."""
    return reparto_optimo(caso_agrupado, list(A))


# ---------- vecinos_competencia (sección 3.5.4) ----------


@dataclass(frozen=True)
class ResultadoCompetencia:
    asignacion: dict[int, int]
    utilidad_total: float
    presupuesto_usado: int
    presupuesto_sin_usar: int


def _factor(gamma: float, S: int, B: int) -> float:
    return 1.0 if B == 0 else 1 - gamma * S / B


def valor_competencia(caso: Caso, A, vecinos, gamma: float, x) -> float:
    """`V(x) = Σ_{i∈A} u_i(x_i) · (1 − γ · S_i / B)` con `S_i = Σ_{j∈N_A(i)} x_j`."""
    participantes = set(A)
    total = 0.0
    for i in A:
        S = sum(x[j] for j in vecinos[i] if j in participantes)
        total += caso.nodos[i].utilidad.valor(x[i]) * _factor(gamma, S, caso.B)
    return total


def _cabe(topes, j: int, x: int) -> bool:
    return topes[j] is None or x < topes[j]


def repartir_competencia(caso: Caso, A, vecinos, gamma: float, topes, traza: list | None = None) -> ResultadoCompetencia:
    """Heurística H1: unidad a unidad, al de mayor ganancia exacta de `V`.

    `Δ_j = g_j(x_j) · (1 − γ S_j / B) − (γ / B) · Σ_{i∈N_A(j)} u_i(x_i)`, con `>`
    estricto y empate por el orden de `A`; se detiene cuando ningún `Δ_j > 0` o todos
    están en su tope. Cada unidad cuesta O(k + d_max), O(B · (k + d_max)) en total.
    Sin garantía de aproximación: es una heurística.
    """
    A = list(A)
    participantes = set(A)
    N_A = {j: [i for i in vecinos[j] if i in participantes] for j in A}
    B = caso.B
    x = {j: 0 for j in A}
    S = {j: 0 for j in A}
    uval = {j: caso.nodos[j].utilidad.valor(0) for j in A}
    total = valor_competencia(caso, A, vecinos, gamma, x)
    usado = 0

    while usado < B:
        ganancias = {}
        mejor, mejor_delta = None, 0.0
        for j in A:
            if not _cabe(topes, j, x[j]):
                continue
            g = caso.nodos[j].utilidad.ganancia(x[j])
            delta = g * _factor(gamma, S[j], B) - (gamma / B) * sum(uval[i] for i in N_A[j])
            ganancias[str(caso.nodos[j].id)] = delta
            if mejor is None or delta > mejor_delta:
                mejor, mejor_delta = j, delta
        if mejor is None or mejor_delta <= 0:
            break
        x[mejor] += 1
        uval[mejor] = caso.nodos[mejor].utilidad.valor(x[mejor])
        for i in N_A[mejor]:
            S[i] += 1
        usado += 1
        total += mejor_delta
        if traza is not None:
            traza.append(
                {
                    "unidad": usado,
                    "ganancias": ganancias,
                    "asignada_a": caso.nodos[mejor].id,
                    "ganancia": mejor_delta,
                    "utilidad_acumulada": total,
                }
            )

    return ResultadoCompetencia(x, valor_competencia(caso, A, vecinos, gamma, x), usado, B - usado)


def trabajo_enumeracion(B: int, k: int, aristas: int) -> int:
    """Trabajo estimado de la enumeración exacta: `ops = C(B + k, k) · (k + |E_A|)`."""
    return math.comb(B + k, k) * (k + aristas)


def reparto_optimo_competencia(caso: Caso, A, vecinos, gamma: float, topes) -> tuple[float, dict[int, int]]:
    """`(V*, x*)` enumerando todo `x` con `Σ x ≤ B` y `x_i ≤ T_i`.

    La enumeración recorre los nodos en el orden de `A` y a cada uno le da de 0 unidades
    hacia arriba; con `>` estricto, entre empatados queda el primero que se encuentra.
    """
    A = list(A)
    x = {j: 0 for j in A}
    mejor = [None, None]

    def recorrer(pos: int, restante: int) -> None:
        if pos == len(A):
            v = valor_competencia(caso, A, vecinos, gamma, x)
            if mejor[0] is None or v > mejor[0]:
                mejor[0], mejor[1] = v, dict(x)
            return
        j = A[pos]
        limite = restante if topes[j] is None else min(restante, topes[j])
        for unidades in range(limite + 1):
            x[j] = unidades
            recorrer(pos + 1, restante - unidades)
        x[j] = 0

    recorrer(0, caso.B)
    return mejor[0], mejor[1]
