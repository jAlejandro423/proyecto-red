"""Datos de las variantes (sección 3.5) y su ejecución, con los dos caminos de entrada.

"Un núcleo, dos entradas": cada variante recibe sus datos ya armados (`DatosCostos`,
`DatosRondas` o `DatosVecinos`), vengan de un caso de la docente con `--variantes`
(camino A, `armar_camino_a`) o de un archivo de variante (camino B,
`src/formato_variante.py`). `ejecutar` llama a los algoritmos genéricos de
`costos.py`, `rondas.py` y `vecinos.py`; no hace E/S.
"""

from dataclasses import dataclass, field, replace

from src.costos import ResultadoCostos, seleccionar_con_costos
from src.modelo import Caso, Utilidad
from src.reparto import ResultadoReparto, repartir
from src.rondas import POLITICAS, ResultadoPolitica, comparar, ejecutar_rondas, matriz_fallas_fijada, matriz_fallas_sorteada
from src.seleccion import ResultadoSeleccion, seleccionar
from src.validacion import (
    ErrorValidacion,
    como_entero,
    leer_fallas,
    normalizar,
    texto_id,
    validar_variantes,
)
from src.vecinos import ResultadoBusqueda, ResultadoCompetencia, busqueda_local, repartir_aditivo, repartir_competencia, vecindad

VARIANTES_CAMINO_A = ("costos", "rondas", "vecinos_aditivo", "vecinos_competencia")


@dataclass(frozen=True)
class Opciones:
    """Parámetros de la línea de comandos (tabla de la sección 3.5), ya validados."""

    q: float = 0.1
    politica: str = "todas"
    modelo_rondas: str = "por_ronda"
    gamma_aditivo: float = 0.5
    gamma_competencia: float = 0.3
    semilla: int = 42
    limite_trabajo: int = 10**7


def politicas_de(politica: str) -> tuple[str, ...]:
    """`todas` son las dos, en el orden de la comparación; si no, solo la pedida."""
    return POLITICAS if politica == "todas" else (politica,)


# ---------- datos de cada variante ----------


@dataclass(frozen=True)
class DatosCostos:
    """Selección con costos (sección 3.5.1); `con_reparto` dice si luego se reparte `B`."""

    caso: Caso
    costos: tuple[float, ...]
    P: float
    con_reparto: bool
    variante: str = field(default="costos", init=False)


@dataclass(frozen=True)
class DatosRondas:
    """T rondas con fallas (sección 3.5.2).

    `caso.B` es el presupuesto **total** de las `T` rondas. En el camino A,
    `B_por_ronda` guarda el valor de la docente (`presupuesto_ruido_por_ronda_B`) y
    `caso.B = B_por_ronda × T`; en el camino B es None.

    Con `modo_fallas = "fijadas"`, `por_ronda` trae los `id` que fallan en cada ronda y
    `q` y `semilla` son None; con `"sorteadas"`, la matriz sale de `(semilla, q, T, N)`.
    La matriz se construye al pedirla, no al leer: un `T` enorme no se materializa.
    """

    caso: Caso
    topes: tuple[int, ...]
    T: int
    modo_fallas: str
    por_ronda: tuple[tuple[str, ...], ...] | None
    q: float | None
    semilla: int | None
    politicas: tuple[str, ...]
    modelo: str
    B_por_ronda: int | None = None
    variante: str = field(default="rondas", init=False)

    @property
    def fallas(self) -> tuple[tuple[bool, ...], ...]:
        if self.modo_fallas == "fijadas":
            return matriz_fallas_fijada(self.por_ronda, [n.id for n in self.caso.nodos])
        return matriz_fallas_sorteada(self.semilla, self.q, self.T, self.caso.N)


@dataclass(frozen=True)
class DatosVecinos:
    """Nodos relacionados (secciones 3.5.3 y 3.5.4).

    `aristas` son pares de posiciones; `h = None` es `ln(1 + x)`. Con `k`, primero se
    seleccionan `k` nodos con el voraz base y se reparte entre ellos; sin `k`, `A = V`.
    """

    variante: str
    caso: Caso
    aristas: tuple[tuple[int, int], ...]
    gamma: float
    h: Utilidad | None
    topes: tuple[int | None, ...]
    k: int | None


@dataclass(frozen=True)
class Resolucion:
    """Resultado de una variante. `participantes` son posiciones en `caso.nodos`.

    - `costos`: `seleccion` es `ResultadoCostos`; `reparto`, `ResultadoReparto` o None.
    - `rondas`: `politicas` y `comparacion = (utilidad por política, ganadora, empate)`.
    - `vecinos_*`: `seleccion` es `ResultadoSeleccion` o None (`A = V`); `reparto`,
      `ResultadoAditivo` o, en `vecinos_competencia`, el de H2 (`ResultadoBusqueda`),
      con `h1` (`ResultadoCompetencia`) y `busqueda` (la misma búsqueda local).
    """

    variante: str
    seleccion: ResultadoCostos | ResultadoSeleccion | None = None
    reparto: object = None
    participantes: tuple[int, ...] = ()
    politicas: tuple[ResultadoPolitica, ...] = ()
    comparacion: tuple | None = None
    h1: ResultadoCompetencia | None = None

    @property
    def busqueda(self) -> ResultadoBusqueda | None:
        """La búsqueda local H2 de `vecinos_competencia` (es el `reparto`)."""
        return self.reparto if isinstance(self.reparto, ResultadoBusqueda) else None


def ejecutar(datos, traza: list | None = None) -> Resolucion:
    """Resuelve una variante con sus algoritmos genéricos; añade a `traza` una entrada
    por etapa (`{"etapa": ..., "pasos": [...]}`) si se pasa."""

    def etapa(nombre):
        if traza is None:
            return None
        pasos: list = []
        traza.append({"etapa": nombre, "pasos": pasos})
        return pasos

    if isinstance(datos, DatosCostos):
        seleccion = seleccionar_con_costos(datos.caso, datos.costos, datos.P, etapa("seleccion"))
        reparto: ResultadoReparto | None = None
        if datos.con_reparto:
            reparto = repartir(datos.caso, seleccion.indices, etapa("reparto"))
        return Resolucion("costos", seleccion, reparto, tuple(seleccion.indices))

    if isinstance(datos, DatosRondas):
        resultados = ejecutar_rondas(
            datos.caso, datos.topes, datos.T, datos.fallas, datos.politicas, datos.modelo, etapa("rondas")
        )
        return Resolucion("rondas", politicas=tuple(resultados), comparacion=comparar(resultados))

    seleccion = None
    if datos.k is not None:
        seleccion = seleccionar(datos.caso, etapa("seleccion"), k=datos.k)
        A = tuple(seleccion.indices)
    else:
        A = tuple(range(datos.caso.N))
    vecinos = vecindad(datos.caso.N, datos.aristas)
    if datos.variante == "vecinos_aditivo":
        reparto = repartir_aditivo(datos.caso, A, vecinos, datos.gamma, datos.h, datos.topes, etapa("reparto"))
        return Resolucion(datos.variante, seleccion, reparto, A)
    h1 = repartir_competencia(datos.caso, A, vecinos, datos.gamma, datos.topes, etapa("reparto"))
    h2 = busqueda_local(datos.caso, A, vecinos, datos.gamma, datos.topes, h1.asignacion, etapa("busqueda_local"))
    return Resolucion(datos.variante, seleccion, h2, A, h1=h1)


# ---------- camino A: variantes desde un caso de la docente (sección 3.5) ----------


@dataclass(frozen=True)
class VarianteArmada:
    """`estado` es `ok` (con `datos`), `no_aplica` (con `motivo`) o `invalido` (con `errores`)."""

    variante: str
    estado: str
    datos: object = None
    motivo: str | None = None
    errores: list[ErrorValidacion] = field(default_factory=list)


def armar_camino_a(leido, pedidas, opciones: Opciones) -> list[VarianteArmada]:
    """Arma los datos de cada variante pedida a partir de un caso leído.

    Solo un caso válido del formato de la docente trae los datos de las variantes; a
    otro, cada variante se le reporta `no_aplica`. Si falta un campo que la variante
    necesita, también es `no_aplica`, con el campo en el motivo; los errores de los
    campos presentes (sección 3.5.5) la dejan `invalido` sin afectar a las demás. Los
    campos del objeto `variantes` tienen prioridad sobre `opciones`.
    """
    pedidas = tuple(pedidas)
    if leido.formato != "docente" or leido.caso is None or leido.datos is None:
        motivo = "requiere el formato de la docente" if leido.formato != "docente" else "el caso es inválido"
        return [VarianteArmada(v, "no_aplica", motivo=motivo) for v in pedidas]

    datos = leido.datos
    errores = validar_variantes(datos, pedidas)
    variantes = datos.get("variantes")
    if not isinstance(variantes, dict):
        variantes = {}
    armadas = []
    for variante in pedidas:
        faltan = _faltantes(datos, variante)
        if faltan:
            armadas.append(VarianteArmada(variante, "no_aplica", motivo="falta " + ", ".join(faltan)))
        elif errores[variante]:
            armadas.append(VarianteArmada(variante, "invalido", errores=errores[variante]))
        else:
            armadas.append(VarianteArmada(variante, "ok", _armar(leido.caso, datos, variantes, variante, opciones)))
    return armadas


def _faltantes(datos: dict, variante: str) -> list[str]:
    parametros = datos["parametros"]
    if variante == "costos":
        faltan = [
            f"nodos[{i}].costo_participacion"
            for i, nodo in enumerate(datos["nodos"])
            if "costo_participacion" not in nodo
        ]
        if "presupuesto_costos_participacion_por_ronda" not in parametros:
            faltan.insert(0, "parametros.presupuesto_costos_participacion_por_ronda")
        return faltan
    if variante == "rondas" and "numero_rondas" not in parametros:
        return ["parametros.numero_rondas"]
    return []


def _numero(valor):
    """Un número de la entrada como entero si representa uno; si no, como real."""
    entero = como_entero(valor)
    return entero if entero is not None else float(valor)


def _armar(caso: Caso, datos: dict, variantes: dict, variante: str, opciones: Opciones):
    nodos = datos["nodos"]
    topes = tuple(como_entero(nodo["presupuesto_total_nodo"]) for nodo in nodos)
    if variante == "costos":
        costos = tuple(float(nodo["costo_participacion"]) for nodo in nodos)
        P = _numero(datos["parametros"]["presupuesto_costos_participacion_por_ronda"])
        return DatosCostos(caso, costos, P, True)

    if variante == "rondas":
        T = como_entero(datos["parametros"]["numero_rondas"])
        B_por_ronda = caso.B
        politica = normalizar(variantes["politica"]) if "politica" in variantes else opciones.politica
        modelo = normalizar(variantes["modelo_rondas"]) if "modelo_rondas" in variantes else opciones.modelo_rondas
        q = float(variantes["q"]) if "q" in variantes else opciones.q
        semilla = como_entero(variantes["semilla"]) if "semilla" in variantes else opciones.semilla
        modo, por_ronda = "sorteadas", None
        if "fallas" in variantes:
            ids = {texto_id(nodo["id"]) for nodo in nodos}
            fallas = leer_fallas(variantes["fallas"], "variantes.fallas", T, ids, [], [])
            if fallas.modo == "fijadas":
                modo, por_ronda = "fijadas", fallas.por_ronda
            else:
                q = fallas.q if fallas.q is not None else q
                semilla = fallas.semilla if fallas.semilla is not None else semilla
        if modo == "fijadas":
            q = semilla = None
        caso_total = replace(caso, B=B_por_ronda * T)
        return DatosRondas(caso_total, topes, T, modo, por_ronda, q, semilla, politicas_de(politica), modelo, B_por_ronda)

    posicion = {texto_id(nodo["id"]): i for i, nodo in enumerate(nodos)}
    aristas = tuple((posicion[texto_id(a["u"])], posicion[texto_id(a["v"])]) for a in datos["grafo"])
    campo = "gamma_aditivo" if variante == "vecinos_aditivo" else "gamma_competencia"
    gamma = float(variantes[campo]) if campo in variantes else getattr(opciones, campo)
    return DatosVecinos(variante, caso, aristas, gamma, None, topes, caso.k)
