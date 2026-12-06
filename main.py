"""CLI: recorre casos, ejecuta, escribe salidas."""

import argparse
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from src.exactos import (
    COTA_SELECCION,
    cabe_dp,
    cabe_fuerza_bruta,
    razon_seleccion,
    reparto_optimo,
    seleccion_optima,
    voraz_coincide,
)
from src.formato_variante import ArchivoVariante
from src.lector import leer_entrada
from src.reparto import repartir
from src.rondas import MODELOS, POLITICAS
from src.salida import (
    COLUMNAS_RESUMEN,
    escribir_caso,
    escribir_resumen,
    fila_resumen,
    nombres_carpetas,
    redondear,
    sanitizar,
)
from src.salida_variantes import (
    COLUMNAS_VARIANTES,
    GARANTIAS,
    Contexto,
    consola_base,
    fila_base,
    invalido,
    no_aplica,
    parametros_camino_a,
    resolver,
)
from src.seleccion import seleccionar
from src.variantes import VARIANTES_CAMINO_A, Opciones, armar_camino_a

SALIDA_OK = 0
SALIDA_CASOS_CON_FALLOS = 1
SALIDA_ERROR_DE_USO = 2


def _entero_positivo(texto: str) -> int:
    valor = int(texto)
    if valor < 1:
        raise argparse.ArgumentTypeError("debe ser un entero positivo")
    return valor


def _entero_no_negativo(texto: str) -> int:
    valor = int(texto)
    if valor < 0:
        raise argparse.ArgumentTypeError("debe ser un entero mayor o igual que 0")
    return valor


def _real_01(texto: str) -> float:
    try:
        valor = float(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{texto!r} no es un número") from None
    if not 0 <= valor <= 1:
        raise argparse.ArgumentTypeError("debe estar en [0, 1]")
    return valor


def _lista_variantes(texto: str) -> tuple[str, ...]:
    """`todas` o una lista separada por comas; `base` se acepta y se ignora (siempre se ejecuta)."""
    nombres = [parte.strip() for parte in texto.split(",") if parte.strip()]
    if nombres == ["todas"]:
        return VARIANTES_CAMINO_A
    desconocidas = [n for n in nombres if n not in VARIANTES_CAMINO_A and n != "base"]
    if not nombres or desconocidas:
        validas = ", ".join(("todas", "base") + VARIANTES_CAMINO_A)
        raise argparse.ArgumentTypeError(f"variante desconocida {', '.join(desconocidas) or texto!r}; válidas: {validas}")
    return tuple(v for v in VARIANTES_CAMINO_A if v in nombres)


def _leer_argumentos(argv) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Proyecto Red: selección de nodos y reparto de presupuesto.")
    parser.add_argument("--input", required=True, type=Path, help="archivo .json o carpeta con casos")
    parser.add_argument("--output", required=True, type=Path, help="carpeta de resultados")
    parser.add_argument("--verificar", action="store_true", help="compara contra los algoritmos exactos")
    parser.add_argument("--traza", choices=("completa", "resumen", "ninguna"), default="completa")
    parser.add_argument("--repeticiones", type=_entero_positivo, default=5)
    parser.add_argument("--recursivo", action="store_true", help="recorre también las subcarpetas de --input")
    variantes = parser.add_argument_group("variantes (sección 3.5)")
    variantes.add_argument("--variantes", type=_lista_variantes, default=None, help="todas o lista separada por comas")
    por_defecto = Opciones()
    variantes.add_argument("--q", type=_real_01, default=por_defecto.q)
    variantes.add_argument("--politica", choices=POLITICAS + ("todas",), default=por_defecto.politica)
    variantes.add_argument("--modelo-rondas", choices=MODELOS, default=por_defecto.modelo_rondas)
    variantes.add_argument("--gamma-aditivo", type=_real_01, default=por_defecto.gamma_aditivo)
    variantes.add_argument("--gamma-competencia", type=_real_01, default=por_defecto.gamma_competencia)
    variantes.add_argument("--semilla", type=int, default=por_defecto.semilla)
    variantes.add_argument("--limite-trabajo", type=_entero_no_negativo, default=por_defecto.limite_trabajo)
    return parser.parse_args(argv)


def _opciones_variantes(opciones) -> Opciones:
    return Opciones(
        q=opciones.q,
        politica=opciones.politica,
        modelo_rondas=opciones.modelo_rondas,
        gamma_aditivo=opciones.gamma_aditivo,
        gamma_competencia=opciones.gamma_competencia,
        semilla=opciones.semilla,
        limite_trabajo=opciones.limite_trabajo,
    )


def _listar_casos(entrada: Path, recursivo: bool = False) -> list[tuple[Path, str]]:
    """Devuelve `(ruta, nombre)`: el nombre es el del archivo sin `.json` o, con
    `--recursivo`, su ruta relativa a `entrada` sin `.json`, separada por `/`."""
    if entrada.is_file():
        return [(entrada, entrada.stem)]
    if not recursivo:
        # Solo el primer nivel: las subcarpetas de la entrada se ignoran.
        archivos = [ruta for ruta in entrada.iterdir() if ruta.is_file() and ruta.suffix.lower() == ".json"]
        archivos.sort(key=lambda ruta: (ruta.name.casefold(), ruta.name))
        return [(ruta, ruta.stem) for ruta in archivos]
    relativas = [
        ruta.relative_to(entrada)
        for ruta in entrada.rglob("*")
        if ruta.is_file() and ruta.suffix.lower() == ".json"
    ]
    relativas.sort(key=lambda r: (r.as_posix().casefold(), r.as_posix()))
    return [(entrada / r, r.with_name(r.stem).as_posix()) for r in relativas]


def _medir(caso, repeticiones: int):
    """Ejecuta sin traza `repeticiones` veces; devuelve los resultados y las medianas en ms."""
    seleccion_ms, reparto_ms, total_ms = [], [], []
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        seleccion = seleccionar(caso)
        intermedio = time.perf_counter()
        reparto = repartir(caso, seleccion.indices)
        fin = time.perf_counter()
        seleccion_ms.append((intermedio - inicio) * 1000)
        reparto_ms.append((fin - intermedio) * 1000)
        total_ms.append((fin - inicio) * 1000)
    tiempos = {
        "seleccion": round(statistics.median(seleccion_ms), 6),
        "reparto": round(statistics.median(reparto_ms), 6),
        "total": round(statistics.median(total_ms), 6),
        "repeticiones": repeticiones,
        "estadistico": "mediana",
    }
    return seleccion, reparto, tiempos


def _generar_traza(caso, modo: str) -> dict | None:
    if modo == "ninguna":
        return None
    traza_seleccion: list = []
    traza_reparto: list = []
    seleccion = seleccionar(caso, traza_seleccion, resumen=modo == "resumen")
    repartir(caso, seleccion.indices, traza_reparto)
    return {"seleccion": traza_seleccion, "reparto": traza_reparto}


def _verificar_optimo(caso, seleccion, reparto) -> dict:
    return {"parte2": _verificar_seleccion(caso, seleccion), "parte1": _verificar_reparto(caso, seleccion, reparto)}


def _verificar_seleccion(caso, seleccion) -> dict:
    if not cabe_fuerza_bruta(caso):
        return {"omitida": True, "motivo": "C(N, k) supera 10^6 subconjuntos"}
    f_optimo = seleccion_optima(caso)
    razon = razon_seleccion(seleccion.utilidad_conjunta, f_optimo)
    return {"f_optimo": f_optimo, "razon": razon, "cumple_cota_1_menos_1_e": razon >= COTA_SELECCION}


def _verificar_reparto(caso, seleccion, reparto) -> dict:
    if not cabe_dp(caso):
        return {"omitida": True, "motivo": "k·B² supera 10^7"}
    optimo = reparto_optimo(caso, seleccion.indices)
    return {"utilidad_optima": optimo, "voraz_es_optimo": voraz_coincide(reparto.utilidad_total, optimo)}


def _verificar_restricciones(caso, seleccion, reparto, docente: bool) -> dict:
    indices = seleccion.indices
    restricciones = {
        "seleccion_tiene_k_nodos": len(indices) == caso.k,
        "seleccion_sin_repetidos": len(set(indices)) == len(indices),
        "suma_asignacion_menor_igual_B": sum(reparto.asignacion.values()) <= caso.B,
        "asignacion_solo_a_seleccionados": set(reparto.asignacion) <= set(indices),
        "asignaciones_no_negativas": all(x >= 0 for x in reparto.asignacion.values()),
    }
    if docente:
        restricciones["asignacion_respeta_topes"] = all(
            x <= caso.nodos[i].utilidad.tope for i, x in reparto.asignacion.items()
        )
    return restricciones


def _resolver(leido, opciones, detalles: dict | None = None) -> tuple[dict, dict | None]:
    """Resuelve un caso válido y devuelve el contenido de `resultado.json` y de `traza.json`.

    Si se pasa `detalles`, guarda en él la razón del reparto contra la DP sin redondear
    (`razon_reparto`, columna de `resumen.csv` con las variantes, sección 4.5).
    """
    caso = leido.caso
    docente = leido.formato == "docente"
    seleccion, reparto, tiempos = _medir(caso, opciones.repeticiones)
    traza = _generar_traza(caso, opciones.traza)
    verificacion = _verificar_optimo(caso, seleccion, reparto) if opciones.verificar else None
    if detalles is not None and verificacion is not None and "omitida" not in verificacion["parte1"]:
        optimo = verificacion["parte1"]["utilidad_optima"]
        detalles["razon_reparto"] = 1.0 if optimo == 0 else reparto.utilidad_total / optimo
    encabezado = {"caso": leido.nombre, "estado": "ok"}
    if docente:
        encabezado["formato"] = "docente"
    resultado = redondear(
        {
            **encabezado,
            "parametros": {"N": caso.N, "k": caso.k, "B": caso.B, "universo": None if docente else caso.universo},
            "seleccion": {
                "nodos": [caso.nodos[i].id for i in seleccion.indices],
                "utilidad_conjunta": seleccion.utilidad_conjunta,
            },
            "reparto": {
                "asignacion": {str(caso.nodos[i].id): x for i, x in reparto.asignacion.items()},
                "utilidad_total": reparto.utilidad_total,
                "presupuesto_usado": reparto.presupuesto_usado,
                "presupuesto_sin_usar": reparto.presupuesto_sin_usar,
            },
            "verificacion_restricciones": _verificar_restricciones(caso, seleccion, reparto, docente),
            "verificacion_optimo": verificacion,
        }
    )
    if docente:
        resultado["campos_no_usados"] = leido.campos_no_usados
    resultado["tiempos_ms"] = tiempos
    return resultado, redondear(traza)


@dataclass
class Procesado:
    """Lo que deja un archivo: sus filas de `resumen.csv` en los dos encabezados (el de
    la sección 4.3 y el de las variantes, sección 4.5), cuántos casos cuenta la línea
    final, cuántos se resolvieron y si algo quedó inválido o con error (código 1)."""

    filas: list = field(default_factory=list)
    filas_variantes: list = field(default_factory=list)
    casos: int = 1
    resueltos: int = 0
    fallos: bool = False
    es_variante: bool = False


def _errores(lista) -> list[dict]:
    return [{"codigo": e.codigo, "detalle": e.detalle} for e in lista]


def _error_interno(error: Exception) -> list[dict]:
    return [{"codigo": "INTERNO", "detalle": f"{type(error).__name__}: {error}"}]


def _columnas(parametros) -> dict:
    parametros = parametros or {}
    return {clave: parametros.get(clave) for clave in ("N", "k", "B", "universo")}


def _escribir_error(carpeta: Path, contenido: dict) -> None:
    try:
        escribir_caso(carpeta, contenido)
    except OSError as error_escritura:
        print(f"  No se pudo escribir el resultado: {error_escritura}", file=sys.stderr)


def _procesar(ruta: Path, salida: Path, carpeta: str, opciones, opciones_variantes: Opciones) -> Procesado:
    """Procesa un archivo sin dejar escapar sus errores."""
    nombre, parametros = ruta.stem, {}
    try:
        leido = leer_entrada(ruta, opciones_variantes)
        if isinstance(leido, ArchivoVariante):
            return _procesar_archivo_variante(leido, salida, carpeta, opciones)
        nombre, parametros = leido.nombre, leido.parametros
        if opciones.variantes is not None:
            return _procesar_camino_a(leido, salida, carpeta, opciones, opciones_variantes)
        return _procesar_base(leido, salida, carpeta, opciones)
    except Exception as error:
        errores = _error_interno(error)
        _informar(carpeta, "error", errores)
        _escribir_error(salida / carpeta, {"caso": nombre, "estado": "error", "errores": errores})
        fila = {"caso": carpeta, "estado": "error", **_columnas(parametros)}
        return Procesado([fila], [{**fila, "variante": "base"}], fallos=True)


def _procesar_base(leido, salida: Path, carpeta: str, opciones) -> Procesado:
    """Solución base sin `--variantes`: la salida de la primera entrega."""
    if leido.errores:
        errores = _errores(leido.errores)
        escribir_caso(salida / carpeta, {"caso": leido.nombre, "estado": "invalido", "errores": errores})
        _informar(carpeta, "invalido", errores)
        fila = {"caso": carpeta, "estado": "invalido", **_columnas(leido.parametros)}
        return Procesado([fila], [{**fila, "variante": "base"}], fallos=True)

    detalles: dict = {}
    resultado, traza = _resolver(leido, opciones, detalles)
    escribir_caso(salida / carpeta, resultado, traza)
    _informar(carpeta, "ok")
    return Procesado(
        [fila_resumen(carpeta, resultado)],
        [fila_base(carpeta, resultado, detalles.get("razon_reparto"))],
        resueltos=1,
    )


def _como_base(resultado: dict) -> dict:
    """Agrega `variante` después de `estado` (o de `formato`) y `garantia` antes de `tiempos_ms`."""
    despues = "formato" if "formato" in resultado else "estado"
    nuevo = {}
    for clave, valor in resultado.items():
        if clave == "tiempos_ms":
            nuevo["garantia"] = dict(GARANTIAS["base"])
        nuevo[clave] = valor
        if clave == despues:
            nuevo["variante"] = "base"
    return nuevo


def _procesar_camino_a(leido, salida: Path, carpeta: str, opciones, opciones_variantes: Opciones) -> Procesado:
    """Camino A (sección 4.5): `base` y cada variante pedida, cada una en su subcarpeta."""
    destino = salida / carpeta
    procesado = Procesado()
    if leido.errores:
        errores = _errores(leido.errores)
        escribir_caso(destino / "base", {"caso": leido.nombre, "estado": "invalido", "variante": "base", "errores": errores})
        _informar(carpeta, "invalido", errores)
        procesado.filas_variantes.append({"caso": carpeta, "variante": "base", "estado": "invalido", **_columnas(leido.parametros)})
        procesado.fallos = True
    else:
        detalles: dict = {}
        resultado, traza = _resolver(leido, opciones, detalles)
        resultado = _como_base(resultado)
        escribir_caso(destino / "base", resultado, traza)
        _informar(carpeta, "ok")
        _imprimir(consola_base(carpeta, resultado))
        procesado.filas_variantes.append(fila_base(carpeta, resultado, detalles.get("razon_reparto")))

    for armada in armar_camino_a(leido, opciones.variantes, opciones_variantes):
        variante = armada.variante
        encabezado = {"caso": leido.nombre, "estado": armada.estado, "variante": variante}
        fila = {"caso": carpeta, "variante": variante, "estado": armada.estado, **_columnas(leido.parametros)}
        try:
            if armada.estado == "no_aplica":
                resultado, lineas = no_aplica(encabezado, armada.motivo, carpeta, variante)
                escribir_caso(destino / variante, resultado)
                filas = [fila]
            elif armada.estado == "invalido":
                resultado, lineas = invalido(encabezado, _errores(armada.errores), carpeta, variante)
                escribir_caso(destino / variante, resultado)
                filas = [fila]
                procesado.fallos = True
            else:
                contexto = Contexto(
                    etiqueta=carpeta,
                    encabezado={"caso": leido.nombre, "estado": "ok", "formato": "docente", "variante": variante},
                    parametros=parametros_camino_a(armada.datos, leido.caso),
                    verificar=opciones.verificar,
                    limite=opciones.limite_trabajo,
                    repeticiones=opciones.repeticiones,
                    traza=opciones.traza,
                    nombre_presupuesto="P",
                )
                hecho = resolver(armada.datos, contexto)
                escribir_caso(destino / variante, hecho.resultado, hecho.traza)
                lineas = hecho.consola
                filas = [{"caso": carpeta, **f} for f in hecho.filas]
        except Exception as error:
            errores = _error_interno(error)
            _escribir_error(destino / variante, {"caso": leido.nombre, "estado": "error", "variante": variante, "errores": errores})
            lineas = [f"{carpeta} [{variante}] error"] + [f"  {e['codigo']}: {e['detalle']}" for e in errores]
            filas = [{**fila, "estado": "error"}]
            procesado.fallos = True
        _imprimir(lineas)
        procesado.filas_variantes.extend(filas)

    procesado.resueltos = 0 if procesado.fallos else 1
    return procesado


def _procesar_archivo_variante(archivo: ArchivoVariante, salida: Path, carpeta: str, opciones) -> Procesado:
    """Camino B (sección 4.6): cada subcaso en su carpeta; los exactos se ejecutan siempre."""
    subcasos = archivo.subcasos
    if len(subcasos) == 1:
        etiquetas = [carpeta]
    else:
        claves = nombres_carpetas(sanitizar(sub.clave or "raiz") for sub in subcasos)
        etiquetas = [f"{carpeta}/{clave}" for clave in claves]

    procesado = Procesado(casos=len(subcasos), es_variante=True)
    estados, bloques = [], []
    for sub, etiqueta in zip(subcasos, etiquetas):
        encabezado = {"caso": archivo.nombre, "estado": "invalido", "formato": "variante"}
        if sub.variante is not None:
            encabezado["variante"] = sub.variante
        encabezado["subcaso"] = sub.clave
        fila = {"caso": etiqueta, "variante": sub.variante, "estado": "invalido", **_columnas(sub.parametros)}
        try:
            if sub.errores:
                resultado, lineas = invalido(encabezado, _errores(sub.errores), etiqueta, sub.variante)
                escribir_caso(salida / etiqueta, resultado)
                estado, filas = "invalido", [fila]
            else:
                contexto = Contexto(
                    etiqueta=etiqueta,
                    encabezado={**encabezado, "estado": "ok"},
                    parametros=sub.parametros,
                    verificar=True,
                    limite=opciones.limite_trabajo,
                    repeticiones=opciones.repeticiones,
                    traza=opciones.traza,
                    avisos=tuple(sub.avisos),
                    nombre_presupuesto="W",
                )
                hecho = resolver(sub.datos, contexto)
                escribir_caso(salida / etiqueta, hecho.resultado, hecho.traza)
                lineas = hecho.consola
                estado, filas = "ok", [{"caso": etiqueta, **f} for f in hecho.filas]
        except Exception as error:
            errores = _error_interno(error)
            _escribir_error(salida / etiqueta, {**encabezado, "estado": "error", "errores": errores})
            lineas = [f"{etiqueta} [{sub.variante or 'variante desconocida'}] error"]
            lineas += [f"  {e['codigo']}: {e['detalle']}" for e in errores]
            estado, filas = "error", [{**fila, "estado": "error"}]
        estados.append(estado)
        bloques.extend(lineas)
        procesado.filas_variantes.extend(filas)

    procesado.resueltos = estados.count("ok")
    procesado.fallos = procesado.resueltos < len(estados)
    resumen = "error" if "error" in estados else "invalido" if "invalido" in estados else "ok"
    _informar(carpeta, resumen)
    _imprimir(bloques)
    return procesado


def _informar(carpeta: str, estado: str, errores=()) -> None:
    print(f"{carpeta}: {estado}")
    for error in errores:
        print(f"  {error['codigo']}: {error['detalle']}")


def _imprimir(lineas) -> None:
    """Bloque legible de la sección 4.7: lo que la consola no puede mostrar sale como `?`."""
    codificacion = sys.stdout.encoding or "utf-8"
    for linea in lineas:
        print(linea.encode(codificacion, errors="replace").decode(codificacion, errors="replace"))


def main(argv=None) -> int:
    # Un nombre que la consola no puede mostrar no debe tumbar el lote.
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    opciones = _leer_argumentos(argv)
    opciones_variantes = _opciones_variantes(opciones)

    try:
        casos = _listar_casos(opciones.input, opciones.recursivo)
    except OSError as error:
        print(f"No se puede leer la entrada {opciones.input}: {error}", file=sys.stderr)
        return SALIDA_ERROR_DE_USO
    if not casos:
        print(f"La carpeta {opciones.input} no contiene archivos .json", file=sys.stderr)
        return SALIDA_ERROR_DE_USO

    try:
        opciones.output.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(f"No se puede escribir en {opciones.output}: {error}", file=sys.stderr)
        return SALIDA_ERROR_DE_USO

    carpetas = nombres_carpetas(nombre for _, nombre in casos)
    procesados = [
        _procesar(ruta, opciones.output, carpeta, opciones, opciones_variantes)
        for (ruta, _), carpeta in zip(casos, carpetas)
    ]

    # Sección 4.5: el encabezado con `variante` se usa con --variantes o si hay algún archivo de variante.
    con_variantes = opciones.variantes is not None or any(p.es_variante for p in procesados)
    filas = [fila for p in procesados for fila in (p.filas_variantes if con_variantes else p.filas)]
    try:
        escribir_resumen(opciones.output, filas, COLUMNAS_VARIANTES if con_variantes else COLUMNAS_RESUMEN)
    except OSError as error:
        print(f"No se puede escribir el resumen en {opciones.output}: {error}", file=sys.stderr)
        return SALIDA_ERROR_DE_USO

    total = sum(p.casos for p in procesados)
    resueltos = sum(p.resueltos for p in procesados)
    print(f"{total} casos, {resueltos} resueltos. Resultados en {opciones.output}")
    return SALIDA_CASOS_CON_FALLOS if any(p.fallos for p in procesados) else SALIDA_OK


if __name__ == "__main__":
    sys.exit(main())
