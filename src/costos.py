"""Variante costos (sección 3.5.1): voraz modificado y exacto limitado por trabajo.

Se elige `A` que maximiza la utilidad conjunta `f(A)` del caso con
`Σ_{i∈A} costo_i ≤ P`. El cupo `k` no se usa. Voraz modificado de Khuller, Moss y
Naor (1999): el mejor entre el voraz por razón y el mejor nodo individual, con
garantía ½(1 − 1/e) para funciones monótonas y submodulares (Krause y Guestrin,
2005, fuera de la cobertura). Los algoritmos no hacen E/S.
"""

import itertools
import math
from dataclasses import dataclass

from src.conjunta import Cobertura, Influencia
from src.modelo import Caso

COTA_COSTOS = 0.5 * (1 - 1 / math.e)


@dataclass(frozen=True)
class ResultadoCostos:
    """`indices` son posiciones en `caso.nodos`, en el orden en que se eligieron.

    `individual` es el mejor nodo individual que cabe (o `None`) y `f_individual`
    su `f({v})`; `ganador` es `"razon"` o `"individual"`.
    """

    indices: tuple[int, ...]
    utilidad_conjunta: float
    costo_total: float
    ganador: str
    individual: int | None
    f_individual: float
    f_razon: float


def seleccionar_con_costos(caso: Caso, costos, P, traza: list | None = None) -> ResultadoCostos:
    """Voraz modificado en O(N² · τ).

    1. Voraz por razón: mientras queden candidatos, toma el de mayor Δ(v | A) / costo_v
       (exacta, `>` estricto, empate por índice) y lo quita de los candidatos; si cabe
       en lo que queda de `P` se agrega, si no se descarta y se sigue.
    2. Mejor individual: el de mayor f({v}) con costo_v ≤ P, empate por índice.
    3. Gana el de mayor f; si empatan, el voraz por razón.
    """
    conjunta = caso.conjunta
    estado = conjunta.estado_inicial(caso)
    candidato = [True] * caso.N
    indices: list[int] = []
    f_razon = 0.0
    gastado = 0
    paso = 0

    for _ in range(caso.N):
        paso += 1
        razones: dict[str, float] = {}
        mejor, mejor_razon, mejor_ganancia = -1, 0.0, 0.0
        for i in range(caso.N):
            if not candidato[i]:
                continue
            ganancia = conjunta.ganancia(caso, estado, i)
            razon = ganancia / costos[i]
            if traza is not None:
                razones[str(caso.nodos[i].id)] = razon
            if mejor == -1 or razon > mejor_razon:
                mejor, mejor_razon, mejor_ganancia = i, razon, ganancia
        candidato[mejor] = False
        agregado = gastado + costos[mejor] <= P
        if agregado:
            indices.append(mejor)
            conjunta.agregar(caso, estado, mejor)
            gastado += costos[mejor]
            f_razon += mejor_ganancia
        if traza is not None:
            traza.append(
                {
                    "paso": paso,
                    "razones": razones,
                    "elegido": caso.nodos[mejor].id,
                    "razon": mejor_razon,
                    "costo": costos[mejor],
                    "agregado": agregado,
                    "gastado": gastado,
                    "utilidad_acumulada": f_razon,
                }
            )

    # Mejor individual: f({v}) es la ganancia desde el estado vacío.
    vacio = conjunta.estado_inicial(caso)
    individual, f_individual = None, 0.0
    for i in range(caso.N):
        if costos[i] > P:
            continue
        f = conjunta.ganancia(caso, vacio, i)
        if individual is None or f > f_individual:
            individual, f_individual = i, f

    if individual is not None and f_individual > f_razon:
        ganador, seleccion, f, costo = "individual", (individual,), f_individual, costos[individual]
    else:
        ganador, seleccion, f, costo = "razon", tuple(indices), f_razon, gastado

    if traza is not None:
        traza.append(
            {
                "mejor_individual": None if individual is None else caso.nodos[individual].id,
                "f_individual": f_individual,
                "f_razon": f_razon,
                "ganador": ganador,
            }
        )
    return ResultadoCostos(seleccion, f, costo, ganador, individual, f_individual, f_razon)


def _tamano_conjunta(caso: Caso) -> int:
    """`m` de la sección 3.5.1: Σ|cubre_i| en cobertura; entradas de adyacencia en influencia."""
    if isinstance(caso.conjunta, Influencia):
        return sum(len(lista) for lista in caso.conjunta.vecinos)
    if isinstance(caso.conjunta, Cobertura):
        return sum(len(nodo.cubre) for nodo in caso.nodos)
    return caso.N


def trabajo_exacto_costos(caso: Caso) -> int:
    """Trabajo estimado de la fuerza bruta: `ops = 2^N · (N + m)`."""
    return 2**caso.N * (caso.N + _tamano_conjunta(caso))


def seleccion_optima_costos(caso: Caso, costos, P) -> tuple[float, tuple[int, ...]]:
    """`(f_optimo, A*)` probando los 2^N subconjuntos y descartando los que superan `P`.

    Si varios empatan, queda el primero en orden de tamaño y luego lexicográfico.
    """
    mejor, mejor_conjunto = 0.0, ()
    for r in range(caso.N + 1):
        for subconjunto in itertools.combinations(range(caso.N), r):
            if sum(costos[i] for i in subconjunto) > P:
                continue
            f = caso.conjunta.valor(caso, subconjunto)
            if f > mejor:
                mejor, mejor_conjunto = f, subconjunto
    return mejor, mejor_conjunto
