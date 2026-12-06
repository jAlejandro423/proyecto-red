"""Adaptador del formato de variante (sección 2.8): los archivos de prueba del monitor.

Lee un archivo ya decodificado (`dict`) y arma, por cada subcaso, los datos de su
variante (`DatosCostos`, `DatosRondas` o `DatosVecinos`) que resuelve `variantes.ejecutar`.
Es tolerante: busca cada campo por su nombre canónico y sus sinónimos comparando
normalizado, ignora lo que no conoce, agrega avisos para los valores por defecto y nunca
lanza una excepción por la forma del archivo: todo problema es un `ErrorValidacion`.
"""

from dataclasses import dataclass, field

from src.conjunta import Cobertura, Influencia
from src.modelo import Caso, Nodo, Utilidad, UtilidadLog, UtilidadTabla, UtilidadTruncada
from src.validacion import (
    ErrorValidacion,
    _entero,
    _log_evaluable,
    _real,
    buscar,
    como_entero,
    leer_fallas,
    normalizar,
    texto_id,
    validar_gamma,
    validar_modelo_rondas,
    validar_politica,
    validar_valores_tabla,
)
from src.variantes import DatosCostos, DatosRondas, DatosVecinos, Opciones, politicas_de

# ---------- valores aceptados y sinónimos (sección 2.8.2) ----------

VALORES_VARIANTE = {
    "costos": ("costos_participacion", "costos", "costos_de_participacion", "variante_1"),
    "rondas": ("rondas_con_fallas", "rondas", "rondas_fallas", "variante_2"),
    "vecinos_aditivo": ("grafo_aditivo", "vecinos_aditivo", "aditivo", "nodos_relacionados_aditivo"),
    "vecinos_competencia": ("grafo_competencia", "vecinos_competencia", "competencia", "nodos_relacionados_competencia"),
}

# Parámetros: se buscan en `parametros` y luego en la raíz del subcaso.
P_NUMERO_NODOS = ("numero_nodos", "N", "num_nodos", "cantidad_nodos")
P_W = ("presupuesto_participacion_W", "presupuesto_participacion", "presupuesto_costos_participacion_por_ronda", "W", "P")
P_B = ("presupuesto_ruido_B", "presupuesto_ruido_por_ronda_B", "presupuesto_ruido", "B")
P_B_POR_RONDA = "presupuesto_ruido_por_ronda_B"
P_K = ("cupo_participantes_por_ronda_k", "cupo_participantes_k", "cupo", "k")
P_T = ("numero_rondas", "rondas", "T")
P_GAMMA = ("gamma", "γ", "gamma_aditivo", "gamma_competencia")
P_POLITICA = ("politica", "politica_gasto")
P_MODELO = ("modelo_rondas", "modelo_utilidad_rondas")
P_F = ("f", "funcion_f", "utilidad_conjunta")

# Estructura: se busca en la raíz del subcaso y luego en `parametros`.
S_NODOS = ("nodos", "participantes")
S_GRAFO = ("grafo", "aristas", "vecinos")
S_FALLAS = ("fallas", "fallos")
S_H = ("h",)

# Campos de cada nodo y de cada arista.
N_ID = ("id", "nodo", "nombre")
N_COSTO = ("costo_participacion", "costo")
N_CUBRE = ("cubre", "cobertura", "elementos")
N_UTILIDAD = ("utilidad", "utilidades", "u")
N_COEF = ("coeficiente_utilidad", "coeficiente", "c")
N_TOPE = ("presupuesto_total_nodo", "presupuesto_nodo", "tope", "T_i")
A_U = ("u", "origen", "desde")
A_V = ("v", "destino", "hasta")
A_PESO = ("peso_influencia", "peso")

PALABRAS_COBERTURA = ("cobertura", "cubre", "union", "cardinalidad")
PALABRAS_INFLUENCIA = ("influencia",)
OPCION_GAMMA = {"vecinos_aditivo": ("gamma_aditivo", "--gamma-aditivo"), "vecinos_competencia": ("gamma_competencia", "--gamma-competencia")}


@dataclass(frozen=True)
class SubcasoLeido:
    """Un subcaso leído: `datos` es None si hay errores. `clave` es None si el subcaso es
    la raíz; `variante`, el nombre interno (None si no se reconoció)."""

    clave: str | None
    variante: str | None
    errores: list[ErrorValidacion]
    avisos: list[str]
    datos: object = None
    parametros: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ArchivoVariante:
    nombre: str
    subcasos: list[SubcasoLeido]


# ---------- detección y subcasos (secciones 2 y 2.8.1) ----------


def _parametros_de(objeto):
    _, parametros = buscar(objeto, ("parametros",))
    return parametros if isinstance(parametros, dict) else None


def _declara_variante(objeto) -> bool:
    parametros = _parametros_de(objeto)
    return parametros is not None and buscar(parametros, ("variante",))[0] is not None


def es_formato_variante(datos) -> bool:
    """La raíz, o alguno de sus valores, es un objeto con `parametros.variante`."""
    if not isinstance(datos, dict):
        return False
    return _declara_variante(datos) or any(_declara_variante(valor) for valor in datos.values())


def leer_variante(datos, nombre_archivo: str, opciones: Opciones | None = None) -> ArchivoVariante:
    """Lee un archivo de variante; cada subcaso se valida y se arma por separado."""
    opciones = opciones or Opciones()
    if not isinstance(datos, dict):
        error = ErrorValidacion("E01", "la raíz del archivo debe ser un objeto")
        return ArchivoVariante(nombre_archivo, [SubcasoLeido(None, None, [error], [])])

    _, nombre = buscar(datos, ("caso", "nombre"))
    nombre = nombre if isinstance(nombre, str) and nombre.strip() else nombre_archivo
    if _declara_variante(datos):
        subcasos = [(None, datos)]
    else:
        subcasos = [(clave, valor) for clave, valor in datos.items() if _declara_variante(valor)]
    if not subcasos:
        error = ErrorValidacion("E01", "no se encontró parametros.variante en la raíz ni en ningún subcaso")
        return ArchivoVariante(nombre, [SubcasoLeido(None, None, [error], [])])
    return ArchivoVariante(nombre, [_LectorSubcaso(clave, objeto, nombre, opciones).leer() for clave, objeto in subcasos])


# ---------- lectura de un subcaso ----------


def _lista(nombres) -> str:
    return ", ".join(nombres)


class _LectorSubcaso:
    def __init__(self, clave, objeto, nombre, opciones):
        self.clave = clave
        self.raiz = objeto
        self.param_obj = _parametros_de(objeto)
        self.nombre = nombre
        self.opciones = opciones
        self.errores: list[ErrorValidacion] = []
        self.avisos: list[str] = []
        self.variante = None

    # --- utilidades de búsqueda y mensajes ---

    def error(self, codigo, detalle):
        self.errores.append(ErrorValidacion(codigo, detalle))

    def falta(self, ubicacion, nombres, extra=""):
        sinonimos = f" (sinónimos: {_lista(nombres[1:])})" if len(nombres) > 1 else ""
        self.error("E23", f"falta {ubicacion}{nombres[0]}{sinonimos}{extra}")

    def param(self, nombres):
        """`(nombre para mensajes, valor)` de un parámetro: primero en `parametros`, luego en la raíz."""
        clave, valor = buscar(self.param_obj, nombres, self.avisos, "parametros.")
        if clave is not None:
            return f"parametros.{clave}", valor
        clave, valor = buscar(self.raiz, nombres, self.avisos)
        return (clave, valor) if clave is not None else (None, None)

    def estructura(self, nombres):
        """`(clave, valor)` de una estructura: primero en la raíz, luego en `parametros`."""
        clave, valor = buscar(self.raiz, nombres, self.avisos)
        if clave is not None:
            return clave, valor
        clave, valor = buscar(self.param_obj, nombres, self.avisos, "parametros.")
        return (f"parametros.{clave}", valor) if clave is not None else (None, None)

    def entero_parametro(self, nombres, obligatorio, minimo, codigo, maximo=None):
        ubicacion, valor = self.param(nombres)
        if ubicacion is None:
            if obligatorio:
                self.falta("parametros.", nombres)
            return None, False
        entero = _entero(valor, ubicacion, self.errores)
        if entero is None:
            return None, True
        if entero < minimo or (maximo is not None and entero > maximo):
            rango = f"en [{minimo}, {maximo}]" if maximo is not None else f"≥ {minimo}"
            self.error(codigo, f"{ubicacion} debe ser {rango} (vale {entero})")
            return None, True
        return entero, True

    # --- lectura ---

    def leer(self) -> SubcasoLeido:
        datos, parametros = None, {}
        try:
            datos, parametros = self._leer()
        except (RecursionError, MemoryError, OverflowError) as error:  # entradas patológicas
            self.error("E02", f"no se pudo leer el subcaso: {type(error).__name__}")
        if self.clave is not None:
            self.errores = [ErrorValidacion(e.codigo, f"{self.clave}: {e.detalle}") for e in self.errores]
        if self.errores:
            datos = None
        return SubcasoLeido(self.clave, self.variante, self.errores, self.avisos, datos, parametros)

    def _leer(self):
        clave, valor = buscar(self.param_obj, ("variante",))
        if not isinstance(valor, str):
            self.error("E02", f"parametros.{clave} debe ser un string")
            return None, {}
        normalizado = normalizar(valor)
        self.variante = next((v for v, aceptados in VALORES_VARIANTE.items() if normalizado in aceptados), None)
        if self.variante is None:
            aceptados = "; ".join(f"{v}: {_lista(a)}" for v, a in VALORES_VARIANTE.items())
            self.error("E22", f"parametros.{clave} = {valor!r} no es una variante conocida (aceptados: {aceptados})")
            return None, {}
        if self.variante == "costos":
            return self._costos()
        if self.variante == "rondas":
            return self._rondas()
        return self._vecinos()

    # --- variantes ---

    def _costos(self):
        ubicacion, valor = self.param(P_W)
        P = None
        if ubicacion is None:
            self.falta("parametros.", P_W)
        else:
            P = _real(valor, ubicacion, self.errores)
            if P is not None and P < 0:
                self.error("E19", f"{ubicacion} debe ser ≥ 0 (vale {P})")
                P = None
            elif P is not None:
                P = como_entero(valor) if como_entero(valor) is not None else P
        B, hay_B = self.entero_parametro(P_B, False, 0, "E12")
        if self.param(P_K)[0] is not None:
            self.avisos.append("parametros.k (cupo) no se usa en costos: se ignora")

        nodos = self._nodos(costo=True, utilidad=hay_B, tope_obligatorio=False, B=B)
        conjunta = self._conjunta(nodos, seleccionar=True)
        if self.errores:
            return None, self._parametros_costos(nodos, conjunta, B, P)
        caso = self._caso(nodos, conjunta, k=len(nodos["lista"]), B=B if hay_B else 0)
        costos = tuple(n["costo"] for n in nodos["lista"])
        return DatosCostos(caso, costos, P, hay_B), self._parametros_costos(nodos, conjunta, B, P)

    def _parametros_costos(self, nodos, conjunta, B, P):
        return {
            "N": nodos["N"],
            "k": None,
            "B": B,
            "W": P,
            "universo": conjunta["universo"] if conjunta else None,
            "f": conjunta["tipo"] if conjunta else None,
        }

    def _rondas(self):
        T, _ = self.entero_parametro(P_T, True, 1, "E20")
        k_valor = self.param(P_K)
        B, _ = self.entero_parametro(P_B, True, 0, "E12")
        B = self._b_total_rondas(B, T)
        politica = self._texto_opcional(P_POLITICA, validar_politica, self.opciones.politica, "--politica")
        modelo = self._texto_opcional(P_MODELO, validar_modelo_rondas, self.opciones.modelo_rondas, "--modelo-rondas")

        nodos = self._nodos(costo=False, utilidad=True, tope_obligatorio=True, B=B)
        k = self._k(k_valor, nodos["N"], obligatorio=True)
        conjunta = self._conjunta(nodos, seleccionar=True)
        fallas = self._fallas(T, nodos)

        parametros = {
            "N": nodos["N"],
            "k": k,
            "B": B,
            "T": T,
            "universo": conjunta["universo"] if conjunta else None,
            "f": conjunta["tipo"] if conjunta else None,
            "politica": politica,
            "modelo_rondas": modelo,
            "fallas": fallas[0] if fallas else None,
            "q": fallas[2] if fallas else None,
            "semilla": fallas[3] if fallas else None,
        }
        if self.errores:
            return None, parametros
        caso = self._caso(nodos, conjunta, k=k, B=B)
        topes = tuple(n["tope"] for n in nodos["lista"])
        modo, por_ronda, q, semilla = fallas
        datos = DatosRondas(caso, topes, T, modo, por_ronda, q, semilla, politicas_de(politica), modelo)
        return datos, parametros

    def _b_total_rondas(self, B, T):
        """En `rondas`, `B` es el total de las `T` rondas. Si viene con el sinónimo
        `presupuesto_ruido_por_ronda_B`, el valor es por ronda y el total es `B × T`,
        con un aviso que da los dos valores (sección 2.8.2)."""
        clave, _ = buscar(self.param_obj, P_B)
        if clave is None:
            clave, _ = buscar(self.raiz, P_B)
        if B is None or T is None or clave is None or normalizar(clave) != normalizar(P_B_POR_RONDA):
            return B
        total = B * T
        self.avisos.append(
            f"{clave} = {B} es por ronda: el presupuesto total de las {T} rondas es B = {B} × {T} = {total}"
        )
        return total

    def _vecinos(self):
        B, _ = self.entero_parametro(P_B, True, 0, "E12")
        k_valor = self.param(P_K)
        gamma = self._gamma()
        nodos = self._nodos(costo=False, utilidad=True, tope_obligatorio=False, B=B)

        clave_grafo, grafo = self.estructura(S_GRAFO)
        if clave_grafo is None:
            self.falta("", S_GRAFO)

        k = None
        if k_valor[0] is not None:
            if self._hay_datos_de_f(nodos, grafo):
                k = self._k(k_valor, nodos["N"], obligatorio=True)
            else:
                self.avisos.append(
                    f"{k_valor[0]} se ignora: los nodos no traen los datos de f (cubre, o grafo con "
                    "peso_influencia y coeficiente_utilidad); participan todos los nodos (A = V)"
                )
        selecciona = k_valor[0] is not None and self._hay_datos_de_f(nodos, grafo)
        conjunta = self._conjunta(nodos, seleccionar=selecciona)
        aristas = None
        if clave_grafo is not None and conjunta is not None and conjunta["tipo"] != "influencia":
            aristas = self._grafo(grafo, clave_grafo, nodos, con_peso=False)
        elif conjunta is not None and conjunta["tipo"] == "influencia":
            aristas = conjunta["aristas"]

        h = None
        if self.variante == "vecinos_aditivo":
            h = self._h(B)

        parametros = {
            "N": nodos["N"],
            "k": k,
            "B": B,
            "gamma": gamma,
            "universo": conjunta["universo"] if conjunta and selecciona else None,
            "f": conjunta["tipo"] if conjunta and selecciona else None,
        }
        if self.errores:
            return None, parametros
        caso = self._caso(nodos, conjunta, k=k if k is not None else nodos["N"], B=B)
        posiciones = tuple((u, v) for u, v, _ in aristas)
        topes = tuple(n["tope"] for n in nodos["lista"])
        return DatosVecinos(self.variante, caso, posiciones, gamma, h, topes, k), parametros

    # --- parámetros con valor por defecto ---

    def _texto_opcional(self, nombres, validar, por_defecto, opcion):
        ubicacion, valor = self.param(nombres)
        if ubicacion is None:
            self.avisos.append(f"{nombres[0]} no viene: se usa {por_defecto!r} ({opcion})")
            return por_defecto
        return validar(valor, ubicacion, self.errores)

    def _gamma(self):
        ubicacion, valor = self.param(P_GAMMA)
        if ubicacion is None:
            campo, opcion = OPCION_GAMMA[self.variante]
            por_defecto = getattr(self.opciones, campo)
            self.avisos.append(f"gamma no viene: se usa {por_defecto} ({opcion})")
            return por_defecto
        return validar_gamma(valor, ubicacion, self.errores)

    def _k(self, k_valor, N, obligatorio):
        ubicacion, valor = k_valor
        if ubicacion is None:
            if obligatorio:
                self.falta("parametros.", P_K)
            return None
        k = _entero(valor, ubicacion, self.errores)
        if k is None or N is None:
            return None
        if not 1 <= k <= N:
            self.error("E12", f"{ubicacion} debe estar en [1, {N}] (vale {k})")
            return None
        return k

    # --- nodos ---

    def _nodos(self, costo, utilidad, tope_obligatorio, B):
        """Lee los nodos. Devuelve `{"N", "lista", "crudos", "ids"}`: `lista` tiene un
        diccionario por nodo con lo leído; `ids` mapea el `id` como texto a su posición
        (None si algún `id` es inválido o repetido)."""
        resultado = {"N": None, "lista": [], "crudos": [], "ids": None}
        clave, nodos = self.estructura(S_NODOS)
        if clave is None:
            self.falta("", S_NODOS)
            return resultado
        if not isinstance(nodos, list):
            self.error("E02", f"{clave} debe ser una lista de objetos")
            return resultado
        if not nodos:
            self.error("E12", f"{clave} está vacía (N = 0)")
            return resultado
        resultado["N"] = len(nodos)
        self._numero_nodos(len(nodos))

        ids: dict[str, int] = {}
        ids_validos = True
        for i, nodo in enumerate(nodos):
            ubicacion = f"nodos[{i}]"
            if not isinstance(nodo, dict):
                self.error("E02", f"{ubicacion} debe ser un objeto")
                ids_validos = False
                continue
            resultado["crudos"].append(nodo)
            leido = {"pos": i, "crudo": nodo}
            texto = self._id(nodo, ubicacion, leido)
            if texto is None:
                ids_validos = False
            elif texto in ids:
                self.error("E04", f"{ubicacion}.id = {texto!r} repite el de nodos[{ids[texto]}]")
                ids_validos = False
            else:
                ids[texto] = i
            if costo:
                leido["costo"] = self._costo(nodo, ubicacion)
            leido["tope"] = self._tope(nodo, ubicacion, tope_obligatorio)
            leido["utilidad"] = self._utilidad_nodo(nodo, ubicacion, B, leido["tope"]) if utilidad else UtilidadTabla((0.0,))
            resultado["lista"].append(leido)
        if ids_validos and len(resultado["lista"]) == len(nodos):
            resultado["ids"] = ids
        return resultado

    def _numero_nodos(self, N):
        ubicacion, valor = self.param(P_NUMERO_NODOS)
        if ubicacion is None:
            return
        entero = como_entero(valor)
        if entero is None:
            self.avisos.append(f"{ubicacion} = {valor!r} no es un entero: se usa N = len(nodos) = {N}")
        elif entero != N:
            self.avisos.append(f"{ubicacion} = {entero} no coincide con len(nodos) = {N}: se usa N = {N}")

    def _id(self, nodo, ubicacion, leido):
        clave, valor = buscar(nodo, N_ID, self.avisos, f"{ubicacion}.")
        if clave is None:
            self.falta(f"{ubicacion}.", N_ID)
            return None
        texto = texto_id(valor)
        if texto is None:
            codigo = "E09" if isinstance(valor, float) else "E02"
            self.error(codigo, f"{ubicacion}.{clave} debe ser un entero o un string")
            return None
        leido["id"] = valor if isinstance(valor, str) else como_entero(valor)
        leido["texto"] = texto
        return texto

    def _costo(self, nodo, ubicacion):
        clave, valor = buscar(nodo, N_COSTO, self.avisos, f"{ubicacion}.")
        if clave is None:
            self.falta(f"{ubicacion}.", N_COSTO)
            return None
        costo = _real(valor, f"{ubicacion}.{clave}", self.errores)
        if costo is not None and costo <= 0:
            self.error("E18", f"{ubicacion}.{clave} debe ser > 0 (vale {costo})")
            return None
        return costo

    def _tope(self, nodo, ubicacion, obligatorio):
        clave, valor = buscar(nodo, N_TOPE, self.avisos, f"{ubicacion}.")
        if clave is None:
            if obligatorio:
                self.falta(f"{ubicacion}.", N_TOPE)
            return None
        tope = _entero(valor, f"{ubicacion}.{clave}", self.errores)
        if tope is not None and tope < 0:
            self.error("E17", f"{ubicacion}.{clave} debe ser ≥ 0 (vale {tope})")
            return None
        return tope

    def _coeficiente(self, nodo, ubicacion, obligatorio):
        clave, valor = buscar(nodo, N_COEF, self.avisos, f"{ubicacion}.")
        if clave is None:
            if obligatorio:
                self.falta(f"{ubicacion}.", N_COEF)
            return None
        c = _real(valor, f"{ubicacion}.{clave}", self.errores)
        if c is not None and c < 0:
            self.error("E16", f"{ubicacion}.{clave} debe ser ≥ 0 (vale {c})")
            return None
        return c

    def _utilidad_nodo(self, nodo, ubicacion, B, tope) -> Utilidad | None:
        clave, valor = buscar(nodo, N_UTILIDAD, self.avisos, f"{ubicacion}.")
        if clave is not None:
            base = self._utilidad(valor, f"{ubicacion}.{clave}", B)
            if base is None or tope is None:
                return base
            return UtilidadTruncada(base, tope)
        if buscar(nodo, N_COEF)[0] is not None:
            c = self._coeficiente(nodo, ubicacion, obligatorio=True)
            if c is None:
                return None
            if B is not None and not _log_evaluable(c, 1.0, B):
                self.error("E09", f"{ubicacion}.coeficiente_utilidad desborda al evaluar u(B + 1)")
                return None
            return UtilidadLog(c, 1.0, tope=tope)
        self.falta(f"{ubicacion}.", N_UTILIDAD, f"; o {N_COEF[0]}")
        return None

    def _utilidad(self, valor, ubicacion, B) -> Utilidad | None:
        """Una utilidad (o `h`): lista de números, u objeto `tabla` o `log` (sección 2.3)."""
        if isinstance(valor, list):
            reales = validar_valores_tabla(valor, ubicacion, ubicacion, self.errores)
            return None if reales is None else UtilidadTabla(tuple(reales))
        if not isinstance(valor, dict):
            self.error("E02", f"{ubicacion} debe ser una lista de números o un objeto tabla/log")
            return None
        clave_tipo, tipo = buscar(valor, ("tipo",), self.avisos, f"{ubicacion}.")
        if clave_tipo is None:
            self.falta(f"{ubicacion}.", ("tipo",))
            return None
        if not isinstance(tipo, str):
            self.error("E02", f"{ubicacion}.{clave_tipo} debe ser un string")
            return None
        tipo = normalizar(tipo)
        if tipo == "tabla":
            clave, valores = buscar(valor, ("valores",), self.avisos, f"{ubicacion}.")
            if clave is None:
                self.falta(f"{ubicacion}.", ("valores",))
                return None
            reales = validar_valores_tabla(valores, f"{ubicacion}.{clave}", ubicacion, self.errores)
            return None if reales is None else UtilidadTabla(tuple(reales))
        if tipo == "log":
            numeros = []
            for nombre in ("a", "b"):
                clave, x = buscar(valor, (nombre,), self.avisos, f"{ubicacion}.")
                if clave is None:
                    self.falta(f"{ubicacion}.", (nombre,))
                    numeros.append(None)
                else:
                    numeros.append(_real(x, f"{ubicacion}.{clave}", self.errores))
            a, b = numeros
            if a is not None and a < 0:
                self.error("E09", f"{ubicacion}.a debe ser ≥ 0 (vale {a})")
                a = None
            if b is not None and b <= 0:
                self.error("E09", f"{ubicacion}.b debe ser > 0 (vale {b})")
                b = None
            if a is None or b is None:
                return None
            if B is not None and not _log_evaluable(a, b, B):
                self.error("E09", f"{ubicacion} desborda al evaluar u(B + 1)")
                return None
            return UtilidadLog(a, b)
        self.error("E10", f"{ubicacion}.{clave_tipo} = {tipo!r} no es un tipo conocido (aceptados: tabla, log)")
        return None

    # --- utilidad conjunta f (sección 2.8.4) ---

    def _tiene_cubre(self, nodos):
        return any(buscar(n, N_CUBRE)[0] is not None for n in nodos["crudos"])

    def _hay_influencia(self, nodos, grafo):
        if not isinstance(grafo, list) or not nodos["crudos"]:
            return False
        return all(buscar(n, N_COEF)[0] is not None for n in nodos["crudos"]) and all(
            isinstance(a, dict) and buscar(a, A_PESO)[0] is not None for a in grafo
        )

    def _hay_datos_de_f(self, nodos, grafo):
        return self._tiene_cubre(nodos) or self._hay_influencia(nodos, grafo)

    def _conjunta(self, nodos, seleccionar):
        """Elige y construye `f`. Devuelve `{"tipo", "universo", ...}` o None si hay errores.
        Sin selección, devuelve una cobertura vacía (los nodos no cubren nada)."""
        if not seleccionar:
            return {"tipo": None, "universo": 0, "cubre": None}
        if nodos["N"] is None:
            return None
        _, grafo = self.estructura(S_GRAFO)
        tiene_cubre = self._tiene_cubre(nodos)
        hay_influencia = self._hay_influencia(nodos, grafo)

        ubicacion, texto = self.param(P_F)
        tipo = None
        if ubicacion is not None and not isinstance(texto, str):
            self.error("E02", f"{ubicacion} debe ser un string")
            return None
        normalizado = normalizar(texto) if ubicacion is not None else ""
        if any(p in normalizado for p in PALABRAS_COBERTURA):
            tipo = "cobertura"
        elif any(p in normalizado for p in PALABRAS_INFLUENCIA):
            tipo = "influencia"
        else:
            if tiene_cubre:
                tipo = "cobertura"
            elif hay_influencia:
                tipo = "influencia"
            if ubicacion is not None and tipo is not None:
                self.avisos.append(f"{ubicacion} = {texto!r} no se reconoce: se usa {tipo}")
        if tipo == "cobertura" and not tiene_cubre:
            tipo = None  # ningún nodo trae cubre: un solo E23 en lugar de uno por nodo
        if tipo is None:
            self.error(
                "E23",
                f"falta cubre en los nodos (sinónimos: {_lista(N_CUBRE[1:])}), o los datos de la influencia "
                "(grafo con peso_influencia y nodos con coeficiente_utilidad)",
            )
            return None
        if tipo == "cobertura":
            return self._cobertura(nodos)
        return self._influencia(nodos)

    def _cobertura(self, nodos):
        numeros: dict[str, int] = {}
        cubres = []
        valido = True
        for leido in nodos["lista"]:
            ubicacion = f"nodos[{leido['pos']}]"
            clave, cubre = buscar(leido["crudo"], N_CUBRE, self.avisos, f"{ubicacion}.")
            if clave is None:
                self.falta(f"{ubicacion}.", N_CUBRE)
                valido = False
                continue
            if not isinstance(cubre, list):
                self.error("E02", f"{ubicacion}.{clave} debe ser una lista de enteros o strings")
                valido = False
                continue
            etiquetas = []
            repetidas = []
            for j, elemento in enumerate(cubre):
                texto = texto_id(elemento)
                if texto is None:
                    codigo = "E09" if isinstance(elemento, float) else "E02"
                    self.error(codigo, f"{ubicacion}.{clave}[{j}] debe ser un entero o un string")
                    valido = False
                elif texto in etiquetas:
                    repetidas.append(texto)
                else:
                    etiquetas.append(texto)
            if repetidas:
                self.avisos.append(f"{ubicacion}.{clave} repite {', '.join(map(repr, repetidas))}: se cuenta una vez")
            cubres.append(etiquetas)
        if not valido or len(cubres) != len(nodos["lista"]):
            return None
        for etiquetas in cubres:
            for texto in etiquetas:
                numeros.setdefault(texto, len(numeros))
        cubre = [tuple(sorted(numeros[t] for t in etiquetas)) for etiquetas in cubres]
        return {"tipo": "cobertura", "universo": len(numeros), "cubre": cubre}

    def _influencia(self, nodos):
        coeficientes = [self._coeficiente(l["crudo"], f"nodos[{l['pos']}]", obligatorio=True) for l in nodos["lista"]]
        clave, grafo = self.estructura(S_GRAFO)
        if clave is None:
            self.falta("", S_GRAFO)
            return None
        aristas = self._grafo(grafo, clave, nodos, con_peso=True)
        if aristas is None or None in coeficientes or len(coeficientes) != nodos["N"]:
            return None
        return {
            "tipo": "influencia",
            "universo": None,
            "cubre": None,
            "aristas": aristas,
            "objeto": Influencia.desde_aristas(coeficientes, aristas),
        }

    # --- grafo ---

    def _grafo(self, grafo, clave, nodos, con_peso):
        """Aristas `(u, v, p)` por posición (p None sin peso). Lazos e ids desconocidos son
        error; las repetidas se omiten con aviso (en `vecinos_*`, también el sentido contrario,
        que con influencia sí se conserva como arista dirigida)."""
        if not isinstance(grafo, list):
            self.error("E02", f"{clave} debe ser una lista de aristas")
            return None
        ids = nodos["ids"]
        antes = len(self.errores)
        aristas = []
        vistas: dict[tuple, int] = {}
        for j, arista in enumerate(grafo):
            ubicacion = f"{clave}[{j}]"
            extremos = self._extremos(arista, ubicacion)
            peso = None
            if con_peso and isinstance(arista, dict):
                clave_p, valor = buscar(arista, A_PESO, self.avisos, f"{ubicacion}.")
                if clave_p is None:
                    self.falta(f"{ubicacion}.", A_PESO)
                else:
                    peso = _real(valor, f"{ubicacion}.{clave_p}", self.errores)
                    if peso is not None and not 0 <= peso <= 1:
                        self.error("E15", f"{ubicacion}.{clave_p} debe estar en [0, 1] (vale {peso})")
                        peso = None
            elif con_peso:
                self.falta(f"{ubicacion}.", A_PESO)
            if extremos is None:
                continue
            u, v = extremos
            if u == v:
                self.error("E14", f"{ubicacion} es un lazo: u = v = {u!r}")
                continue
            if ids is None:
                continue
            desconocidos = [x for x in (u, v) if x not in ids]
            for x in desconocidos:
                self.error("E13", f"{ubicacion}: {x!r} no es el id de ningún nodo")
            if desconocidos:
                continue
            if (u, v) in vistas:
                self.avisos.append(f"{ubicacion} repite la arista {u!r}–{v!r} de {clave}[{vistas[(u, v)]}]: se omite")
                continue
            if (v, u) in vistas and not con_peso:
                self.avisos.append(f"{ubicacion} repite la arista {v!r}–{u!r} de {clave}[{vistas[(v, u)]}]: se omite")
                continue
            vistas[(u, v)] = j
            aristas.append((ids[u], ids[v], peso))
        return None if len(self.errores) > antes or ids is None else aristas

    def _extremos(self, arista, ubicacion):
        if isinstance(arista, list):
            if len(arista) != 2:
                self.error("E02", f"{ubicacion} debe ser un objeto con u y v o una lista de dos id")
                return None
            textos = [self._texto_extremo(x, f"{ubicacion}[{j}]") for j, x in enumerate(arista)]
            return None if None in textos else tuple(textos)
        if not isinstance(arista, dict):
            self.error("E02", f"{ubicacion} debe ser un objeto con u y v o una lista de dos id")
            return None
        textos = []
        for nombres in (A_U, A_V):
            clave, valor = buscar(arista, nombres, self.avisos, f"{ubicacion}.")
            if clave is None:
                self.falta(f"{ubicacion}.", nombres)
                textos.append(None)
            else:
                textos.append(self._texto_extremo(valor, f"{ubicacion}.{clave}"))
        return None if None in textos else tuple(textos)

    def _texto_extremo(self, valor, ubicacion):
        texto = texto_id(valor)
        if texto is None:
            codigo = "E09" if isinstance(valor, float) else "E02"
            self.error(codigo, f"{ubicacion} debe ser un entero o un string")
        return texto

    # --- h y fallas ---

    def _h(self, B):
        clave, valor = self.estructura(S_H)
        if clave is None:
            self.avisos.append("h no viene: se usa h(x) = ln(1 + x)")
            return None
        return self._utilidad(valor, clave, B)

    def _fallas(self, T, nodos):
        """`(modo, por_ronda, q, semilla)` o None si son inválidas."""
        clave, valor = self.estructura(S_FALLAS)
        if clave is None:
            q, semilla = self.opciones.q, self.opciones.semilla
            self.avisos.append(f"fallas no viene: se sortean con q = {q} (--q) y semilla = {semilla} (--semilla)")
            return ("sorteadas", None, q, semilla)
        ids = set(nodos["ids"]) if nodos["ids"] is not None else None
        fallas = leer_fallas(valor, clave, T, ids, self.errores, self.avisos)
        if fallas is None:
            return None
        if fallas.modo == "fijadas":
            return ("fijadas", fallas.por_ronda, None, None)
        q = fallas.q if fallas.q is not None else self.opciones.q
        semilla = fallas.semilla if fallas.semilla is not None else self.opciones.semilla
        return ("sorteadas", None, q, semilla)

    # --- modelo ---

    def _caso(self, nodos, conjunta, k, B) -> Caso:
        lista = nodos["lista"]
        cubre = conjunta.get("cubre") or [()] * len(lista)
        universo = conjunta["universo"] or 0
        return Caso(
            nombre=self.nombre,
            N=len(lista),
            k=k,
            B=B,
            universo=universo,
            pesos_universo=(1.0,) * universo,
            nodos=tuple(Nodo(n["id"], c, n["utilidad"]) for n, c in zip(lista, cubre)),
            conjunta=conjunta.get("objeto", Cobertura()),
        )
