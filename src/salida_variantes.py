"""Resultados de las variantes (secciones 3.7, 4.5, 4.6 y 4.7).

Arma `resultado.json`, `traza.json`, el bloque de consola y las filas de `resumen.csv`
de una variante, venga del camino A o del B: los dos llegan con sus datos ya armados
(`DatosCostos`, `DatosRondas` o `DatosVecinos`). Mide los tiempos como la solución
base (mediana de `repeticiones` ejecuciones sin traza y una ejecución más con traza) y
ejecuta los exactos de referencia si se piden y su trabajo estimado cabe en el
límite. No escribe archivos: eso lo hace `main.py` con `src/salida.py`.
"""

import statistics
import time
import unicodedata
from dataclasses import dataclass, field, replace

from src.costos import COTA_COSTOS, seleccionar_con_costos, seleccion_optima_costos, trabajo_exacto_costos
from src.exactos import (
    COTA_SELECCION,
    LIMITE_DP,
    cabe_fuerza_bruta,
    razon_seleccion,
    reparto_optimo,
    seleccion_optima,
    voraz_coincide,
)
from src.reparto import repartir
from src.rondas import comparar, ejecutar_politica
from src.salida import redondear
from src.seleccion import seleccionar
from src.variantes import DatosCostos, DatosRondas, DatosVecinos, ejecutar
from src.vecinos import (
    aristas_entre,
    busqueda_local,
    repartir_aditivo,
    repartir_competencia,
    reparto_optimo_aditivo,
    reparto_optimo_competencia,
    trabajo_dp_aditivo,
    trabajo_enumeracion,
    vecindad,
)

COLUMNAS_VARIANTES = (
    "caso",
    "variante",
    "estado",
    "N",
    "k",
    "B",
    "universo",
    "f_S",
    "utilidad_total",
    "presupuesto_usado",
    "t_seleccion_ms",
    "t_reparto_ms",
    "t_total_ms",
    "razon_seleccion",
    "razon_reparto",
)

# Sección 3.7. `rondas` agrega `total`; `costos` sin `B` y `vecinos_*` con `A = V`
# ponen en null la parte que no existe.
GARANTIAS = {
    "base": {"seleccion": "1-1/e", "reparto": "optimo"},
    "costos": {"seleccion": "1/2(1-1/e)", "reparto": "optimo"},
    "rondas": {"seleccion": "1-1/e", "reparto": "optimo", "total": "heuristica"},
    "vecinos_aditivo": {"seleccion": "1-1/e", "reparto": "optimo"},
    "vecinos_competencia": {"seleccion": "1-1/e", "reparto": "heuristica"},
}

MOTIVO_FUERZA_BRUTA = "C(N, k) supera 10^6 subconjuntos"
MOTIVO_DP = "k·B² supera 10^7"
NOTA_A_IGUAL_V = "A = V: participan todos los nodos"


@dataclass(frozen=True)
class Contexto:
    """Lo que la variante necesita saber de su caso y de la línea de comandos.

    `encabezado` son las primeras claves de `resultado.json` (`caso`, `estado`,
    `formato`, `variante` y, en el camino B, `subcaso`); `etiqueta`, el nombre del
    bloque de consola; `verificar`, si se ejecutan los exactos de referencia.
    """

    etiqueta: str
    encabezado: dict
    parametros: dict
    verificar: bool
    limite: int
    repeticiones: int
    traza: str
    avisos: tuple = ()
    nombre_presupuesto: str = "P"


@dataclass
class Salida:
    resultado: dict
    traza: dict | None
    consola: list[str]
    filas: list[dict] = field(default_factory=list)


# ---------- utilidades comunes ----------


def _razon(valor: float, optimo: float) -> float:
    return 1.0 if optimo == 0 else valor / optimo


def _omitida(ops: int, limite: int) -> dict:
    return {"omitida": True, "motivo": f"trabajo estimado {ops} supera --limite-trabajo = {limite}"}


def _mediana(muestras: list[dict]) -> dict:
    """Mediana en ms, clave por clave, de los tiempos (en s) de cada repetición."""
    claves = muestras[0].keys()
    return {clave: round(statistics.median(m[clave] for m in muestras) * 1000, 6) for clave in claves}


def _medir(correr, datos, repeticiones: int):
    """Ejecuta `correr(datos)` sin traza `repeticiones` veces; devuelve el último
    resultado (todos son iguales: los algoritmos son deterministas) y las medianas."""
    muestras, resultado = [], None
    for _ in range(repeticiones):
        resultado, tiempos = correr(datos)
        muestras.append(tiempos)
    return resultado, _mediana(muestras)


def _traza(datos, modo: str) -> dict | None:
    if modo == "ninguna":
        return None
    etapas: list = []
    ejecutar(datos, etapas)
    return {etapa["etapa"]: etapa["pasos"] for etapa in etapas}


def _ids(caso, indices) -> list:
    return [caso.nodos[i].id for i in indices]


def _por_id(caso, valores: dict) -> dict:
    return {str(caso.nodos[i].id): v for i, v in valores.items()}


def garantia(variante: str, hay_seleccion: bool = True, hay_reparto: bool = True) -> dict:
    g = dict(GARANTIAS[variante])
    if not hay_seleccion:
        g["seleccion"] = None
    if not hay_reparto:
        g["reparto"] = None
    return g


def _respeta_topes(asignacion: dict, topes) -> bool:
    return all(topes[i] is None or x <= topes[i] for i, x in asignacion.items())


def _topes_de_utilidad(caso) -> list:
    return [getattr(nodo.utilidad, "tope", None) for nodo in caso.nodos]


# ---------- costos (secciones 3.5.1 y 4.5) ----------


def _correr_costos(d: DatosCostos):
    inicio = time.perf_counter()
    seleccion = seleccionar_con_costos(d.caso, d.costos, d.P)
    intermedio = time.perf_counter()
    tiempos = {"seleccion": intermedio - inicio}
    reparto = None
    if d.con_reparto:
        reparto = repartir(d.caso, seleccion.indices)
        tiempos["reparto"] = time.perf_counter() - intermedio
    tiempos["total"] = time.perf_counter() - inicio
    return (seleccion, reparto), tiempos


def _resolver_costos(d: DatosCostos, ctx: Contexto, tiempos_extra: dict):
    caso = d.caso
    (sel, rep), tiempos = _medir(_correr_costos, d, ctx.repeticiones)
    seleccion = {
        "nodos": _ids(caso, sel.indices),
        "utilidad_conjunta": sel.utilidad_conjunta,
        "costo_total": sel.costo_total,
        "ganador": sel.ganador,
    }
    reparto = None
    topes = _topes_de_utilidad(caso)
    restricciones = {
        "costo_menor_igual_presupuesto": sel.costo_total <= d.P,
        "seleccion_sin_repetidos": len(set(sel.indices)) == len(sel.indices),
    }
    if rep is not None:
        reparto = {
            "asignacion": _por_id(caso, rep.asignacion),
            "utilidad_total": rep.utilidad_total,
            "presupuesto_usado": rep.presupuesto_usado,
            "presupuesto_sin_usar": rep.presupuesto_sin_usar,
        }
        restricciones.update(
            {
                "suma_asignacion_menor_igual_B": sum(rep.asignacion.values()) <= caso.B,
                "asignacion_solo_a_seleccionados": set(rep.asignacion) <= set(sel.indices),
                "asignaciones_no_negativas": all(x >= 0 for x in rep.asignacion.values()),
            }
        )
    restricciones["asignacion_respeta_topes"] = rep is None or _respeta_topes(rep.asignacion, topes)

    verificacion, razones = None, {}
    if ctx.verificar:
        verificacion = {}
        ops = trabajo_exacto_costos(caso)
        if ops <= ctx.limite:
            f_optimo, _ = seleccion_optima_costos(caso, d.costos, d.P)
            razon = razon_seleccion(sel.utilidad_conjunta, f_optimo)
            verificacion["parte2"] = {
                "f_optimo": f_optimo,
                "razon": razon,
                "cumple_cota_mitad_1_menos_1_e": razon >= COTA_COSTOS,
            }
            razones["razon_seleccion"] = razon
        else:
            verificacion["parte2"] = _omitida(ops, ctx.limite)
        if rep is not None:
            verificacion["parte1"], razones["razon_reparto"] = _verificar_dp(
                caso, sel.indices, rep.utilidad_total, ctx.limite
            )

    resultado = {
        "parametros": ctx.parametros,
        "seleccion": seleccion,
        "reparto": reparto,
        "verificacion_restricciones": restricciones,
        "verificacion_optimo": verificacion,
        "garantia": garantia("costos", hay_reparto=rep is not None),
        "tiempos_ms": tiempos,
    }
    consola = [
        f"  Seleccion: {_lista_ids(seleccion['nodos'])}   costo {_numero(sel.costo_total)} / "
        f"{ctx.nombre_presupuesto} {_numero(d.P)}   f = {_real(sel.utilidad_conjunta)}"
    ]
    if verificacion is not None:
        consola.append(_linea_parte2(verificacion["parte2"], "1/2(1-1/e)", "cumple_cota_mitad_1_menos_1_e"))
    if reparto is not None:
        consola.append(f"  Reparto: {_lista_asignacion(reparto['asignacion'])}   utilidad = {_real(rep.utilidad_total)}")
        if verificacion is not None:
            consola.append(_linea_dp(verificacion["parte1"]))
    fila = _fila_base(resultado, sel.utilidad_conjunta, rep, tiempos, razones)
    return resultado, consola, [fila]


def _verificar_dp(caso, indices, utilidad: float, limite: int):
    """DP de la Parte 1 sobre `indices`, limitada por `ops = k · B²`."""
    ops = trabajo_dp_aditivo(len(indices), caso.B)
    if ops > limite:
        return _omitida(ops, limite), None
    optimo = reparto_optimo(caso, list(indices))
    return {"utilidad_optima": optimo, "voraz_es_optimo": voraz_coincide(utilidad, optimo)}, _razon(utilidad, optimo)


# ---------- rondas (secciones 3.5.2 y 4.5) ----------


def _correr_rondas(d: DatosRondas):
    inicio = time.perf_counter()
    fallas = d.fallas
    tiempos, resultados = {}, []
    for politica in d.politicas:
        antes = time.perf_counter()
        resultados.append(ejecutar_politica(d.caso, d.topes, d.T, fallas, politica, d.modelo))
        tiempos[politica] = time.perf_counter() - antes
    tiempos["total"] = time.perf_counter() - inicio
    return resultados, tiempos


def _resolver_rondas(d: DatosRondas, ctx: Contexto, tiempos_extra: dict):
    caso = d.caso
    resultados, medianas = _medir(_correr_rondas, d, ctx.repeticiones)
    comparacion, ganadora, empate = comparar(resultados)
    ids = [nodo.id for nodo in caso.nodos]
    politicas, filas = [], []

    for res in resultados:
        rondas = [_ronda_json(caso, ids, r) for r in res.rondas]
        gastado = [0] * caso.N
        for r in res.rondas:
            for i, x in r.asignacion.items():
                gastado[i] += x
        usado = sum(r.presupuesto_usado for r in res.rondas)
        objeto = {
            "politica": res.politica,
            "asignado": list(res.asignado),
            "utilidad_total": res.utilidad_total,
            "presupuesto_sin_usar": res.presupuesto_sin_usar,
            "rondas": rondas,
            "verificacion_restricciones": {
                "gasto_ronda_menor_igual_disponible": all(r.presupuesto_usado <= r.disponible for r in res.rondas),
                "gasto_total_menor_igual_B": usado <= caso.B,
                "gasto_total_menor_igual_tope": all(gastado[i] <= d.topes[i] for i in range(caso.N)),
                "seleccion_solo_candidatos": all(set(r.seleccion) <= set(r.disponibles) for r in res.rondas),
                "asignacion_respeta_topes": all(
                    x <= r.topes[i] for r in res.rondas for i, x in r.asignacion.items()
                ),
            },
        }
        if ctx.verificar:
            objeto["verificacion_optimo"] = [_verificar_ronda(caso, r) for r in res.rondas]
        politicas.append(objeto)
        filas.append(
            {
                "variante": f"rondas:{res.politica}",
                "estado": "ok",
                **_columnas_parametros(ctx.parametros),
                "f_S": sum(r.utilidad_conjunta for r in res.rondas),
                "utilidad_total": res.utilidad_total,
                "presupuesto_usado": usado,
                "t_total_ms": medianas[res.politica],
            }
        )

    resultado = {"parametros": ctx.parametros, "politicas": politicas, "comparacion": comparacion, "ganadora": ganadora}
    if empate:
        resultado["empate"] = empate
    resultado["garantia"] = garantia("rondas")
    resultado["tiempos_ms"] = {
        "por_politica": {p: medianas[p] for p in d.politicas},
        "total": medianas["total"],
    }

    marca = {}
    for politica in comparacion:
        if empate and politica in empate:
            marca[politica] = "  <- empate"
        elif not empate and politica == ganadora:
            marca[politica] = "  <- ganadora"
    consola = [f"  {'Politica':<14}Utilidad total"]
    for politica, valor in comparacion.items():
        consola.append(f"  {politica:<12}{_real(valor):>14}{marca.get(politica, '')}")
    if ctx.verificar:
        consola.extend(_consola_verificacion_rondas(politicas))
    return resultado, consola, filas


def _ronda_json(caso, ids, r) -> dict:
    objeto = {
        "ronda": r.ronda,
        "asignado": r.asignado,
        "disponible": r.disponible,
        "fallan": [ids[i] for i in r.fallan],
        "candidatos": [ids[i] for i in r.disponibles],
        "seleccion": [ids[i] for i in r.seleccion],
        "topes": _por_id(caso, r.topes),
        "reparto": {
            "asignacion": _por_id(caso, r.asignacion),
            "presupuesto_usado": r.presupuesto_usado,
            "utilidad": r.utilidad,
        },
        "sobrante": r.sobrante,
    }
    if r.acumulado is not None:
        objeto["acumulado"] = {str(ids[i]): x for i, x in enumerate(r.acumulado)}
    objeto["presupuesto_restante"] = {str(ids[i]): x for i, x in enumerate(r.restante)}
    return objeto


def _verificar_ronda(caso, r) -> dict:
    """Ronda contra la fuerza bruta y la DP de la sección 3.4, con sus mismos límites:
    la selección entre los candidatos con cupo `min(k, |candidatos|)`, y el reparto del
    disponible con la utilidad de ronda truncada en `R_i`."""
    entrada = {"ronda": r.ronda}
    if cabe_fuerza_bruta(caso, r.disponibles, caso.k):
        f_optimo = seleccion_optima(caso, r.disponibles, caso.k)
        razon = razon_seleccion(r.utilidad_conjunta, f_optimo)
        entrada["parte2"] = {"f_optimo": f_optimo, "razon": razon, "cumple_cota_1_menos_1_e": razon >= COTA_SELECCION}
    else:
        entrada["parte2"] = {"omitida": True, "motivo": MOTIVO_FUERZA_BRUTA}
    if len(r.seleccion) * r.disponible**2 <= LIMITE_DP:
        nodos = list(caso.nodos)
        for i, w in r.utilidades.items():
            nodos[i] = replace(nodos[i], utilidad=w)
        caso_ronda = replace(caso, nodos=tuple(nodos), B=r.disponible)
        optimo = reparto_optimo(caso_ronda, list(r.seleccion))
        voraz = sum(r.utilidades[i].valor(r.asignacion[i]) for i in r.seleccion)
        entrada["parte1"] = {"utilidad_optima": optimo, "voraz_es_optimo": voraz_coincide(voraz, optimo)}
    else:
        entrada["parte1"] = {"omitida": True, "motivo": MOTIVO_DP}
    return entrada


def _consola_verificacion_rondas(politicas) -> list[str]:
    lineas = []
    for objeto in politicas:
        entradas = objeto["verificacion_optimo"]
        sel = [e["parte2"] for e in entradas if "omitida" not in e["parte2"]]
        rep = [e["parte1"] for e in entradas if "omitida" not in e["parte1"]]
        total = len(entradas)
        texto = (
            f"  Rondas de {objeto['politica']}: seleccion 1-1/e cumple en "
            f"{sum(p['cumple_cota_1_menos_1_e'] for p in sel)}/{total}, "
            f"reparto optimo en {sum(p['voraz_es_optimo'] for p in rep)}/{total}"
        )
        if len(sel) < total or len(rep) < total:
            texto += "   (optimo omitido en algunas rondas: trabajo estimado > limite)"
        lineas.append(texto)
    return lineas


# ---------- vecinos (secciones 3.5.3, 3.5.4 y 4.5) ----------


def _correr_vecinos(d: DatosVecinos):
    inicio = time.perf_counter()
    tiempos, seleccion = {}, None
    if d.k is not None:
        seleccion = seleccionar(d.caso, k=d.k)
        A = tuple(seleccion.indices)
        tiempos["seleccion"] = time.perf_counter() - inicio
    else:
        A = tuple(range(d.caso.N))
    antes = time.perf_counter()
    vecinos = vecindad(d.caso.N, d.aristas)
    h1 = None
    if d.variante == "vecinos_aditivo":
        reparto = repartir_aditivo(d.caso, A, vecinos, d.gamma, d.h, d.topes)
        tiempos["reparto"] = time.perf_counter() - antes
    else:
        h1 = repartir_competencia(d.caso, A, vecinos, d.gamma, d.topes)
        intermedio = time.perf_counter()
        tiempos["reparto"] = intermedio - antes
        reparto = busqueda_local(d.caso, A, vecinos, d.gamma, d.topes, h1.asignacion)
        tiempos["busqueda_local"] = time.perf_counter() - intermedio
    tiempos["total"] = time.perf_counter() - inicio
    return (seleccion, A, vecinos, h1, reparto), tiempos


def _resolver_vecinos(d: DatosVecinos, ctx: Contexto, tiempos_extra: dict):
    caso = d.caso
    (sel, A, vecinos, h1, rep), tiempos = _medir(_correr_vecinos, d, ctx.repeticiones)
    aditivo = d.variante == "vecinos_aditivo"
    final = rep.reparto if aditivo else rep

    if sel is not None:
        seleccion = {"nodos": _ids(caso, sel.indices), "utilidad_conjunta": sel.utilidad_conjunta}
    else:
        seleccion = {"nodos": _ids(caso, A), "utilidad_conjunta": None, "nota": NOTA_A_IGUAL_V}
    reparto = {
        "asignacion": _por_id(caso, final.asignacion),
        "utilidad_total": final.utilidad_total,
        "presupuesto_usado": final.presupuesto_usado,
        "presupuesto_sin_usar": final.presupuesto_sin_usar,
    }
    if aditivo:
        reparto["grados"] = _por_id(caso, rep.grados)
    else:
        reparto["h1"] = {"asignacion": _por_id(caso, h1.asignacion), "utilidad_total": h1.utilidad_total}
        reparto["busqueda_local"] = {
            "iteraciones": rep.iteraciones,
            "movimientos": [
                {
                    "tipo": m.tipo,
                    "de": None if m.de is None else caso.nodos[m.de].id,
                    "a": caso.nodos[m.a].id,
                    "m": m.m,
                    "V": m.V,
                }
                for m in rep.movimientos
            ],
        }

    restricciones = {}
    if sel is not None:
        restricciones["seleccion_tiene_k_nodos"] = len(sel.indices) == d.k
        restricciones["seleccion_sin_repetidos"] = len(set(sel.indices)) == len(sel.indices)
    restricciones.update(
        {
            "suma_asignacion_menor_igual_B": sum(final.asignacion.values()) <= caso.B,
            "asignacion_solo_a_seleccionados": set(final.asignacion) <= set(A),
            "asignaciones_no_negativas": all(x >= 0 for x in final.asignacion.values()),
            "asignacion_respeta_topes": _respeta_topes(final.asignacion, d.topes)
            and (h1 is None or _respeta_topes(h1.asignacion, d.topes)),
        }
    )

    verificacion, razones, optimo_x = None, {}, None
    if ctx.verificar:
        verificacion = {}
        if sel is not None:
            if cabe_fuerza_bruta(caso):
                f_optimo = seleccion_optima(caso)
                razon = razon_seleccion(sel.utilidad_conjunta, f_optimo)
                verificacion["parte2"] = {
                    "f_optimo": f_optimo,
                    "razon": razon,
                    "cumple_cota_1_menos_1_e": razon >= COTA_SELECCION,
                }
                razones["razon_seleccion"] = razon
            else:
                verificacion["parte2"] = {"omitida": True, "motivo": MOTIVO_FUERZA_BRUTA}
        if aditivo:
            ops = trabajo_dp_aditivo(len(A), caso.B)
            if ops <= ctx.limite:
                optimo = reparto_optimo_aditivo(rep.caso_agrupado, A)
                verificacion["parte1"] = {
                    "utilidad_optima": optimo,
                    "voraz_es_optimo": voraz_coincide(final.utilidad_total, optimo),
                }
                razones["razon_reparto"] = _razon(final.utilidad_total, optimo)
            else:
                verificacion["parte1"] = _omitida(ops, ctx.limite)
        else:
            ops = trabajo_enumeracion(caso.B, len(A), aristas_entre(vecinos, A))
            if ops <= ctx.limite:
                optimo, optimo_x = reparto_optimo_competencia(caso, A, vecinos, d.gamma, d.topes)
                razon = _razon(final.utilidad_total, optimo)
                verificacion["parte1"] = {
                    "utilidad_optima": optimo,
                    "razon_h1": _razon(h1.utilidad_total, optimo),
                    "razon": razon,
                }
                razones["razon_reparto"] = razon
            else:
                verificacion["parte1"] = _omitida(ops, ctx.limite)

    resultado = {
        "parametros": ctx.parametros,
        "seleccion": seleccion,
        "reparto": reparto,
        "verificacion_restricciones": restricciones,
        "verificacion_optimo": verificacion,
        "garantia": garantia(d.variante, hay_seleccion=sel is not None),
        "tiempos_ms": tiempos,
    }

    consola = []
    if sel is not None:
        consola.append(f"  Seleccion: {_lista_ids(seleccion['nodos'])}   f = {_real(sel.utilidad_conjunta)}")
        if verificacion is not None:
            consola.append(_linea_parte2(verificacion["parte2"], "1-1/e", "cumple_cota_1_menos_1_e"))
    else:
        consola.append("  Participan todos los nodos (A = V)")
    if aditivo:
        consola.append(f"  Reparto: {_lista_asignacion(reparto['asignacion'])}   utilidad = {_real(final.utilidad_total)}")
        if verificacion is not None:
            consola.append(_linea_dp(verificacion["parte1"]))
    else:
        n = rep.iteraciones
        consola.append(f"  Reparto H1: {_lista_asignacion(reparto['h1']['asignacion'])}   V = {_real(h1.utilidad_total)}")
        consola.append(
            f"  Reparto H2: {_lista_asignacion(reparto['asignacion'])}   V = {_real(final.utilidad_total)}   "
            f"({n} {'movimiento' if n == 1 else 'movimientos'})"
        )
        if verificacion is not None:
            parte1 = verificacion["parte1"]
            if "omitida" in parte1:
                consola.append("  Optimo (enumeracion): optimo omitido (trabajo estimado > limite)   garantia heuristica")
            else:
                consola.append(
                    f"  Optimo (enumeracion): {_lista_asignacion(_por_id(caso, optimo_x))}   "
                    f"V = {_real(parte1['utilidad_optima'])}   razon H1 {parte1['razon_h1']:.4f}   "
                    f"razon H2 {parte1['razon']:.4f}   garantia heuristica"
                )

    t = dict(tiempos)
    if "busqueda_local" in t:
        t["reparto"] = t["reparto"] + t["busqueda_local"]
    fila = _fila_base(resultado, None if sel is None else sel.utilidad_conjunta, final, t, razones)
    return resultado, consola, [fila]


# ---------- punto de entrada ----------

_RESOLVER = {DatosCostos: _resolver_costos, DatosRondas: _resolver_rondas, DatosVecinos: _resolver_vecinos}


def resolver(datos, ctx: Contexto) -> Salida:
    """Resuelve una variante y arma su salida completa (sección 4.5 o 4.6)."""
    cuerpo, consola, filas = _RESOLVER[type(datos)](datos, ctx, {})
    tiempos = cuerpo.pop("tiempos_ms")
    tiempos.update({"repeticiones": ctx.repeticiones, "estadistico": "mediana"})
    encabezado = dict(ctx.encabezado)
    if ctx.avisos:
        encabezado["avisos"] = list(ctx.avisos)
    resultado = redondear({**encabezado, **cuerpo})
    resultado["tiempos_ms"] = tiempos
    traza = redondear(_traza(datos, ctx.traza))

    bloque = [_titulo(ctx, datos)] + consola
    if ctx.avisos:
        n = len(ctx.avisos)
        bloque.append(f"  {n} {'aviso' if n == 1 else 'avisos'}: ver resultado.json")
    filas = [redondear({"estado": "ok", **f}) for f in filas]
    for fila in filas:
        fila.setdefault("variante", datos.variante)
    return Salida(resultado, traza, bloque, filas)


def _titulo(ctx: Contexto, datos) -> str:
    if isinstance(datos, DatosRondas):
        return f"{ctx.etiqueta} [rondas, modelo {datos.modelo}] ok"
    return f"{ctx.etiqueta} [{datos.variante}] ok"


def parametros_camino_a(datos, caso_base) -> dict:
    """`parametros` de una variante del camino A (sección 4.5): los de la base y los de la variante."""
    base = {"N": caso_base.N, "k": caso_base.k, "B": caso_base.B, "universo": None}
    if isinstance(datos, DatosCostos):
        return {**base, "k": None, "presupuesto_participacion": datos.P}
    if isinstance(datos, DatosRondas):
        return {
            **base,
            "B": datos.caso.B,
            "B_por_ronda": datos.B_por_ronda,
            "T": datos.T,
            "q": datos.q,
            "politica": datos.politicas[0] if len(datos.politicas) == 1 else "todas",
            "semilla": datos.semilla,
            "modelo_rondas": datos.modelo,
            "fallas": datos.modo_fallas,
        }
    return {**base, "gamma": datos.gamma}


# ---------- resultados sin solución ----------


def no_aplica(encabezado: dict, motivo: str, etiqueta: str, variante: str):
    """`resultado.json`, bloque de consola y fila de una variante que no aplica."""
    resultado = {**encabezado, "estado": "no_aplica", "motivo": motivo}
    consola = [f"{etiqueta} [{variante}] no_aplica", f"  motivo: {_ascii(motivo)}"]
    return resultado, consola


def invalido(encabezado: dict, errores: list[dict], etiqueta: str, variante: str | None):
    resultado = {**encabezado, "estado": "invalido", "errores": errores}
    consola = [f"{etiqueta} [{variante or 'variante desconocida'}] invalido"]
    consola += [f"  {e['codigo']}: {_ascii(e['detalle'])}" for e in errores]
    return resultado, consola


def consola_base(etiqueta: str, resultado: dict) -> list[str]:
    """Bloque de la solución base con `--variantes`, a partir de su `resultado.json`."""
    lineas = [f"{etiqueta} [base] ok"]
    sel, rep, verif = resultado["seleccion"], resultado["reparto"], resultado["verificacion_optimo"]
    lineas.append(f"  Seleccion: {_lista_ids(sel['nodos'])}   f = {_real(sel['utilidad_conjunta'])}")
    if verif is not None:
        lineas.append(_linea_parte2(verif["parte2"], "1-1/e", "cumple_cota_1_menos_1_e"))
    lineas.append(f"  Reparto: {_lista_asignacion(rep['asignacion'])}   utilidad = {_real(rep['utilidad_total'])}")
    if verif is not None:
        lineas.append(_linea_dp(verif["parte1"]))
    return lineas


# ---------- filas de resumen.csv ----------


def _columnas_parametros(parametros: dict) -> dict:
    return {clave: parametros.get(clave) for clave in ("N", "k", "B", "universo")}


def _fila_base(resultado, f_S, reparto, tiempos, razones) -> dict:
    return {
        **_columnas_parametros(resultado["parametros"]),
        "f_S": f_S,
        "utilidad_total": None if reparto is None else reparto.utilidad_total,
        "presupuesto_usado": None if reparto is None else reparto.presupuesto_usado,
        "t_seleccion_ms": tiempos.get("seleccion"),
        "t_reparto_ms": tiempos.get("reparto"),
        "t_total_ms": tiempos.get("total"),
        **razones,
    }


def fila_base(carpeta: str, resultado: dict, razon_reparto) -> dict:
    """Fila de la solución base con el encabezado de las variantes."""
    verificacion = resultado["verificacion_optimo"] or {}
    return {
        "caso": carpeta,
        "variante": "base",
        "estado": resultado["estado"],
        **_columnas_parametros(resultado["parametros"]),
        "f_S": resultado["seleccion"]["utilidad_conjunta"],
        "utilidad_total": resultado["reparto"]["utilidad_total"],
        "presupuesto_usado": resultado["reparto"]["presupuesto_usado"],
        "t_seleccion_ms": resultado["tiempos_ms"]["seleccion"],
        "t_reparto_ms": resultado["tiempos_ms"]["reparto"],
        "t_total_ms": resultado["tiempos_ms"]["total"],
        "razon_seleccion": verificacion.get("parte2", {}).get("razon"),
        "razon_reparto": None if razon_reparto is None else round(razon_reparto, 4) + 0.0,
    }


# ---------- formato de consola (sección 4.7) ----------


def _ascii(texto: str) -> str:
    """Quita las tildes de un texto fijo (motivos y errores) para la consola."""
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto)) if not unicodedata.combining(c))


def _real(valor) -> str:
    return repr(round(float(valor), 4) + 0.0)


def _numero(valor) -> str:
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(round(valor, 4) if isinstance(valor, float) else valor)


def _lista_ids(ids) -> str:
    return ", ".join(str(i) for i in ids) if ids else "(ninguno)"


def _lista_asignacion(asignacion: dict) -> str:
    partes = [f"{i} = {x}" for i, x in asignacion.items() if x > 0]
    return ", ".join(partes) if partes else "(nada asignado)"


def _linea_parte2(parte2: dict, cota: str, clave: str) -> str:
    if "omitida" in parte2:
        return f"  Optimo (fuerza bruta): optimo omitido (trabajo estimado > limite)   garantia {cota}"
    estado = "cumple" if parte2[clave] else "no cumple"
    return (
        f"  Optimo (fuerza bruta): {_real(parte2['f_optimo'])}   razon {parte2['razon']:.4f}   "
        f"garantia {cota}: {estado}"
    )


def _linea_dp(parte1: dict) -> str:
    if "omitida" in parte1:
        return "  Optimo (DP): optimo omitido (trabajo estimado > limite)   garantia optimo"
    estado = "cumple" if parte1["voraz_es_optimo"] else "no cumple"
    return f"  Optimo (DP): {_real(parte1['utilidad_optima'])}   garantia optimo: {estado}"
