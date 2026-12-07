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
    están en su tope. La suma de los vecinos se recorre para cada candidato, así que
    cada unidad cuesta O(k + |E_A|), O(B · (k + |E_A|)) en total.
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

    _regla_1_competencia(caso, A, N_A, vecinos, gamma, topes, x, traza)
    return ResultadoCompetencia(x, valor_competencia(caso, A, vecinos, gamma, x), usado, B - usado)


def _regla_1_competencia(caso: Caso, A, N_A, vecinos, gamma: float, topes, x, traza: list | None) -> None:
    """Regla 1 de la sustentación individual: pasar una unidad de un nodo a un vecino.

    Se prueban todos los pares `(i, j)` con `x_i > 0`, `j ∈ N_A(i)` y `j` bajo su
    tope; se aplica el que más sube `V` (`>` estricto, empate por el orden de `A`) y
    se repite hasta que ningún paso de una unidad mejora. Modifica `x` en su lugar.
    """
    posicion = {j: p for p, j in enumerate(A)}
    actual = valor_competencia(caso, A, vecinos, gamma, x)
    while True:
        mejor, mejor_V, evaluados = None, actual, 0
        for i in A:
            if x[i] == 0:
                continue
            for j in sorted(N_A[i], key=posicion.__getitem__):
                if not _cabe(topes, j, x[j]):
                    continue
                x[i] -= 1
                x[j] += 1
                V = valor_competencia(caso, A, vecinos, gamma, x)
                x[i] += 1
                x[j] -= 1
                evaluados += 1
                if V > mejor_V:
                    mejor, mejor_V = (i, j), V
        if traza is not None:
            traza.append(
                {
                    "regla_1": "pasar una unidad a un vecino",
                    "V_antes": actual,
                    "evaluados": evaluados,
                    "movimiento": None
                    if mejor is None
                    else {"de": caso.nodos[mejor[0]].id, "a": caso.nodos[mejor[1]].id, "V": mejor_V},
                }
            )
        if mejor is None:
            return
        i, j = mejor
        x[i] -= 1
        x[j] += 1
        actual = mejor_V


@dataclass(frozen=True)
class Movimiento:
    """Un movimiento de H2: `agregar` `m` unidades libres a `a` (`de = None`) o
    `transferir` `m` unidades de `de` a `a`; `V` es el valor resultante."""

    tipo: str
    de: int | None
    a: int
    m: int
    V: float


@dataclass(frozen=True)
class ResultadoBusqueda:
    asignacion: dict[int, int]
    utilidad_total: float
    presupuesto_usado: int
    presupuesto_sin_usar: int
    iteraciones: int
    movimientos: tuple[Movimiento, ...]


def busqueda_local(caso: Caso, A, vecinos, gamma: float, topes, x0, traza: list | None = None) -> ResultadoBusqueda:
    """Heurística H2 (sección 3.5.4): búsqueda local desde el reparto `x0` de H1.

    En cada iteración evalúa, con `L = B − Σ x_j` libres y `T_j` el tope (`B` si no
    hay):
    - agregar `m = 1, …, min(L, T_j − x_j)` a `j`, con `j` en el orden de `A`;
    - transferir `m = 1, …, min(x_i, T_j − x_j)` de `i` a `j ≠ i`, `i` y luego `j`
      en el orden de `A`;
    y aplica el de mayor `V` si es estrictamente mayor que el actual (empate: el
    primero evaluado). Cada evaluación cuesta O(k + |E_A|); por iteración,
    O(k · B · (k + |E_A|)). No modifica `x0`. Sin garantía: es una heurística.
    """
    A = list(A)
    B = caso.B
    x = {j: x0[j] for j in A}
    V = valor_competencia(caso, A, vecinos, gamma, x)
    ids = {j: caso.nodos[j].id for j in A}
    movimientos: list[Movimiento] = []

    def tope(j):
        return B if topes[j] is None else topes[j]

    while True:
        libre = B - sum(x.values())
        mejor, mejor_V, evaluados = None, V, 0
        for j in A:
            for m in range(1, min(libre, tope(j) - x[j]) + 1):
                x[j] += m
                v = valor_competencia(caso, A, vecinos, gamma, x)
                x[j] -= m
                evaluados += 1
                if v > mejor_V:
                    mejor, mejor_V = ("agregar", None, j, m), v
        for i in A:
            for j in A:
                if i == j:
                    continue
                for m in range(1, min(x[i], tope(j) - x[j]) + 1):
                    x[i] -= m
                    x[j] += m
                    v = valor_competencia(caso, A, vecinos, gamma, x)
                    x[i] += m
                    x[j] -= m
                    evaluados += 1
                    if v > mejor_V:
                        mejor, mejor_V = ("transferir", i, j, m), v

        movimiento = None
        if mejor is not None:
            tipo, de, a, m = mejor
            if de is not None:
                x[de] -= m
            x[a] += m
            V = mejor_V
            movimientos.append(Movimiento(tipo, de, a, m, V))
            movimiento = {"tipo": tipo, "de": None if de is None else ids[de], "a": ids[a], "m": m}
        if traza is not None:
            traza.append({"iteracion": len(movimientos) + (mejor is None), "movimiento": movimiento, "V": V, "evaluados": evaluados})
        if mejor is None:
            break

    usado = sum(x.values())
    return ResultadoBusqueda(x, V, usado, B - usado, len(movimientos), tuple(movimientos))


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
