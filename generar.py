"""Generador de instancias con semilla: formato propio y formato de la docente (sección 5)."""

import argparse
import json
import random
import sys
from pathlib import Path

SALIDA_OK = 0
SALIDA_ERROR_DE_USO = 2
MAX_GANANCIAS_TABLA = 50


def _utilidad(azar: random.Random, B: int) -> dict:
    if azar.random() < 0.5:
        return {"tipo": "log", "a": azar.uniform(0.1, 10), "b": azar.uniform(0.1, 5)}
    cantidad = azar.randint(0, min(B + 1, MAX_GANANCIAS_TABLA))
    valores = [azar.uniform(0, 5)]
    for ganancia in sorted((azar.uniform(0, 10) for _ in range(cantidad)), reverse=True):
        valores.append(valores[-1] + ganancia)
    return {"tipo": "tabla", "valores": valores}


def generar_caso(N: int, k: int, B: int, universo: int, semilla: int) -> dict:
    """Crea un caso válido; los mismos argumentos producen siempre el mismo caso."""
    azar = random.Random(semilla)
    return {
        "nombre": f"gen_N{N}_k{k}_B{B}_U{universo}_s{semilla}",
        "N": N,
        "k": k,
        "B": B,
        "universo": universo,
        "pesos_universo": [azar.uniform(0.1, 5) for _ in range(universo)],
        "nodos": [
            {
                "id": i,
                "cubre": sorted(azar.sample(range(universo), azar.randint(0, universo // 2))),
                "utilidad": _utilidad(azar, B),
            }
            for i in range(N)
        ],
    }


# Valores por defecto de las opciones de la docente (imitan entrada_G2_red_15_nodos.json).
DOCENTE_POR_DEFECTO = {
    "densidad": 1.0,
    "T": 3,
    "tope_min": 18,
    "tope_max": 18,
    "costo_min": 2,
    "costo_max": 7,
    "P": None,
}


def generar_caso_docente(
    N: int,
    k: int,
    B: int,
    semilla: int,
    densidad: float = 1.0,
    T: int = 3,
    tope_min: int = 18,
    tope_max: int = 18,
    costo_min: int = 2,
    costo_max: int = 7,
    P: int | None = None,
) -> dict:
    """Crea un caso del formato de la docente (sección 2.7) con los rangos de la sección 5.

    Orden de los sorteos: coeficiente, tope y costo de cada nodo; después, para cada par
    `i < j`, si la arista existe y su peso. Los mismos argumentos dan el mismo caso.
    """
    azar = random.Random(semilla)
    ancho = max(2, len(str(N)))
    ids = [f"N{i:0{ancho}d}" for i in range(1, N + 1)]
    nodos = [
        {
            "id": ids[i],
            "coeficiente_utilidad": round(azar.uniform(7.5, 12.5), 2),
            "presupuesto_total_nodo": azar.randint(tope_min, tope_max),
            "costo_participacion": azar.randint(costo_min, costo_max),
        }
        for i in range(N)
    ]
    grafo = []
    for i in range(N):
        for j in range(i + 1, N):
            if azar.random() < densidad:
                grafo.append({"u": ids[i], "v": ids[j], "peso_influencia": round(azar.randint(4, 16) * 0.05, 2)})
    return {
        "nombre": f"doc_N{N}_k{k}_B{B}_T{T}_d{densidad}_s{semilla}",
        "parametros": {
            "numero_nodos": N,
            "numero_rondas": T,
            "cupo_participantes_por_ronda_k": k,
            "presupuesto_ruido_por_ronda_B": B,
            "presupuesto_costos_participacion_por_ronda": k * (costo_min + costo_max) // 2 if P is None else P,
        },
        "grafo": grafo,
        "nodos": nodos,
    }


def _a_json(caso: dict) -> str:
    """Serializa con un nodo por línea, para poder revisar el archivo a simple vista."""
    cabecera = {clave: valor for clave, valor in caso.items() if clave != "nodos"}
    nodos = ",\n".join(f"  {json.dumps(nodo)}" for nodo in caso["nodos"])
    return f'{json.dumps(cabecera)[:-1]}, "nodos": [\n{nodos}\n]}}\n'


def _a_json_docente(caso: dict) -> str:
    """Serializa con un nodo y una arista por línea."""
    lineas = lambda lista: ",\n".join(f"    {json.dumps(e, ensure_ascii=False)}" for e in lista)  # noqa: E731
    return (
        "{\n"
        f'  "nombre": {json.dumps(caso["nombre"])},\n'
        f'  "parametros": {json.dumps(caso["parametros"])},\n'
        f'  "grafo": [\n{lineas(caso["grafo"])}\n  ],\n'
        f'  "nodos": [\n{lineas(caso["nodos"])}\n  ]\n'
        "}\n"
    )


def _leer_argumentos(argv) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Genera una instancia sintética reproducible.")
    parser.add_argument("--formato", choices=("propio", "docente"), default="propio")
    parser.add_argument("--N", required=True, type=int, help="número de nodos")
    parser.add_argument("--k", required=True, type=int, help="nodos a seleccionar")
    parser.add_argument("--B", required=True, type=int, help="presupuesto (por ronda en el formato de la docente)")
    parser.add_argument("--universo", type=int, help="tamaño del universo (solo formato propio, obligatorio)")
    parser.add_argument("--semilla", required=True, type=int)
    parser.add_argument("--salida", required=True, type=Path, help="carpeta de destino")
    docente = parser.add_argument_group("solo con --formato docente")
    docente.add_argument("--densidad", type=float, help="probabilidad de cada arista (1.0: grafo completo)")
    docente.add_argument("--T", type=int, help="número de rondas")
    docente.add_argument("--tope-min", type=int, help="mínimo de presupuesto_total_nodo")
    docente.add_argument("--tope-max", type=int, help="máximo de presupuesto_total_nodo")
    docente.add_argument("--costo-min", type=int, help="mínimo de costo_participacion")
    docente.add_argument("--costo-max", type=int, help="máximo de costo_participacion")
    docente.add_argument("--P", type=int, help="presupuesto de costos de participación")
    a = parser.parse_args(argv)
    dadas = [opcion for opcion in DOCENTE_POR_DEFECTO if getattr(a, opcion) is not None]

    if a.formato == "propio":
        if dadas:
            parser.error("--" + ", --".join(o.replace("_", "-") for o in dadas) + " solo se aceptan con --formato docente")
        if a.universo is None:
            parser.error("the following arguments are required: --universo")
        if a.N < 1 or not 1 <= a.k < a.N or a.B < 0 or a.universo < 0:
            parser.error("se requiere N ≥ 1, 1 ≤ k < N, B ≥ 0 y universo ≥ 0")
        return a

    if a.universo is not None:
        parser.error("--universo no se usa con --formato docente")
    for opcion, valor in DOCENTE_POR_DEFECTO.items():
        if getattr(a, opcion) is None:
            setattr(a, opcion, valor)
    if a.N < 1 or not 1 <= a.k <= a.N or a.B < 0:
        parser.error("se requiere N ≥ 1, 1 ≤ k ≤ N y B ≥ 0")
    if not 0 <= a.densidad <= 1 or a.T < 1:
        parser.error("se requiere 0 ≤ densidad ≤ 1 y T ≥ 1")
    if not 0 <= a.tope_min <= a.tope_max or not 1 <= a.costo_min <= a.costo_max:
        parser.error("se requiere 0 ≤ tope_min ≤ tope_max y 1 ≤ costo_min ≤ costo_max")
    if a.P is not None and a.P < 0:
        parser.error("se requiere P ≥ 0")
    return a


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    argumentos = _leer_argumentos(argv)
    a = argumentos
    if a.formato == "docente":
        opciones = {opcion: getattr(a, opcion) for opcion in DOCENTE_POR_DEFECTO}
        caso = generar_caso_docente(a.N, a.k, a.B, a.semilla, **opciones)
        texto = _a_json_docente(caso)
    else:
        caso = generar_caso(a.N, a.k, a.B, a.universo, a.semilla)
        texto = _a_json(caso)
    ruta = argumentos.salida / f"{caso['nombre']}.json"
    try:
        argumentos.salida.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8", newline="\n")
    except OSError as error:
        print(f"No se puede escribir en {argumentos.salida}: {error}", file=sys.stderr)
        return SALIDA_ERROR_DE_USO
    print(f"Caso escrito en {ruta}")
    return SALIDA_OK


if __name__ == "__main__":
    sys.exit(main())
