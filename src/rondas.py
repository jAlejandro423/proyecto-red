"""Variante rondas (sección 3.5.2): T rondas con fallas, políticas y modelos.

En cada ronda, entre los nodos que no fallan y tienen tope `cap_{i,t} > 0`, la
Parte 2 selecciona `min(k, |disponibles|)` y la Parte 1 reparte `B` con la utilidad
de ronda del modelo, truncada en el tope. Todas las políticas usan la misma
matriz de fallas. Los algoritmos no hacen E/S.
"""

import random
from dataclasses import dataclass, field, replace

from src.modelo import Caso, UtilidadDesplazada, UtilidadTruncada
from src.reparto import repartir
from src.seleccion import seleccionar

POLITICAS = ("uniforme", "concentrada", "decreciente")
MODELOS = ("por_ronda", "acumulada")


def matriz_fallas_sorteada(semilla: int, q: float, T: int, N: int) -> tuple[tuple[bool, ...], ...]:
    """`falla[t][i] = rng.random() < q`, ronda por ronda y nodo por nodo, con un
    `random.Random(semilla)` nuevo: depende solo de `(semilla, q, T, N)`."""
    rng = random.Random(semilla)
    return tuple(tuple(rng.random() < q for _ in range(N)) for _ in range(T))


def matriz_fallas_fijada(fallan_por_ronda, ids) -> tuple[tuple[bool, ...], ...]:
    """`falla[t][i]` es verdadero si el `id` del nodo `i` está en la lista de la ronda
    `t`. Los `id` se comparan como texto, igual que en el resto del formato."""
    textos = [str(i) for i in ids]
    matriz = []
    for lista in fallan_por_ronda:
        fallan = {str(x) for x in lista}
        matriz.append(tuple(t in fallan for t in textos))
    return tuple(matriz)


def tope_ronda(politica: str, R: int, T: int, t: int) -> int:
    """`cap_{i,t}` de la política con `R` restante en la ronda `t` de `T`."""
    if politica == "uniforme":
        return R // (T - t + 1)
    if politica == "concentrada":
        return R
    if politica == "decreciente":
        return -(-R // 2)
    raise ValueError(f"política desconocida: {politica}")


@dataclass(frozen=True)
class Ronda:
    """Resultado de una ronda; los índices son posiciones en `caso.nodos`.

    `topes` tiene `cap_{i,t}` de los seleccionados; `asignacion` va de seleccionado a
    unidades, en orden de selección; `utilidad` es la de la ronda según el modelo;
    `acumulado` es `X_i` al terminar (solo `acumulada`) y `restante`, `R_i`.
    `utilidades` guarda la utilidad de ronda truncada de cada seleccionado, para la
    verificación de la ronda contra la DP.
    """

    ronda: int
    fallan: tuple[int, ...]
    disponibles: tuple[int, ...]
    seleccion: tuple[int, ...]
    utilidad_conjunta: float
    topes: dict[int, int]
    asignacion: dict[int, int]
    utilidad: float
    presupuesto_usado: int
    acumulado: tuple[int, ...] | None
    restante: tuple[int, ...]
    utilidades: dict = field(default_factory=dict, repr=False, compare=False)


@dataclass(frozen=True)
class ResultadoPolitica:
    politica: str
    modelo: str
    utilidad_total: float
    rondas: tuple[Ronda, ...]


def ejecutar_politica(
    caso: Caso, topes, T: int, fallas, politica: str, modelo: str, traza: list | None = None
) -> ResultadoPolitica:
    """Ejecuta las `T` rondas con una política, en O(T · (N·k·τ + N + B log k)).

    `topes[i]` es el presupuesto total `T_i` de cada nodo y `fallas` la matriz T × N.
    """
    if modelo not in MODELOS:
        raise ValueError(f"modelo de rondas desconocido: {modelo}")
    ids = [nodo.id for nodo in caso.nodos]
    restante = list(topes)
    acumulado = [0] * caso.N
    participo = [False] * caso.N
    rondas: list[Ronda] = []
    total = 0.0

    for t in range(1, T + 1):
        falla = fallas[t - 1]
        fallan = tuple(i for i in range(caso.N) if falla[i])
        cap = {i: tope_ronda(politica, restante[i], T, t) for i in range(caso.N) if not falla[i]}
        disponibles = tuple(i for i in range(caso.N) if not falla[i] and cap[i] > 0)

        traza_sel = [] if traza is not None else None
        sel = seleccionar(caso, traza_sel, candidatos=disponibles, k=caso.k)

        # Utilidad de ronda de cada seleccionado, truncada en su tope de la ronda.
        utilidades = {}
        for i in sel.indices:
            u = caso.nodos[i].utilidad
            w = u if modelo == "por_ronda" else UtilidadDesplazada(u, acumulado[i])
            utilidades[i] = UtilidadTruncada(w, cap[i])
        nodos = list(caso.nodos)
        for i, w in utilidades.items():
            nodos[i] = replace(nodos[i], utilidad=w)
        caso_ronda = replace(caso, nodos=tuple(nodos))

        traza_rep = [] if traza is not None else None
        rep = repartir(caso_ronda, sel.indices, traza_rep)
        utilidad = rep.utilidad_total
        if modelo == "acumulada":
            # u_i(0) se cuenta una sola vez, la primera vez que el nodo es seleccionado.
            for i in sel.indices:
                if not participo[i]:
                    utilidad += caso.nodos[i].utilidad.valor(0)
        for i in sel.indices:
            participo[i] = True
        for i, x in rep.asignacion.items():
            restante[i] -= x
            acumulado[i] += x
        total += utilidad

        ronda = Ronda(
            ronda=t,
            fallan=fallan,
            disponibles=disponibles,
            seleccion=sel.indices,
            utilidad_conjunta=sel.utilidad_conjunta,
            topes={i: cap[i] for i in sel.indices},
            asignacion=dict(rep.asignacion),
            utilidad=utilidad,
            presupuesto_usado=rep.presupuesto_usado,
            acumulado=tuple(acumulado) if modelo == "acumulada" else None,
            restante=tuple(restante),
            utilidades=utilidades,
        )
        rondas.append(ronda)
        if traza is not None:
            traza.append(
                {
                    "ronda": t,
                    "fallan": [ids[i] for i in fallan],
                    "disponibles": [ids[i] for i in disponibles],
                    "topes": {str(ids[i]): cap[i] for i in disponibles},
                    "seleccion": traza_sel,
                    "reparto": traza_rep,
                    "utilidad_ronda": utilidad,
                }
            )

    return ResultadoPolitica(politica, modelo, total, tuple(rondas))


def ejecutar_rondas(
    caso: Caso, topes, T: int, fallas, politicas, modelo: str, traza: list | None = None
) -> list[ResultadoPolitica]:
    """Ejecuta cada política pedida, en el orden dado, con la misma matriz de fallas."""
    resultados = []
    for politica in politicas:
        traza_pol = [] if traza is not None else None
        resultados.append(ejecutar_politica(caso, topes, T, fallas, politica, modelo, traza_pol))
        if traza is not None:
            traza.append({"politica": politica, "rondas": traza_pol})
    return resultados


def comparar(resultados) -> tuple[dict[str, float], str, list[str]]:
    """`(comparacion, ganadora, empate)`: gana la de mayor utilidad total, con
    comparación exacta; si varias empatan en el máximo, la primera en el orden
    `uniforme`, `concentrada`, `decreciente`, y `empate` lista las empatadas (vacía si
    no hay empate)."""
    comparacion = {r.politica: r.utilidad_total for r in resultados}
    ordenadas = sorted(resultados, key=lambda r: POLITICAS.index(r.politica))
    maximo = max(r.utilidad_total for r in ordenadas)
    empatadas = [r.politica for r in ordenadas if r.utilidad_total == maximo]
    return comparacion, empatadas[0], empatadas if len(empatadas) > 1 else []
