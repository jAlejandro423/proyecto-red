"""Parte 2: voraz submodular (+ traza opcional)."""

from dataclasses import dataclass

from src.modelo import Caso


@dataclass(frozen=True)
class ResultadoSeleccion:
    """`indices` son posiciones en `caso.nodos`, en el orden en que se eligieron."""

    indices: tuple[int, ...]
    utilidad_conjunta: float


def seleccionar(
    caso: Caso,
    traza: list | None = None,
    resumen: bool = False,
    candidatos=None,
    k: int | None = None,
) -> ResultadoSeleccion:
    """Elige `k` nodos con el voraz directo, en O(N · k · τ).

    La utilidad conjunta es la estrategia `caso.conjunta` (cobertura o
    influencia); τ es el costo de una ganancia marginal. Si se pasa `traza`,
    añade un registro por paso; con `resumen` omite las ganancias de los
    candidatos.

    Por defecto los candidatos son todos los nodos y el cupo es `caso.k`. Las
    rondas (sección 3.5.2) pasan solo los disponibles y su cupo; los candidatos se
    recorren en el orden de `nodos`, así que los empates se resuelven igual. El
    cupo nunca supera la cantidad de candidatos.
    """
    conjunta = caso.conjunta
    estado = conjunta.estado_inicial(caso)
    orden = range(caso.N) if candidatos is None else sorted(set(candidatos))
    cupo = min(caso.k if k is None else k, len(orden))
    seleccionado = [False] * caso.N
    indices: list[int] = []
    utilidad = 0.0

    for paso in range(1, cupo + 1):
        ganancias: dict[str, float] = {}
        mejor = -1
        mejor_ganancia = 0.0

        for i in orden:
            nodo = caso.nodos[i]
            if seleccionado[i]:
                continue
            ganancia = conjunta.ganancia(caso, estado, i)
            if traza is not None and not resumen:
                ganancias[str(nodo.id)] = ganancia
            # Comparación exacta y estricta: si empatan, se queda el primero de la lista.
            if mejor == -1 or ganancia > mejor_ganancia:
                mejor, mejor_ganancia = i, ganancia

        seleccionado[mejor] = True
        indices.append(mejor)
        conjunta.agregar(caso, estado, mejor)
        utilidad += mejor_ganancia

        if traza is not None:
            registro = {"paso": paso}
            if not resumen:
                registro["ganancias"] = ganancias
            registro["elegido"] = caso.nodos[mejor].id
            registro["ganancia"] = mejor_ganancia
            registro["utilidad_acumulada"] = utilidad
            traza.append(registro)

    return ResultadoSeleccion(tuple(indices), utilidad)
