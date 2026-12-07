"""Variante rondas (sección 3.5.2): T rondas con fallas, políticas y modelos.

`B` es el presupuesto **total** de las `T` rondas. La política reparte `B` entre las
rondas (`a_t`); lo que una ronda no gasta pasa a la siguiente. En cada ronda, entre
los nodos que no fallan y aún tienen presupuesto (`R_i > 0`), la Parte 2 selecciona
`min(k, |candidatos|)` y la Parte 1 reparte el disponible de la ronda con la utilidad
de ronda del modelo, truncada en `R_i`. Todas las políticas usan la misma matriz de
fallas. Los algoritmos no hacen E/S.
"""

import random
from dataclasses import dataclass, field, replace

from src.modelo import Caso, UtilidadDesplazada, UtilidadTruncada
from src.reparto import repartir
from src.seleccion import seleccionar

POLITICAS = ("uniforme", "concentrada")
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


def asignados(politica: str, B: int, T: int) -> list[int]:
    """`a_1, ..., a_T`: lo que la política asigna a cada ronda; suman exactamente `B`.

    - `uniforme`: `a_t = ⌊B / T⌋`;
    - `concentrada`: `a_t = ⌊B · (T − t + 1) / S⌋`, con `S = T(T + 1)/2`;

    y en las dos la última ronda recibe `B − Σ_{t<T} a_t`.
    """
    if politica == "uniforme":
        a = [B // T] * T
    elif politica == "concentrada":
        S = T * (T + 1) // 2
        a = [B * (T - t + 1) // S for t in range(1, T + 1)]
    else:
        raise ValueError(f"política desconocida: {politica}")
    a[-1] = B - sum(a[:-1])
    return a


@dataclass(frozen=True)
class Ronda:
    """Resultado de una ronda; los índices son posiciones en `caso.nodos`.

    `asignado` es `a_t`, `disponible` es `a_t` más el sobrante de la ronda anterior y
    `sobrante`, lo que queda sin gastar al terminar. `topes` tiene `R_i` al empezar la
    ronda para los seleccionados; `asignacion` va de seleccionado a
    unidades, en orden de selección; `utilidad` es la de la ronda según el modelo;
    `acumulado` es `X_i` al terminar (solo `acumulada`) y `restante`, `R_i`.
    `utilidades` guarda la utilidad de ronda truncada de cada seleccionado, para la
    verificación de la ronda contra la DP.
    """

    ronda: int
    asignado: int
    disponible: int
    fallan: tuple[int, ...]
    disponibles: tuple[int, ...]
    seleccion: tuple[int, ...]
    utilidad_conjunta: float
    topes: dict[int, int]
    asignacion: dict[int, int]
    utilidad: float
    presupuesto_usado: int
    sobrante: int
    acumulado: tuple[int, ...] | None
    restante: tuple[int, ...]
    utilidades: dict = field(default_factory=dict, repr=False, compare=False)


@dataclass(frozen=True)
class ResultadoPolitica:
    politica: str
    modelo: str
    asignado: tuple[int, ...]
    utilidad_total: float
    presupuesto_sin_usar: int
    rondas: tuple[Ronda, ...]


def _utilidad_conjunta(caso: Caso, conjunto) -> float:
    """`f(S)` de la estrategia `caso.conjunta`, sumando las ganancias en el orden de `S`."""
    conjunta = caso.conjunta
    estado = conjunta.estado_inicial(caso)
    total = 0.0
    for i in conjunto:
        total += conjunta.ganancia(caso, estado, i)
        conjunta.agregar(caso, estado, i)
    return total


def _utilidad_de_ronda(caso, conjunto, modelo, acumulado, participo, topes_ronda, disponible, traza_rep=None):
    """Reparte el disponible de la ronda entre `conjunto` (Parte 1, utilidad de ronda
    del modelo truncada en `R_i`) y devuelve `(utilidad de la ronda, reparto, utilidades)`."""
    utilidades = {}
    for i in conjunto:
        u = caso.nodos[i].utilidad
        w = u if modelo == "por_ronda" else UtilidadDesplazada(u, acumulado[i])
        utilidades[i] = UtilidadTruncada(w, topes_ronda[i])
    nodos = list(caso.nodos)
    for i, w in utilidades.items():
        nodos[i] = replace(nodos[i], utilidad=w)
    caso_ronda = replace(caso, nodos=tuple(nodos), B=disponible)
    rep = repartir(caso_ronda, conjunto, traza_rep)
    utilidad = rep.utilidad_total
    if modelo == "acumulada":
        # u_i(0) se cuenta una sola vez, la primera vez que el nodo es seleccionado.
        for i in conjunto:
            if not participo[i]:
                utilidad += caso.nodos[i].utilidad.valor(0)
    return utilidad, rep, utilidades


def _regla_1_rondas(caso: Caso, seleccion, disponibles, evaluar, traza: list | None = None) -> tuple[int, ...]:
    """Regla 1 de la sustentación individual: en el subconjunto de la ronda se prueba
    sacar un nodo que no falló y meter otro que no falló; si la utilidad de la ronda
    sube, se acepta.

    `disponibles` ya excluye a los que fallan. Se prueban todos los cambios (sale en el
    orden de la selección, entra en el orden de `nodos`), se aplica el que más sube la
    utilidad (`>` estricto, así que el empate lo gana el primero) y se repite hasta que
    ningún cambio mejora. El que entra ocupa la posición del que sale.
    """
    actual = list(seleccion)
    valor = evaluar(actual)[0]
    while True:
        dentro = set(actual)
        mejor, mejor_valor, evaluados = None, valor, 0
        for pos, sale in enumerate(actual):
            for entra in disponibles:
                if entra in dentro:
                    continue
                candidato = actual[:pos] + [entra] + actual[pos + 1 :]
                v = evaluar(candidato)[0]
                evaluados += 1
                if v > mejor_valor:
                    mejor, mejor_valor = (pos, sale, entra), v
        if traza is not None:
            traza.append(
                {
                    "utilidad_antes": valor,
                    "evaluados": evaluados,
                    "cambio": None
                    if mejor is None
                    else {"sale": caso.nodos[mejor[1]].id, "entra": caso.nodos[mejor[2]].id, "utilidad": mejor_valor},
                }
            )
        if mejor is None:
            return tuple(actual)
        actual[mejor[0]] = mejor[2]
        valor = mejor_valor


def ejecutar_politica(
    caso: Caso, topes, T: int, fallas, politica: str, modelo: str, traza: list | None = None
) -> ResultadoPolitica:
    """Ejecuta las `T` rondas con una política, en O(T · (N + N·k·τ) + B log k).

    `caso.B` es el presupuesto total de las `T` rondas, `topes[i]` el presupuesto
    total `T_i` de cada nodo y `fallas` la matriz T × N.
    """
    if modelo not in MODELOS:
        raise ValueError(f"modelo de rondas desconocido: {modelo}")
    asignado = asignados(politica, caso.B, T)
    ids = [nodo.id for nodo in caso.nodos]
    restante = list(topes)
    acumulado = [0] * caso.N
    participo = [False] * caso.N
    rondas: list[Ronda] = []
    total = 0.0
    sobrante = 0

    for t in range(1, T + 1):
        disponible = asignado[t - 1] + sobrante
        falla = fallas[t - 1]
        fallan = tuple(i for i in range(caso.N) if falla[i])
        disponibles = tuple(i for i in range(caso.N) if not falla[i] and restante[i] > 0)
        topes_ronda = {i: restante[i] for i in disponibles}

        traza_sel = [] if traza is not None else None
        sel = seleccionar(caso, traza_sel, candidatos=disponibles, k=caso.k)

        def evaluar(conjunto, traza_rep=None):
            return _utilidad_de_ronda(caso, conjunto, modelo, acumulado, participo, topes_ronda, disponible, traza_rep)

        traza_regla = [] if traza is not None else None
        seleccion = _regla_1_rondas(caso, sel.indices, disponibles, evaluar, traza_regla)
        utilidad_conjunta = _utilidad_conjunta(caso, seleccion)

        traza_rep = [] if traza is not None else None
        utilidad, rep, utilidades = evaluar(seleccion, traza_rep)
        for i in seleccion:
            participo[i] = True
        for i, x in rep.asignacion.items():
            restante[i] -= x
            acumulado[i] += x
        sobrante = disponible - rep.presupuesto_usado
        total += utilidad

        ronda = Ronda(
            ronda=t,
            asignado=asignado[t - 1],
            disponible=disponible,
            fallan=fallan,
            disponibles=disponibles,
            seleccion=seleccion,
            utilidad_conjunta=utilidad_conjunta,
            topes={i: topes_ronda[i] for i in seleccion},
            asignacion=dict(rep.asignacion),
            utilidad=utilidad,
            presupuesto_usado=rep.presupuesto_usado,
            sobrante=sobrante,
            acumulado=tuple(acumulado) if modelo == "acumulada" else None,
            restante=tuple(restante),
            utilidades=utilidades,
        )
        rondas.append(ronda)
        if traza is not None:
            traza.append(
                {
                    "ronda": t,
                    "asignado": asignado[t - 1],
                    "disponible": disponible,
                    "sobrante": sobrante,
                    "fallan": [ids[i] for i in fallan],
                    "disponibles": [ids[i] for i in disponibles],
                    "topes": {str(ids[i]): topes_ronda[i] for i in disponibles},
                    "seleccion": traza_sel,
                    "regla_1": traza_regla,
                    "reparto": traza_rep,
                    "utilidad_ronda": utilidad,
                }
            )

    return ResultadoPolitica(politica, modelo, tuple(asignado), total, sobrante, tuple(rondas))


def ejecutar_rondas(
    caso: Caso, topes, T: int, fallas, politicas, modelo: str, traza: list | None = None
) -> list[ResultadoPolitica]:
    """Ejecuta cada política pedida, en el orden dado, con la misma matriz de fallas."""
    resultados = []
    for politica in politicas:
        traza_pol = [] if traza is not None else None
        resultados.append(ejecutar_politica(caso, topes, T, fallas, politica, modelo, traza_pol))
        if traza is not None:
            asignado = asignados(politica, caso.B, T)
            traza.append({"politica": politica, "asignado": asignado, "rondas": traza_pol})
    return resultados


def comparar(resultados) -> tuple[dict[str, float], str, list[str]]:
    """`(comparacion, ganadora, empate)`: gana la de mayor utilidad total, con
    comparación exacta; si varias empatan en el máximo, la primera en el orden
    `uniforme`, `concentrada`, y `empate` lista las empatadas (vacía si
    no hay empate)."""
    comparacion = {r.politica: r.utilidad_total for r in resultados}
    ordenadas = sorted(resultados, key=lambda r: POLITICAS.index(r.politica))
    maximo = max(r.utilidad_total for r in ordenadas)
    empatadas = [r.politica for r in ordenadas if r.utilidad_total == maximo]
    return comparacion, empatadas[0], empatadas if len(empatadas) > 1 else []
