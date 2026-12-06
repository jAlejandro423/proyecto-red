"""Validación experimental (sección 5 de la especificación).

- Tiempo de cada variante en al menos 5 tamaños contra su T(n): costos contra N,
  rondas contra T, aditivo contra B, H1 y H2 contra B; y de la solución base (E1, E3).
- Calidad de la competencia (E7): H1 y H2 contra el exacto por enumeración.
- E5 (razón contra el óptimo de la selección base y de costos) y E6 (rondas contra q).

Las instancias salen de `generar_caso_docente` y pasan por el lector y el armado del
camino A, como un caso real. Los tiempos son la mediana de `--repeticiones` ejecuciones
sin traza; no cuentan la lectura ni el armado. `matplotlib` es opcional: sin él se
escriben los CSV y se omiten las gráficas.

    python experimentos.py --salida evidencia/experimentos --semilla 2026
"""

import argparse
import csv
import json
import math
import platform
import statistics
import subprocess
import sys
import time
import zlib
from pathlib import Path

from generar import generar_caso_docente
from src.costos import COTA_COSTOS, seleccion_optima_costos, seleccionar_con_costos
from src.exactos import COTA_SELECCION, razon_seleccion, seleccion_optima
from src.lector import leer_datos
from src.reparto import repartir
from src.seleccion import seleccionar
from src.variantes import Opciones, armar_camino_a, ejecutar
from src.vecinos import busqueda_local, repartir_competencia, reparto_optimo_competencia, trabajo_enumeracion, vecindad, aristas_entre

LIMITE_ENUMERACION = 10**7
MARGEN = 1e-9

# Tamaños de cada experimento: (completos, --rapido).
TAMANOS = {
    "t_costos": ((20, 40, 60, 80, 120, 160), (5, 8, 10, 12, 15)),
    "t_rondas": ((5, 10, 20, 40, 80, 160), (1, 2, 3, 4, 5)),
    "t_aditivo": ((1000, 2000, 4000, 8000, 16000, 32000), (10, 20, 30, 40, 50)),
    "t_h1": ((50, 100, 200, 400, 800, 1600), (5, 10, 15, 20, 25)),
    "t_h2": ((50, 100, 200, 400, 800, 1600), (5, 10, 15, 20, 25)),
    "e1_reparto": ((500, 1000, 2000, 4000, 8000, 16000), (10, 20, 30, 40, 50)),
    "e3_influencia": ((20, 40, 60, 80, 120, 160), (6, 8, 10, 12, 14)),
}
DENSIDADES = (0.3, 0.6, 1.0)
GAMMAS = (0.3, 0.6, 1.0)
QS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5)
MODELOS = ("por_ronda", "acumulada")


# ---------- utilidades ----------


def semilla_de(base: int, *partes) -> int:
    """Semilla de una instancia, derivada de `--semilla` y de lo que la identifica."""
    return zlib.crc32(f"{base}|{'|'.join(map(str, partes))}".encode()) % 10**9


def armar(caso: dict, variante: str, opciones: Opciones = Opciones()):
    """Lee el caso como uno real y arma los datos de la variante (camino A)."""
    leido = leer_datos(caso, caso["nombre"])
    if leido.errores:
        raise ValueError(f"{caso['nombre']}: {leido.errores}")
    if variante == "base":
        return leido.caso
    (armada,) = armar_camino_a(leido, [variante], opciones)
    if armada.estado != "ok":
        raise ValueError(f"{caso['nombre']} [{variante}]: {armada.estado} {armada.motivo} {armada.errores}")
    return armada.datos


def medir_ms(funcion, repeticiones: int) -> float:
    """Mediana en milisegundos de `repeticiones` ejecuciones (sección 4.4)."""
    tiempos = []
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        funcion()
        tiempos.append((time.perf_counter() - inicio) * 1000)
    return statistics.median(tiempos)


def ajustar(xs, ys) -> tuple[float, float, float]:
    """Mínimos cuadrados `y = a + b·x`; devuelve `(a, b, R²)`."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    a = my - b * mx
    sst = sum((y - my) ** 2 for y in ys)
    sse = sum((y - a - b * x) ** 2 for x, y in zip(xs, ys))
    return a, b, (1 - sse / sst) if sst else 1.0


def pendiente_loglog(ns, ts) -> float:
    pares = [(math.log(n), math.log(t)) for n, t in zip(ns, ts) if n > 0 and t > 0]
    return ajustar([p[0] for p in pares], [p[1] for p in pares])[1] if len(pares) >= 2 else float("nan")


def _redondear(v: float) -> float:
    """6 decimales; los valores menores que 1 en módulo, 6 cifras significativas (b del ajuste ~1e-5)."""
    if v != v or v in (float("inf"), float("-inf")):
        return v
    return float(f"{v:.6g}") if 0 < abs(v) < 1 else round(v, 6)


def escribir_csv(ruta: Path, filas: list[dict]) -> None:
    columnas = list(filas[0]) if filas else []
    with open(ruta, "w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, columnas, lineterminator="\n")
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({c: (_redondear(v) if isinstance(v, float) else v) for c, v in fila.items()})


# ---------- experimentos de tiempo ----------
# Cada uno devuelve (filas, nombre de n, descripción de g, función g(fila)).


def t_costos(tamanos, semilla, R):
    """`costos` contra N, grafo completo: O(N²·τ) con τ = O(N), es decir N³."""
    filas = []
    for N in tamanos:
        datos = armar(generar_caso_docente(N, min(5, N), 30, semilla_de(semilla, "costos", N)), "costos")
        res = ejecutar(datos)
        t = medir_ms(lambda: ejecutar(datos), R)
        filas.append({"N": N, "t_ms": t, "f": res.seleccion.utilidad_conjunta, "seleccionados": len(res.participantes)})
    return filas, "N", "N^3", lambda f: f["N"] ** 3


def t_rondas(tamanos, semilla, R):
    """`rondas` contra T, con topes que no limitan: O(T·(N + N·k·τ) + B log k), lineal en T."""
    filas = []
    for T in tamanos:
        caso = generar_caso_docente(30, 5, 30, semilla_de(semilla, "rondas", T), T=T, tope_min=30 * T, tope_max=30 * T)
        datos = armar(caso, "rondas", Opciones(q=0.1, semilla=semilla))
        res = ejecutar(datos)
        t = medir_ms(lambda: ejecutar(datos), R)
        filas.append({"T": T, "t_ms": t, **{f"utilidad_{p.politica}": p.utilidad_total for p in res.politicas}})
    return filas, "T", "T", lambda f: f["T"]


def t_aditivo(tamanos, semilla, R):
    """`vecinos_aditivo` contra B, `k` fijo: O(N·k·τ + k·N + B log k), lineal en B."""
    filas = []
    for B in tamanos:
        caso = generar_caso_docente(30, 10, B, semilla_de(semilla, "aditivo", B), tope_min=B, tope_max=B)
        datos = armar(caso, "vecinos_aditivo")
        res = ejecutar(datos)
        t = medir_ms(lambda: ejecutar(datos), R)
        filas.append({"B": B, "t_ms": t, "utilidad": res.reparto.reparto.utilidad_total, "usado": res.reparto.reparto.presupuesto_usado})
    return filas, "B", "B", lambda f: f["B"]


def _competencia(B, semilla, etiqueta):
    """Instancia de la competencia para medir tiempo: N = 20, k = 5, grafo completo,
    topes iguales a B y γ = 0.05, para que H1 asigne todo B (el peor caso de T(n))."""
    caso = generar_caso_docente(20, 5, B, semilla_de(semilla, etiqueta, B), tope_min=B, tope_max=B)
    datos = armar(caso, "vecinos_competencia", Opciones(gamma_competencia=0.05))
    A = seleccionar(datos.caso, k=datos.k).indices
    vecinos = vecindad(datos.caso.N, datos.aristas)
    return datos, A, vecinos


def t_h1(tamanos, semilla, R):
    """H1 contra B: O(B·(k + |E_A|)), lineal en las unidades asignadas."""
    filas = []
    for B in tamanos:
        d, A, vecinos = _competencia(B, semilla, "h1")
        h1 = repartir_competencia(d.caso, A, vecinos, d.gamma, d.topes)
        t = medir_ms(lambda: repartir_competencia(d.caso, A, vecinos, d.gamma, d.topes), R)
        filas.append({"B": B, "t_ms": t, "usado": h1.presupuesto_usado, "aristas_A": aristas_entre(vecinos, A), "V_h1": h1.utilidad_total})
    return filas, "B", "unidades asignadas", lambda f: f["usado"]


def t_h2(tamanos, semilla, R):
    """H2 (búsqueda local desde H1) contra B: O(I·k·B·(k + |E_A|)); se ajusta contra (I + 1)·B."""
    filas = []
    for B in tamanos:
        d, A, vecinos = _competencia(B, semilla, "h1")
        h1 = repartir_competencia(d.caso, A, vecinos, d.gamma, d.topes)
        h2 = busqueda_local(d.caso, A, vecinos, d.gamma, d.topes, h1.asignacion)
        t = medir_ms(lambda: busqueda_local(d.caso, A, vecinos, d.gamma, d.topes, h1.asignacion), R)
        filas.append({"B": B, "t_ms": t, "iteraciones": h2.iteraciones, "V_h1": h1.utilidad_total, "V_h2": h2.utilidad_total})
    return filas, "B", "(I+1)*B", lambda f: (f["iteraciones"] + 1) * f["B"]


def e1_reparto(tamanos, semilla, R):
    """E1: reparto base contra B, k = 10: O(k + B log k)."""
    filas = []
    for B in tamanos:
        caso = armar(generar_caso_docente(30, 10, B, semilla_de(semilla, "e1", B), tope_min=B, tope_max=B), "base")
        S = seleccionar(caso).indices
        rep = repartir(caso, S)
        t = medir_ms(lambda: repartir(caso, S), R)
        filas.append({"B": B, "t_ms": t, "k": len(S), "utilidad": rep.utilidad_total})
    return filas, "B", "B*log(k)", lambda f: f["B"] * math.log(f["k"])


def e3_influencia(tamanos, semilla, R):
    """E3: selección base por influencia contra N, grafo completo, k = 5: O(N·k·τ) = N²."""
    filas = []
    for N in tamanos:
        caso = armar(generar_caso_docente(N, 5, 30, semilla_de(semilla, "e3", N)), "base")
        sel = seleccionar(caso)
        t = medir_ms(lambda: seleccionar(caso), R)
        filas.append({"N": N, "t_ms": t, "f": sel.utilidad_conjunta})
    return filas, "N", "N^2", lambda f: f["N"] ** 2


EXPERIMENTOS_TIEMPO = {
    "t_costos": (t_costos, "costos contra N (grafo completo)", 3),
    "t_rondas": (t_rondas, "rondas contra T", 1),
    "t_aditivo": (t_aditivo, "vecinos_aditivo contra B", 1),
    "t_h1": (t_h1, "competencia H1 contra B", 1),
    "t_h2": (t_h2, "competencia H2 (búsqueda local) contra B", 1),
    "e1_reparto": (e1_reparto, "E1: reparto base contra B", 1),
    "e3_influencia": (e3_influencia, "E3: selección por influencia contra N", 2),
}


# ---------- calidad ----------


def e5_razon(instancias, semilla):
    """E5: razón contra el óptimo de la selección base (influencia) y de costos."""
    filas = []
    for i in range(instancias):
        s = semilla_de(semilla, "e5", i)
        N = 6 + s % 5
        k = 2 + (s // 7) % 3
        caso_dict = generar_caso_docente(N, k, 10, s, densidad=DENSIDADES[i % 3])
        datos = armar(caso_dict, "costos")
        caso = datos.caso
        f_voraz = seleccionar(caso).utilidad_conjunta
        f_opt = seleccion_optima(caso)
        c = seleccionar_con_costos(caso, datos.costos, datos.P)
        c_opt, _ = seleccion_optima_costos(caso, datos.costos, datos.P)
        filas.append(
            {
                "instancia": i,
                "N": N,
                "k": k,
                "densidad": DENSIDADES[i % 3],
                "P": datos.P,
                "razon_base": razon_seleccion(f_voraz, f_opt),
                "razon_costos": razon_seleccion(c.utilidad_conjunta, c_opt),
            }
        )
    return filas


def e6_rondas(semillas, semilla):
    """E6: utilidad de cada política contra q, en los dos modelos, con la misma matriz.

    `ganadas` cuenta las instancias en que la política supera estrictamente a la otra;
    `empates`, aquellas en que las dos dan la misma utilidad total (comparación exacta)."""
    filas = []
    for modelo in MODELOS:
        for q in QS:
            suma = {}
            ganadas = {}
            empates = 0
            for j in range(semillas):
                caso = generar_caso_docente(15, 5, 30, semilla_de(semilla, "e6", j), T=3, tope_min=3, tope_max=8)
                datos = armar(caso, "rondas", Opciones(q=q, semilla=semilla_de(semilla, "fallas", j), modelo_rondas=modelo))
                res = ejecutar(datos)
                for p in res.politicas:
                    suma[p.politica] = suma.get(p.politica, 0.0) + p.utilidad_total
                _, ganadora, empate = res.comparacion
                if empate:
                    empates += 1
                else:
                    ganadas[ganadora] = ganadas.get(ganadora, 0) + 1
            for politica, total in suma.items():
                filas.append(
                    {"modelo": modelo, "q": q, "politica": politica, "utilidad_media": total / semillas, "ganadas": ganadas.get(politica, 0), "empates": empates, "instancias": semillas}
                )
    return filas


def e7_competencia(por_grupo, semilla):
    """E7: H1 y H2 contra el exacto por enumeración, en instancias pequeñas."""
    filas, excluidas = [], 0
    for densidad in DENSIDADES:
        for gamma in GAMMAS:
            for j in range(por_grupo):
                s = semilla_de(semilla, "e7", densidad, gamma, j)
                k = 3 + s % 2
                B = 4 + (s // 2) % 7
                caso = generar_caso_docente(8, k, B, s, densidad=densidad, tope_min=1, tope_max=B)
                d = armar(caso, "vecinos_competencia", Opciones(gamma_competencia=gamma))
                A = seleccionar(d.caso, k=d.k).indices
                vecinos = vecindad(d.caso.N, d.aristas)
                aristas = aristas_entre(vecinos, A)
                trabajo = trabajo_enumeracion(B, len(A), aristas)
                if trabajo > LIMITE_ENUMERACION:
                    excluidas += 1
                    continue
                h1 = repartir_competencia(d.caso, A, vecinos, gamma, d.topes)
                h2 = busqueda_local(d.caso, A, vecinos, gamma, d.topes, h1.asignacion)
                opt, _ = reparto_optimo_competencia(d.caso, A, vecinos, gamma, d.topes)
                r1 = 1.0 if opt == 0 else h1.utilidad_total / opt
                r2 = 1.0 if opt == 0 else h2.utilidad_total / opt
                filas.append(
                    {
                        "densidad": densidad,
                        "gamma": gamma,
                        "instancia": j,
                        "k": len(A),
                        "B": B,
                        "aristas_A": aristas,
                        "trabajo": trabajo,
                        "V_h1": h1.utilidad_total,
                        "V_h2": h2.utilidad_total,
                        "V_opt": opt,
                        "razon_h1": r1,
                        "razon_h2": r2,
                        "h2_mejora": h2.utilidad_total > h1.utilidad_total,
                        "h1_optimo": abs(h1.utilidad_total - opt) <= MARGEN * max(1.0, abs(opt)),
                        "h2_optimo": abs(h2.utilidad_total - opt) <= MARGEN * max(1.0, abs(opt)),
                        "iteraciones": h2.iteraciones,
                    }
                )
    return filas, excluidas


def resumen_e7(filas, excluidas):
    grupos = [(d, g) for d in DENSIDADES for g in GAMMAS] + [("todas", "todas")]
    resumen = []
    for d, g in grupos:
        sub = [f for f in filas if d == "todas" or (f["densidad"] == d and f["gamma"] == g)]
        if not sub:
            continue
        resumen.append(
            {
                "densidad": d,
                "gamma": g,
                "instancias": len(sub),
                "excluidas_por_limite": excluidas if d == "todas" else "",
                "h2_mejora_a_h1": sum(f["h2_mejora"] for f in sub),
                "h1_optimo": sum(f["h1_optimo"] for f in sub),
                "h2_optimo": sum(f["h2_optimo"] for f in sub),
                "razon_h1_media": statistics.fmean(f["razon_h1"] for f in sub),
                "razon_h1_min": min(f["razon_h1"] for f in sub),
                "razon_h2_media": statistics.fmean(f["razon_h2"] for f in sub),
                "razon_h2_min": min(f["razon_h2"] for f in sub),
                "iteraciones_media": statistics.fmean(f["iteraciones"] for f in sub),
                "iteraciones_max": max(f["iteraciones"] for f in sub),
            }
        )
    return resumen


# ---------- gráficas ----------

AZUL, NARANJA, AGUA = "#257de0", "#f47230", "#00b894"
TEXTO, TEXTO_2 = "#191919", "#666666"


def _plt():
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    plt.rcParams.update(
        {
            "axes.edgecolor": TEXTO_2,
            "axes.labelcolor": TEXTO,
            "xtick.color": TEXTO_2,
            "ytick.color": TEXTO_2,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": "#e5e5e5",
            "font.size": 10,
            "pdf.fonttype": 42,
        }
    )
    return plt


def _guardar(plt, fig, ruta: Path) -> None:
    """Guarda la figura en PNG y en PDF vectorial (sin fecha, para que sea reproducible)."""
    fig.tight_layout()
    fig.savefig(ruta.with_suffix(".png"), dpi=120)
    fig.savefig(ruta.with_suffix(".pdf"), metadata={"CreationDate": None})
    plt.close(fig)


def grafica_tiempo(plt, ruta, titulo, filas, nombre_n, g_desc, g, ajuste):
    a, b, r2, pendiente = ajuste
    ns = [f[nombre_n] for f in filas]
    ts = [f["t_ms"] for f in filas]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.plot(ns, ts, "o", color=AZUL, markersize=8, label="medido (mediana)")
    ax.plot(ns, [a + b * g(f) for f in filas], "-", color=NARANJA, linewidth=2, label=f"ajuste a + b·{g_desc}")
    ax.set_xlabel(nombre_n)
    ax.set_ylabel("tiempo (ms)")
    ax.set_title(f"{titulo}\nR² = {r2:.4f} · pendiente log-log = {pendiente:.2f}", fontsize=10, color=TEXTO)
    ax.legend(frameon=False)
    _guardar(plt, fig, ruta)


def grafica_e6(plt, ruta, filas):
    fig, ejes = plt.subplots(1, 2, figsize=(9, 3.8), sharey=False)
    for ax, modelo in zip(ejes, MODELOS):
        for politica, color in (("uniforme", AZUL), ("concentrada", NARANJA)):
            sub = [f for f in filas if f["modelo"] == modelo and f["politica"] == politica]
            ax.plot([f["q"] for f in sub], [f["utilidad_media"] for f in sub], "-o", color=color, linewidth=2, markersize=6, label=politica)
        ax.set_title(f"modelo {modelo}", fontsize=10, color=TEXTO)
        ax.set_xlabel("q (probabilidad de falla)")
        ax.set_ylabel("utilidad total media")
        ax.legend(frameon=False)
    fig.suptitle("E6: rondas, utilidad contra q (misma matriz de fallas)", fontsize=11, color=TEXTO)
    _guardar(plt, fig, ruta)


def grafica_e7(plt, ruta, resumen):
    grupos = [r for r in resumen if r["densidad"] != "todas"]
    etiquetas = [f"d={r['densidad']}\nγ={r['gamma']}" for r in grupos]
    xs = range(len(grupos))
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ancho = 0.38
    ax.bar([x - ancho / 2 for x in xs], [r["razon_h1_min"] for r in grupos], ancho, color=AZUL, label="H1/óptimo (mínimo)")
    ax.bar([x + ancho / 2 for x in xs], [r["razon_h2_min"] for r in grupos], ancho, color=NARANJA, label="H2/óptimo (mínimo)")
    for x, r in zip(xs, grupos):
        ax.text(x, 1.005, f"{r['h2_mejora_a_h1']}/{r['instancias']}", ha="center", va="bottom", fontsize=8, color=TEXTO_2)
    lo = min(min(r["razon_h1_min"] for r in grupos), 0.9)
    ax.set_ylim(lo - 0.02, 1.04)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(etiquetas, fontsize=8)
    ax.set_ylabel("razón contra el óptimo")
    ax.set_title("E7: competencia, peor razón por grupo (arriba: instancias donde H2 mejora a H1)", fontsize=10, color=TEXTO)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    _guardar(plt, fig, ruta)


# ---------- programa ----------


def info_git(carpeta: Path | None = None) -> dict:
    """Commit del código y si hay cambios sin confirmar fuera de evidencia/ (None si no hay git)."""
    carpeta = carpeta or Path(__file__).resolve().parent
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=carpeta, capture_output=True, text=True, check=True).stdout.strip()
        estado = subprocess.run(
            ["git", "status", "--porcelain", "--", ".", ":(exclude)evidencia"], cwd=carpeta, capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "codigo_modificado": None}
    return {"commit": commit, "codigo_modificado": bool(estado.strip())}


def _leer_argumentos(argv) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validación experimental del proyecto (sección 5).")
    parser.add_argument("--salida", type=Path, default=Path("evidencia/experimentos"))
    parser.add_argument("--semilla", type=int, default=2026)
    parser.add_argument("--repeticiones", type=int, default=5)
    parser.add_argument("--rapido", action="store_true", help="tamaños reducidos y una repetición (pruebas)")
    a = parser.parse_args(argv)
    if a.repeticiones < 1:
        parser.error("--repeticiones debe ser ≥ 1")
    if a.rapido:
        a.repeticiones = 1
    return a


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    a = _leer_argumentos(argv)
    try:
        a.salida.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(f"No se puede escribir en {a.salida}: {error}", file=sys.stderr)
        return 2
    plt = _plt()
    if plt is None:
        print("matplotlib no está instalado: se escriben los CSV y se omiten las gráficas (requirements-experimentos.txt)", file=sys.stderr)
    inicio = time.perf_counter()

    ajustes = []
    for nombre, (experimento, titulo, grado) in EXPERIMENTOS_TIEMPO.items():
        tamanos = TAMANOS[nombre][1 if a.rapido else 0]
        filas, nombre_n, g_desc, g = experimento(tamanos, a.semilla, a.repeticiones)
        for f in filas:
            f["g_n"] = g(f)
        escribir_csv(a.salida / f"{nombre}.csv", filas)
        xs, ts = [g(f) for f in filas], [f["t_ms"] for f in filas]
        a0, b0, r2 = ajustar(xs, ts)
        pendiente = pendiente_loglog([f[nombre_n] for f in filas], ts)
        ajustes.append(
            {"experimento": nombre, "variable": nombre_n, "tamanos": len(filas), "g": g_desc, "a_ms": a0, "b_ms": b0, "R2": r2, "pendiente_loglog": pendiente, "grado_esperado": grado}
        )
        if plt is not None:
            grafica_tiempo(plt, a.salida / nombre, titulo, filas, nombre_n, g_desc, g, (a0, b0, r2, pendiente))
        print(f"{nombre}: {len(filas)} tamaños, R² = {r2:.4f}, pendiente log-log = {pendiente:.2f} (g = {g_desc})")
    escribir_csv(a.salida / "ajustes.csv", ajustes)

    e5 = e5_razon(20 if a.rapido else 200, a.semilla)
    escribir_csv(a.salida / "e5_razon.csv", e5)
    print(
        f"e5_razon: {len(e5)} instancias; base min {min(f['razon_base'] for f in e5):.4f} (cota {COTA_SELECCION:.4f}), "
        f"costos min {min(f['razon_costos'] for f in e5):.4f} (cota {COTA_COSTOS:.4f})"
    )

    e6 = e6_rondas(3 if a.rapido else 20, a.semilla)
    escribir_csv(a.salida / "e6_rondas.csv", e6)
    if plt is not None:
        grafica_e6(plt, a.salida / "e6_rondas", e6)
    print(f"e6_rondas: {len(QS)} valores de q, {len(MODELOS)} modelos")

    e7, excluidas = e7_competencia(3 if a.rapido else 30, a.semilla)
    resumen = resumen_e7(e7, excluidas)
    escribir_csv(a.salida / "e7_competencia.csv", e7)
    escribir_csv(a.salida / "e7_resumen.csv", resumen)
    if plt is not None:
        grafica_e7(plt, a.salida / "e7_competencia", resumen)
    total = resumen[-1]
    print(
        f"e7_competencia: {total['instancias']} instancias ({excluidas} excluidas por el límite); "
        f"H2 mejora a H1 en {total['h2_mejora_a_h1']}; H1/opt media {total['razon_h1_media']:.4f} min {total['razon_h1_min']:.4f}; "
        f"H2/opt media {total['razon_h2_media']:.4f} min {total['razon_h2_min']:.4f}; iteraciones media {total['iteraciones_media']:.2f} max {total['iteraciones_max']}"
    )

    entorno = {
        "python": platform.python_version(),
        "implementacion": platform.python_implementation(),
        "sistema": platform.platform(),
        "procesador": platform.processor(),
        "semilla": a.semilla,
        "repeticiones": a.repeticiones,
        "rapido": a.rapido,
        "matplotlib": None if plt is None else sys.modules["matplotlib"].__version__,
        "duracion_s": round(time.perf_counter() - inicio, 1),
        **info_git(),
    }
    (a.salida / "entorno.json").write_text(json.dumps(entorno, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Experimentos escritos en {a.salida} ({entorno['duracion_s']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
