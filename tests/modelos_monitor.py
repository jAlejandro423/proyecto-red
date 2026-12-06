"""Modelos de los archivos del monitor construidos directamente, sin el lector.

Las pruebas del núcleo de las variantes (Fase 11) no dependen del adaptador del
formato de variante: leen el JSON con `json` y arman los objetos del modelo a mano,
con las reglas de la sección 2.8 (cobertura con etiquetas numeradas en orden de
aparición, utilidad como lista, tope truncado).
"""

import json
from pathlib import Path

from src.conjunta import Cobertura
from src.modelo import Caso, Nodo, UtilidadTabla, UtilidadTruncada

VARIANTES = Path(__file__).resolve().parent.parent / "casos_ejemplo" / "variantes"


def cargar(nombre):
    with open(VARIANTES / nombre, encoding="utf-8") as archivo:
        return json.load(archivo)


def _etiquetas(nodos):
    numeros: dict[str, int] = {}
    for nodo in nodos:
        for etiqueta in nodo.get("cubre", []):
            numeros.setdefault(str(etiqueta), len(numeros))
    return numeros


def _utilidad(nodo):
    if "utilidad" not in nodo:
        return UtilidadTabla((0.0,))
    u = UtilidadTabla(tuple(float(v) for v in nodo["utilidad"]))
    tope = nodo.get("presupuesto_total_nodo")
    return u if tope is None else UtilidadTruncada(u, tope)


def caso_desde(datos, parametros, k=0, B=0):
    """Caso con cobertura por etiquetas (pesos 1) y utilidades como tabla truncada."""
    nodos_json = datos["nodos"]
    numeros = _etiquetas(nodos_json)
    nodos = tuple(
        Nodo(n["id"], tuple(sorted({numeros[str(e)] for e in n.get("cubre", [])})), _utilidad(n))
        for n in nodos_json
    )
    return Caso(
        nombre=datos.get("caso", "monitor"),
        N=len(nodos),
        k=k,
        B=B,
        universo=len(numeros),
        pesos_universo=(1.0,) * len(numeros),
        nodos=nodos,
        conjunta=Cobertura(),
    )


def variante_1():
    """(caso, costos, P) de `variante_1.json`."""
    datos = cargar("variante_1.json")
    p = datos["parametros"]
    caso = caso_desde(datos, p)
    costos = tuple(float(n["costo_participacion"]) for n in datos["nodos"])
    return caso, costos, p["presupuesto_participacion_W"]


def variante_2():
    """(caso, topes, T, fallan por ronda como listas de id) de `variante_2.json`."""
    datos = cargar("variante_2.json")
    p = datos["parametros"]
    caso = caso_desde(datos, p, k=p["cupo_participantes_por_ronda_k"], B=p["presupuesto_ruido_B"])
    topes = tuple(n["presupuesto_total_nodo"] for n in datos["nodos"])
    return caso, topes, p["numero_rondas"], datos["fallas"]["por_ronda"]


def variante_3(subcaso):
    """(caso, aristas por posición, γ, h, topes) del subcaso de `variante_3.json`."""
    datos = cargar("variante_3.json")[subcaso]
    p = datos["parametros"]
    caso = caso_desde(datos, p, k=len(datos["nodos"]), B=p["presupuesto_ruido_B"])
    posicion = {n["id"]: i for i, n in enumerate(datos["nodos"])}
    aristas = [(posicion[a["u"]], posicion[a["v"]]) for a in datos["grafo"]]
    h = UtilidadTabla(tuple(float(v) for v in datos["h"])) if "h" in datos else None
    topes = tuple(n.get("presupuesto_total_nodo") for n in datos["nodos"])
    return caso, aristas, p["gamma"], h, topes
