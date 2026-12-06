"""Regenera la evidencia completa (sección 5 de la especificación, "Evidencia").

- `casos/`: los casos de control, cada uno con `main.py` en un proceso aparte y el mismo
  comando que documenta el README; `casos/indice.csv` guarda el código de cada uno.
- `experimentos/`: `experimentos.py` con la semilla y las repeticiones dadas.
- `tablas_manual/`: tablas LaTeX generadas desde los CSV y desde las trazas.
- `entorno.json` (con el commit del código) y `RESUMEN.md`.

    python reproducir_evidencia.py                      # carpeta temporal
    python reproducir_evidencia.py --salida evidencia/  # versión oficial
"""

import argparse
import csv
import datetime
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import experimentos

RAIZ = Path(__file__).resolve().parent
GENERADOS = ("casos", "experimentos", "tablas_manual", "entorno.json", "RESUMEN.md")
DOCENTE = "casos_ejemplo/entrada_G2_red_15_nodos.json"

# (carpeta, entrada, opciones, código esperado, descripción)
CASOS_CONTROL = (
    ("ejemplo_01", "casos_ejemplo/ejemplo_01.json", ["--verificar"], 0, "caso de la sección 2.6 (formato propio)"),
    ("invalido_01", "casos_ejemplo/invalido_01.json", [], 1, "inválido a propósito (E08)"),
    ("docente", DOCENTE, ["--verificar"], 0, "caso de la docente, salida de la primera entrega"),
    ("docente_variantes", DOCENTE, ["--verificar", "--variantes", "todas"], 0, "caso de la docente con todas las variantes (camino A)"),
    ("monitor_por_ronda", "casos_ejemplo/variantes/", ["--verificar"], 0, "archivos del monitor y control de competencia (camino B)"),
    ("monitor_acumulada", "casos_ejemplo/variantes/", ["--verificar", "--modelo-rondas", "acumulada"], 0, "lo mismo, rondas en el modelo acumulada"),
)

# g(n) de cada experimento de tiempo, en LaTeX.
G_TEX = {
    "t_costos": "$N^3$",
    "t_rondas": "$T$",
    "t_aditivo": "$B$",
    "t_h1": "unidades asignadas",
    "t_h2": r"$(I+1)\cdot B$",
    "e1_reparto": r"$B\log k$",
    "e3_influencia": "$N^2$",
}


# ---------- utilidades ----------


def leer_csv(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def leer_json(ruta: Path):
    return json.loads(ruta.read_text(encoding="utf-8"))


def escribir(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8", newline="\n")


def tex(valor) -> str:
    """Escapa el texto para LaTeX."""
    reemplazos = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(reemplazos.get(c, c) for c in str(valor))


def num(valor, decimales: int = 4) -> str:
    """Número con punto decimal: entero si lo es, si no con `decimales` cifras."""
    if valor is None or valor == "":
        return "--"
    x = float(valor)
    if math.isnan(x):
        return "--"
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.{decimales}f}"


def cient(valor) -> str:
    r"""Notación científica para LaTeX (modo matemático): 4.200\times 10^{-5}."""
    x = float(valor)
    if x == 0:
        return "0"
    exponente = math.floor(math.log10(abs(x)))
    return rf"{x / 10**exponente:.3f}\times 10^{{{exponente}}}"


def tabular(fuente: str, columnas: str, encabezado: list[str], filas: list[list[str]], pie: list[str] | None = None) -> str:
    """Fragmento `tabular` con booktabs; `pie` son líneas que van después de \\midrule."""
    lineas = [f"% Generado por reproducir_evidencia.py desde {fuente}", f"\\begin{{tabular}}{{{columnas}}}", r"\toprule"]
    lineas.append(" & ".join(encabezado) + r" \\")
    lineas.append(r"\midrule")
    lineas += [" & ".join(f) + r" \\" for f in filas]
    if pie:
        lineas.append(r"\midrule")
        lineas += pie
    lineas += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lineas)


def ruta_md(ruta: Path, base: Path) -> str:
    return ruta.relative_to(base).as_posix()


# ---------- casos de control ----------


def comando(entrada: str, salida: str, opciones: list[str]) -> str:
    return " ".join(["python main.py --input", entrada, "--output", salida, *opciones])


def correr_casos(salida: Path, etiqueta_salida: str) -> list[dict]:
    """Ejecuta cada caso de control con main.py y guarda su consola."""
    entorno = dict(os.environ, PYTHONIOENCODING="utf-8")
    indice = []
    for carpeta, entrada, opciones, esperado, descripcion in CASOS_CONTROL:
        destino = salida / "casos" / carpeta
        proceso = subprocess.run(
            [sys.executable, "main.py", "--input", entrada, "--output", str(destino), *opciones],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=entorno,
        )
        escribir(destino / "consola.txt", proceso.stdout + (("\n[stderr]\n" + proceso.stderr) if proceso.stderr else ""))
        indice.append(
            {
                "caso": carpeta,
                "descripcion": descripcion,
                "comando": comando(entrada, f"{etiqueta_salida}/casos/{carpeta}", opciones),
                "codigo": proceso.returncode,
                "codigo_esperado": esperado,
                "coincide": proceso.returncode == esperado,
            }
        )
        print(f"casos/{carpeta}: código {proceso.returncode} (esperado {esperado})")
    experimentos.escribir_csv(salida / "casos" / "indice.csv", indice)
    return indice


def valores_clave(r: dict) -> str:
    """Resumen de una línea de un resultado.json."""
    if r.get("estado") != "ok":
        errores = ", ".join(e.get("codigo", "?") for e in r.get("errores", []))
        return f"{r.get('estado')}: {errores or r.get('detalle', '')}"
    variante = r.get("variante") or "base"
    sel, rep = r.get("seleccion") or {}, r.get("reparto") or {}
    opt = r.get("verificacion_optimo") or {}
    if variante == "base":
        texto = f"S = {{{', '.join(map(str, sel['nodos']))}}}, f = {num(sel['utilidad_conjunta'])}, utilidad = {num(rep['utilidad_total'])}"
        if opt:
            texto += f"; f* = {num(opt['parte2']['f_optimo'])}, reparto óptimo: {'sí' if opt['parte1']['voraz_es_optimo'] else 'no'}"
        return texto
    if variante == "costos":
        presupuesto = r["parametros"].get("W", r["parametros"].get("presupuesto_participacion"))
        texto = f"S = {{{', '.join(map(str, sel['nodos']))}}}, f = {num(sel['utilidad_conjunta'])}, costo = {num(sel['costo_total'])} / {num(presupuesto)}"
        if rep:
            texto += f", utilidad = {num(rep['utilidad_total'])}"
        if opt.get("parte2"):
            texto += f"; f* = {num(opt['parte2']['f_optimo'])}"
        return texto
    if variante == "rondas":
        comp = ", ".join(f"{p} {num(v)}" for p, v in r["comparacion"].items())
        return f"modelo {r['parametros']['modelo_rondas']}: {comp}; ganadora {r['ganadora']}"
    if variante == "vecinos_aditivo":
        texto = f"x = {_asignacion(rep['asignacion'])}, utilidad = {num(rep['utilidad_total'])}"
        if opt.get("parte1"):
            texto += f"; óptimo {num(opt['parte1']['utilidad_optima'])}"
        return texto
    if variante == "vecinos_competencia":
        bl = rep["busqueda_local"]
        texto = (
            f"H1 {_asignacion(rep['h1']['asignacion'])} V = {num(rep['h1']['utilidad_total'])}; "
            f"H2 {_asignacion(rep['asignacion'])} V = {num(rep['utilidad_total'])} ({bl['iteraciones']} {'iteración' if bl['iteraciones'] == 1 else 'iteraciones'})"
        )
        if opt.get("parte1") and opt["parte1"].get("utilidad_optima") is not None:
            texto += f"; óptimo {num(opt['parte1']['utilidad_optima'])}, H1/óptimo {num(opt['parte1']['razon_h1'])}"
        return texto
    return r.get("estado", "")


def _asignacion(x: dict) -> str:
    positivos = [f"{n} = {v}" for n, v in x.items() if v]
    return "{" + ", ".join(positivos) + "}"


def resultados_de(carpeta: Path) -> list[tuple[str, dict]]:
    return [(ruta_md(p.parent, carpeta) or ".", leer_json(p)) for p in sorted(carpeta.rglob("resultado.json"))]


# ---------- tablas ----------


def tablas_tiempo(exp: Path, destino: Path) -> list[Path]:
    ajustes = {a["experimento"]: a for a in leer_csv(exp / "ajustes.csv")}
    escritas = []
    for nombre, (_, titulo, grado) in experimentos.EXPERIMENTOS_TIEMPO.items():
        a = ajustes[nombre]
        filas = [[num(f[a["variable"]]), num(f["t_ms"]), num(f["g_n"], 2)] for f in leer_csv(exp / f"{nombre}.csv")]
        pie = [
            rf"\multicolumn{{3}}{{l}}{{$t = a + b\cdot g(n)$: $a = {num(a['a_ms'])}$ ms, $b = {cient(a['b_ms'])}$ ms}} \\",
            rf"\multicolumn{{3}}{{l}}{{$R^2 = {num(a['R2'])}$, pendiente log-log $= {float(a['pendiente_loglog']):.2f}$ (esperada {grado})}} \\",
        ]
        ruta = destino / f"tiempos_{nombre}.tex"
        escribir(ruta, tabular(f"experimentos/{nombre}.csv y ajustes.csv ({tex(titulo)})", "rrr", [f"${a['variable']}$", "tiempo mediano (ms)", f"$g(n)$ = {G_TEX[nombre]}"], filas, pie))
        escritas.append(ruta)
    filas = [
        [tex(n), f"${a['variable']}$", G_TEX[n], a["tamanos"], num(a["a_ms"]), f"${cient(a['b_ms'])}$", num(a["R2"]), f"{float(a['pendiente_loglog']):.2f}", a["grado_esperado"]]
        for n, a in ajustes.items()
    ]
    ruta = destino / "ajustes.tex"
    escribir(ruta, tabular("experimentos/ajustes.csv", "llrrrrrrr", ["experimento", "$n$", "$g(n)$", "tamaños", "$a$ (ms)", "$b$ (ms)", "$R^2$", "pendiente", "esperada"], filas))
    return escritas + [ruta]


def resumen_e5(exp: Path) -> list[dict]:
    filas = leer_csv(exp / "e5_razon.csv")
    salida = []
    for nombre, columna, cota in (("selección base", "razon_base", experimentos.COTA_SELECCION), ("costos", "razon_costos", experimentos.COTA_COSTOS)):
        razones = [float(f[columna]) for f in filas]
        salida.append(
            {"algoritmo": nombre, "instancias": len(razones), "media": sum(razones) / len(razones), "minimo": min(razones), "cota": cota, "cumplen": sum(r >= cota - 1e-9 for r in razones)}
        )
    return salida


def tabla_e5(exp: Path, destino: Path) -> Path:
    filas = [[tex(r["algoritmo"]), str(r["instancias"]), num(r["media"]), num(r["minimo"]), num(r["cota"]), f"{r['cumplen']}/{r['instancias']}"] for r in resumen_e5(exp)]
    ruta = destino / "e5_razon.tex"
    escribir(ruta, tabular("experimentos/e5_razon.csv", "lrrrrr", ["algoritmo", "instancias", "razón media", "razón mínima", "cota", "cumplen"], filas))
    return ruta


def tabla_e6(exp: Path, destino: Path) -> Path:
    filas_csv = leer_csv(exp / "e6_rondas.csv")
    por = {(f["modelo"], f["q"], f["politica"]): f for f in filas_csv}
    qs = sorted({f["q"] for f in filas_csv}, key=float)
    filas = []
    for q in qs:
        fila = [num(q, 1)]
        for modelo in experimentos.MODELOS:
            u, c = por[(modelo, q, "uniforme")], por[(modelo, q, "concentrada")]
            fila += [num(u["utilidad_media"], 2), num(c["utilidad_media"], 2), f"{u['ganadas']}/{c['ganadas']}/{u['empates']}"]
        filas.append(fila)
    encabezado = [
        "$q$",
        r"\multicolumn{3}{c}{por\_ronda}",
        r"\multicolumn{3}{c}{acumulada}",
    ]
    lineas = tabular("experimentos/e6_rondas.csv", "rrrrrrr", ["$q$", "uniforme", "concentrada", "U/C/E", "uniforme", "concentrada", "U/C/E"], filas).split("\n")
    # Encabezado de dos niveles: modelo sobre las tres columnas de cada uno.
    i = lineas.index(r"\toprule") + 1
    lineas[i:i] = [" & ".join(["", *encabezado[1:]]) + r" \\", r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}"]
    j = lineas.index(r"\bottomrule") + 1
    nota = f"U/C/E: instancias (de {filas_csv[0]['instancias']}) en que gana estrictamente la uniforme, la concentrada, o empatan."
    lineas[j:j] = [r"\multicolumn{7}{l}{\footnotesize " + nota + r"} \\"]
    ruta = destino / "e6_rondas.tex"
    escribir(ruta, "\n".join(lineas))
    return ruta


def _fila_e7(r: dict, con_grupo: bool) -> list[str]:
    fila = [num(r["densidad"], 1), num(r["gamma"], 1)] if con_grupo else []
    return fila + [
        r["instancias"],
        r["h2_mejora_a_h1"],
        r["h1_optimo"],
        r["h2_optimo"],
        num(r["razon_h1_media"]),
        num(r["razon_h1_min"]),
        num(r["razon_h2_media"]),
        num(r["razon_h2_min"]),
        num(r["iteraciones_media"], 2),
        r["iteraciones_max"],
    ]


COLUMNAS_E7 = ["inst.", "H2 $>$ H1", "H1 ópt.", "H2 ópt.", "H1/ópt. media", "H1/ópt. mín.", "H2/ópt. media", "H2/ópt. mín.", "$I$ media", "$I$ máx."]


def tablas_e7(exp: Path, destino: Path) -> list[Path]:
    resumen = leer_csv(exp / "e7_resumen.csv")
    total = resumen[-1]
    rg = destino / "e7_global.tex"
    pie = [rf"\multicolumn{{10}}{{l}}{{Excluidas por el límite de trabajo: {total['excluidas_por_limite']}}} \\"]
    escribir(rg, tabular("experimentos/e7_resumen.csv (fila total)", "r" * 10, COLUMNAS_E7, [_fila_e7(total, False)], pie))
    rgr = destino / "e7_grupos.tex"
    escribir(rgr, tabular("experimentos/e7_resumen.csv (por grupo)", "r" * 12, ["densidad", r"$\gamma$", *COLUMNAS_E7], [_fila_e7(r, True) for r in resumen[:-1]]))
    return [rg, rgr]


def _nodos(lista) -> str:
    return tex(", ".join(map(str, lista))) if lista else "--"


def tablas_trazas(casos: Path, destino: Path) -> list[Path]:
    escritas = []

    def guardar(nombre, fuente, columnas, encabezado, filas, pie=None):
        ruta = destino / nombre
        escribir(ruta, tabular(fuente, columnas, encabezado, filas, pie))
        escritas.append(ruta)

    # Caso de la docente, salida de la primera entrega.
    fuente = "casos/docente/entrada_G2_red_15_nodos/traza.json"
    t = leer_json(casos / "docente" / "entrada_G2_red_15_nodos" / "traza.json")
    guardar(
        "traza_docente_seleccion.tex",
        fuente + " (seleccion)",
        "rlrr",
        ["paso", "elegido", "ganancia marginal", "$f$ acumulada"],
        [[str(p["paso"]), tex(p["elegido"]), num(p["ganancia"]), num(p["utilidad_acumulada"])] for p in t["seleccion"]],
    )
    guardar(
        "traza_docente_reparto.tex",
        fuente + " (reparto)",
        "rlrrr",
        ["unidad", "nodo", "ganancia", "$x$ nuevo", "utilidad acumulada"],
        [[str(p["unidad"]), tex(p["asignada_a"]), num(p["ganancia"]), str(p["x_nuevo"]), num(p["utilidad_acumulada"])] for p in t["reparto"]],
    )

    # variante_1: voraz por razón con costos.
    fuente = "casos/monitor_por_ronda/variante_1/traza.json"
    t = leer_json(casos / "monitor_por_ronda" / "variante_1" / "traza.json")
    guardar(
        "traza_variante_1.tex",
        fuente,
        "rlrrlrr",
        ["paso", "elegido", "razón", "costo", "agregado", "gastado", "$f$ acumulada"],
        [
            [str(p["paso"]), tex(p["elegido"]), num(p["razon"]), num(p["costo"]), "sí" if p["agregado"] else "no", num(p["gastado"]), num(p["utilidad_acumulada"])]
            for p in t["seleccion"]
            if "paso" in p
        ],
        [
            rf"\multicolumn{{7}}{{l}}{{Mejor nodo individual: {tex(c['mejor_individual'])} con $f = {num(c['f_individual'])}$; "
            rf"por razón $f = {num(c['f_razon'])}$; gana {'la selección por razón' if c['ganador'] == 'razon' else 'el mejor individual'}}} \\"
            for c in t["seleccion"]
            if "ganador" in c
        ],
    )

    # variante_2: por política y ronda, en los dos modelos.
    for modelo in experimentos.MODELOS:
        fuente = f"casos/monitor_{modelo}/variante_2/traza.json"
        t = leer_json(casos / f"monitor_{modelo}" / "variante_2" / "traza.json")
        filas = []
        for politica in t["rondas"]:
            for r in politica["rondas"]:
                filas.append(
                    [
                        tex(politica["politica"]),
                        str(r["ronda"]),
                        num(r["asignado"]),
                        num(r["disponible"]),
                        _nodos(r["fallan"]),
                        _nodos([p["elegido"] for p in r["seleccion"]]),
                        str(len(r["reparto"])),
                        num(r["utilidad_ronda"]),
                        num(r["sobrante"]),
                    ]
                )
        guardar(
            f"traza_variante_2_{modelo}.tex",
            fuente,
            "lrrrllrrr",
            ["política", "ronda", "asignado", "disponible", "fallan", "seleccionados", "unidades", "utilidad", "sobrante"],
            filas,
        )

    # variante_3, subcaso aditivo.
    fuente = "casos/monitor_por_ronda/variante_3/aditivo/traza.json"
    t = leer_json(casos / "monitor_por_ronda" / "variante_3" / "aditivo" / "traza.json")
    guardar(
        "traza_variante_3_aditivo.tex",
        fuente,
        "rlrrr",
        ["unidad", "nodo", "ganancia", "$x$ nuevo", "utilidad acumulada"],
        [[str(p["unidad"]), tex(p["asignada_a"]), num(p["ganancia"]), str(p["x_nuevo"]), num(p["utilidad_acumulada"])] for p in t["reparto"]],
    )

    # Competencia: H1 por unidad y búsqueda local.
    for nombre, partes in (("traza_variante_3_competencia.tex", ("variante_3", "competencia")), ("traza_control_competencia.tex", ("control_competencia",))):
        carpeta = casos.joinpath("monitor_por_ronda", *partes)
        fuente = ruta_md(carpeta / "traza.json", casos.parent)
        t = leer_json(carpeta / "traza.json")
        filas = [["H1", f"unidad {p['unidad']}", f"a {tex(p['asignada_a'])}", num(p["ganancia"]), num(p["utilidad_acumulada"])] for p in t["reparto"]]
        for p in t["busqueda_local"]:
            m = p["movimiento"]
            if m is None:
                descripcion = "sin movimiento que mejore"
            else:
                detalle = ", ".join(f"{k} {v}" for k, v in m.items() if k != "tipo")
                descripcion = f"{m['tipo']} ({detalle})"
            filas.append(["H2", f"iteración {p['iteracion']}", tex(descripcion), f"{p['evaluados']} evaluados", num(p["V"])])
        guardar(nombre, fuente, "lllrr", ["etapa", "paso", "decisión", "ganancia / evaluados", "$V$"], filas)
    return escritas


# ---------- resumen ----------


def escribir_resumen(salida: Path, entorno: dict, indice: list[dict], tablas: list[Path]) -> None:
    exp = salida / "experimentos"
    L = ["# Resumen de la evidencia", ""]
    L += [
        "Generado por `reproducir_evidencia.py`. Las cifras salen de los CSV de `experimentos/` y de los `resultado.json` de `casos/`.",
        "",
        "## Entorno",
        "",
        f"- Commit del código: `{entorno.get('commit')}` (cambios sin confirmar fuera de `evidencia/`: {entorno.get('codigo_modificado')})",
        f"- Python {entorno.get('python')} ({entorno.get('implementacion')}), {entorno.get('sistema')}",
        f"- Semilla {entorno.get('semilla')}, {entorno.get('repeticiones')} repeticiones, matplotlib {entorno.get('matplotlib')}",
        f"- Fecha de la corrida: {entorno.get('fecha')}",
        "",
        "## Casos de control",
        "",
        "Cada caso se ejecutó con el comando indicado (desde la raíz del repositorio). `casos/indice.csv` tiene lo mismo en CSV.",
        "",
    ]
    fallos = [c for c in indice if not c["coincide"]]
    if fallos:
        L += [f"**ATENCIÓN:** {len(fallos)} caso(s) no dieron el código esperado: {', '.join(c['caso'] for c in fallos)}.", ""]
    for c in indice:
        L += [f"### `casos/{c['caso']}`: {c['descripcion']}", "", "```", c["comando"], "```", "", f"Código de salida {c['codigo']} (esperado {c['codigo_esperado']}).", ""]
        for rel, r in resultados_de(salida / "casos" / c["caso"]):
            L.append(f"- `{rel}`: {valores_clave(r)}")
        L.append("")

    L += ["## Experimentos", "", "### Tiempo contra tamaño (ajuste t = a + b·g(n))", "", "| Experimento | n | g(n) | tamaños | R² | pendiente log-log | esperada | gráfica | tabla |", "|---|---|---|---|---|---|---|---|---|"]
    for a in leer_csv(exp / "ajustes.csv"):
        n = a["experimento"]
        L.append(
            f"| {n} | {a['variable']} | {a['g']} | {a['tamanos']} | {num(a['R2'])} | {float(a['pendiente_loglog']):.2f} | {a['grado_esperado']} "
            f"| `experimentos/{n}.png`, `.pdf` | `tablas_manual/tiempos_{n}.tex` |"
        )
    L += ["", "Todos los ajustes: `tablas_manual/ajustes.tex`.", "", "### E5: razón contra el óptimo", "", "| Algoritmo | instancias | media | mínimo | cota | cumplen |", "|---|---|---|---|---|---|"]
    for r in resumen_e5(exp):
        L.append(f"| {r['algoritmo']} | {r['instancias']} | {num(r['media'])} | {num(r['minimo'])} | {num(r['cota'])} | {r['cumplen']}/{r['instancias']} |")
    L += ["", "Tabla: `tablas_manual/e5_razon.tex`.", "", "### E6: rondas contra q", "", "| modelo | q | uniforme (media) | concentrada (media) | gana la uniforme | gana la concentrada | empates |", "|---|---|---|---|---|---|---|"]
    e6 = leer_csv(exp / "e6_rondas.csv")
    por = {(f["modelo"], f["q"], f["politica"]): f for f in e6}
    for modelo in experimentos.MODELOS:
        for q in sorted({f["q"] for f in e6}, key=float):
            u, c = por[(modelo, q, "uniforme")], por[(modelo, q, "concentrada")]
            L.append(f"| {modelo} | {q} | {num(u['utilidad_media'], 2)} | {num(c['utilidad_media'], 2)} | {u['ganadas']}/{u['instancias']} | {c['ganadas']}/{c['instancias']} | {u['empates']}/{u['instancias']} |")
    L += ["", "Gráfica: `experimentos/e6_rondas.png`, `.pdf`. Tabla: `tablas_manual/e6_rondas.tex`.", "", "### E7: calidad de la competencia (H1 y H2 contra el óptimo por enumeración)", ""]
    e7 = leer_csv(exp / "e7_resumen.csv")
    t = e7[-1]
    L += [
        f"- Instancias: {t['instancias']} ({t['excluidas_por_limite']} excluidas por el límite de trabajo).",
        f"- H2 mejora a H1 en {t['h2_mejora_a_h1']}; alcanzan el óptimo H1 en {t['h1_optimo']} y H2 en {t['h2_optimo']}.",
        f"- H1/óptimo: media {num(t['razon_h1_media'])}, mínimo {num(t['razon_h1_min'])}.",
        f"- H2/óptimo: media {num(t['razon_h2_media'])}, mínimo {num(t['razon_h2_min'])}.",
        f"- Iteraciones de la búsqueda local: media {num(t['iteraciones_media'], 2)}, máximo {t['iteraciones_max']}.",
        "",
        "| densidad | γ | instancias | H2 > H1 | H1/ópt. mín. | H2/ópt. mín. |",
        "|---|---|---|---|---|---|",
    ]
    for r in e7[:-1]:
        L.append(f"| {r['densidad']} | {r['gamma']} | {r['instancias']} | {r['h2_mejora_a_h1']} | {num(r['razon_h1_min'])} | {num(r['razon_h2_min'])} |")
    L += ["", "Gráfica: `experimentos/e7_competencia.png`, `.pdf`. Tablas: `tablas_manual/e7_global.tex`, `tablas_manual/e7_grupos.tex`.", ""]

    graficas = sorted(p for p in exp.iterdir() if p.suffix in (".png", ".pdf"))
    L += ["## Archivos", "", "### Gráficas", ""]
    L += [f"- `{ruta_md(p, salida)}`" for p in graficas] or ["- (sin gráficas: matplotlib no está instalado)"]
    L += ["", "### Tablas LaTeX (`booktabs`, para `\\input`)", ""]
    L += [f"- `{ruta_md(p, salida)}`" for p in tablas]
    L += ["", "### Datos", ""]
    L += [f"- `{ruta_md(p, salida)}`" for p in sorted(exp.glob("*.csv"))]
    L += ["- `casos/indice.csv`", ""]
    escribir(salida / "RESUMEN.md", "\n".join(L))


# ---------- programa ----------


def _leer_argumentos(argv) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Regenera la evidencia completa (sección 5 de la especificación).")
    parser.add_argument("--salida", type=Path, default=None, help="por defecto, una carpeta temporal nueva")
    parser.add_argument("--semilla", type=int, default=2026)
    parser.add_argument("--repeticiones", type=int, default=5)
    parser.add_argument("--rapido", action="store_true", help="experimentos reducidos (pruebas)")
    a = parser.parse_args(argv)
    if a.repeticiones < 1:
        parser.error("--repeticiones debe ser ≥ 1")
    return a


def limpiar(salida: Path) -> None:
    for nombre in GENERADOS:
        ruta = salida / nombre
        if ruta.is_dir():
            shutil.rmtree(ruta)
        elif ruta.exists():
            ruta.unlink()


def main(argv=None) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    a = _leer_argumentos(argv)
    etiqueta = a.salida.as_posix().rstrip("/") if a.salida else None
    salida = (a.salida or Path(tempfile.mkdtemp(prefix="evidencia_"))).resolve()
    try:
        salida.mkdir(parents=True, exist_ok=True)
        limpiar(salida)
    except OSError as error:
        print(f"No se puede escribir en {salida}: {error}", file=sys.stderr)
        return 2
    print(f"Evidencia en {salida}")

    indice = correr_casos(salida, etiqueta or salida.as_posix())

    argumentos = ["--salida", str(salida / "experimentos"), "--semilla", str(a.semilla), "--repeticiones", str(a.repeticiones)]
    codigo = experimentos.main(argumentos + (["--rapido"] if a.rapido else []))
    if codigo != 0:
        return codigo

    exp, destino = salida / "experimentos", salida / "tablas_manual"
    tablas = tablas_tiempo(exp, destino) + [tabla_e5(exp, destino), tabla_e6(exp, destino)] + tablas_e7(exp, destino) + tablas_trazas(salida / "casos", destino)
    print(f"tablas_manual: {len(tablas)} tablas")

    entorno = leer_json(exp / "entorno.json")
    entorno.pop("duracion_s", None)
    entorno["fecha"] = datetime.date.today().isoformat()
    escribir(salida / "entorno.json", json.dumps(entorno, indent=2, ensure_ascii=False) + "\n")
    escribir_resumen(salida, entorno, indice, tablas)

    fallos = [c["caso"] for c in indice if not c["coincide"]]
    if fallos:
        print(f"Casos con un código distinto del esperado: {', '.join(fallos)}", file=sys.stderr)
        return 1
    print(f"Evidencia completa en {salida} (RESUMEN.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
