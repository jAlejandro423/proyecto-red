"""Formato de variante (sección 2.8): detección, sinónimos, avisos, E22–E24 y subcasos.

Prueba 16 de la sección 7. Los modelos que arma el adaptador se comparan campo por
campo con los construidos a mano en `modelos_monitor.py` (Fase 11).
"""

import copy
import math
import random
from dataclasses import replace

import pytest

from modelos_monitor import VARIANTES, cargar, variante_1, variante_2, variante_3
from src.conjunta import Cobertura, Influencia
from src.formato_variante import ArchivoVariante, es_formato_variante, leer_variante
from src.lector import CasoLeido, leer_caso, leer_entrada
from src.modelo import UtilidadLog, UtilidadTabla, UtilidadTruncada
from src.rondas import POLITICAS, matriz_fallas_fijada, matriz_fallas_sorteada
from src.variantes import DatosCostos, DatosRondas, DatosVecinos, Opciones, ejecutar
from src.vecinos import vecindad

CASOS = VARIANTES.parent


def leer(datos, nombre="prueba", opciones=None):
    return leer_variante(copy.deepcopy(datos), nombre, opciones)


def unico(datos, **kwargs):
    archivo = leer(datos, **kwargs)
    assert len(archivo.subcasos) == 1
    return archivo.subcasos[0]


def codigos(subcaso):
    return [e.codigo for e in subcaso.errores]


def mismos_nodos(caso, esperado):
    assert caso.N == esperado.N
    assert caso.universo == esperado.universo
    assert caso.pesos_universo == esperado.pesos_universo
    assert caso.nodos == esperado.nodos
    assert caso.conjunta == esperado.conjunta


# ---------- detección y lectura ----------


@pytest.mark.parametrize("archivo", ["variante_1.json", "variante_2.json", "variante_3.json"])
def test_detecta_los_archivos_del_monitor(archivo):
    assert es_formato_variante(cargar(archivo))
    leido = leer_entrada(VARIANTES / archivo)
    assert isinstance(leido, ArchivoVariante)
    assert all(s.errores == [] and s.datos is not None for s in leido.subcasos)


@pytest.mark.parametrize("archivo", ["ejemplo_01.json", "entrada_G2_red_15_nodos.json", "invalido_01.json"])
def test_propio_y_docente_se_leen_igual_que_antes(archivo):
    import json

    datos = json.loads((CASOS / archivo).read_text(encoding="utf-8"))
    assert not es_formato_variante(datos)
    leido = leer_entrada(CASOS / archivo)
    assert isinstance(leido, CasoLeido)
    assert leido == leer_caso(CASOS / archivo)


def test_raiz_que_no_es_objeto_o_json_ilegible(tmp_path):
    ruta = tmp_path / "x.json"
    ruta.write_text("[1, 2]", encoding="utf-8")
    assert [e.codigo for e in leer_entrada(ruta).errores] == ["E01"]
    ruta.write_text("{no", encoding="utf-8")
    assert [e.codigo for e in leer_entrada(ruta).errores] == ["E01"]


def test_nombre_del_caso():
    datos = cargar("variante_1.json")
    assert leer(datos, "archivo").nombre == "variante_1"
    del datos["caso"]
    assert leer(datos, "archivo").nombre == "archivo"
    datos["nombre"] = "otro"
    assert leer(datos, "archivo").nombre == "otro"
    datos["nombre"] = "  "
    assert leer(datos, "archivo").nombre == "archivo"


def test_subcasos_en_orden_y_claves():
    archivo = leer(cargar("variante_3.json"))
    assert [s.clave for s in archivo.subcasos] == ["aditivo", "competencia"]
    assert [s.variante for s in archivo.subcasos] == ["vecinos_aditivo", "vecinos_competencia"]
    assert unico(cargar("variante_1.json")).clave is None


# ---------- modelos iguales a los construidos a mano ----------


def test_variante_1_modelo():
    caso, costos, P = variante_1()
    s = unico(cargar("variante_1.json"))
    assert s.variante == "costos"
    assert isinstance(s.datos, DatosCostos)
    mismos_nodos(s.datos.caso, caso)
    assert s.datos.costos == costos
    assert s.datos.P == P
    assert s.datos.con_reparto is False
    assert s.avisos == []
    assert s.parametros == {"N": 10, "k": None, "B": None, "W": 12, "universo": 12, "f": "cobertura"}


def test_variante_2_modelo():
    caso, topes, T, por_ronda = variante_2()
    s = unico(cargar("variante_2.json"))
    assert isinstance(s.datos, DatosRondas)
    d = s.datos
    mismos_nodos(d.caso, caso)
    assert (d.caso.k, d.caso.B) == (caso.k, caso.B)
    assert d.topes == topes and d.T == T
    assert d.fallas == matriz_fallas_fijada(por_ronda, [n.id for n in caso.nodos])
    assert d.modo_fallas == "fijadas" and d.q is None and d.semilla is None
    assert d.politicas == POLITICAS and d.modelo == "por_ronda"
    # politica y modelo_rondas no vienen: se usan los de la línea de comandos, con aviso.
    assert len(s.avisos) == 2
    assert any("politica" in a for a in s.avisos) and any("modelo_rondas" in a for a in s.avisos)


@pytest.mark.parametrize("subcaso", ["aditivo", "competencia"])
def test_variante_3_modelo(subcaso):
    caso, aristas, gamma, h, topes = variante_3(subcaso)
    archivo = leer(cargar("variante_3.json"))
    s = next(x for x in archivo.subcasos if x.clave == subcaso)
    d = s.datos
    assert isinstance(d, DatosVecinos)
    assert d.caso.nodos == caso.nodos and d.caso.B == caso.B
    assert vecindad(d.caso.N, d.aristas) == vecindad(caso.N, aristas)
    assert d.gamma == gamma and d.h == h and d.topes == topes and d.k is None
    assert s.avisos == []


# ---------- sinónimos, normalización y campos desconocidos ----------


def test_sinonimos_con_mayusculas_tildes_y_guiones():
    datos = cargar("variante_1.json")
    datos["parametros"] = {
        "Variante": "Costos de participación",
        "Presupuesto-Participación W": 12,
        "Función F": "cobertura",
        "comentario": "ignorado",
    }
    datos["participantes"] = [
        {"Nodo": n["id"], "Costo": n["costo_participacion"], "Cobertura": n["cubre"], "color": "rojo"}
        for n in datos.pop("nodos")
    ]
    datos["extra"] = {"lo": "que sea"}
    s = unico(datos)
    assert s.errores == []
    caso, costos, P = variante_1()
    mismos_nodos(s.datos.caso, caso)
    assert s.datos.costos == costos and s.datos.P == P


def test_parametros_en_la_raiz_y_estructura_en_parametros():
    datos = cargar("variante_1.json")
    datos["W"] = datos["parametros"].pop("presupuesto_participacion_W")
    datos["parametros"]["nodos"] = datos.pop("nodos")
    s = unico(datos)
    assert s.errores == [] and s.datos.P == 12


def test_dos_sinonimos_usa_el_primero_con_aviso():
    datos = cargar("variante_1.json")
    datos["parametros"]["W"] = 1
    s = unico(datos)
    assert s.datos.P == 12
    assert any("presupuesto_participacion_W" in a and "W" in a for a in s.avisos)


def test_numero_nodos_distinto_o_no_entero_es_aviso():
    datos = cargar("variante_1.json")
    datos["parametros"]["numero_nodos"] = 12
    s = unico(datos)
    assert s.errores == [] and s.datos.caso.N == 10
    assert any("12" in a and "10" in a for a in s.avisos)
    datos["parametros"]["numero_nodos"] = "diez"
    s = unico(datos)
    assert s.errores == [] and len(s.avisos) == 1


def test_k_en_costos_se_ignora_con_aviso():
    datos = cargar("variante_1.json")
    datos["parametros"]["k"] = 3
    s = unico(datos)
    assert s.errores == [] and any("k" in a for a in s.avisos)


def test_ids_enteros_y_etiquetas_enteras_se_comparan_como_texto():
    datos = cargar("variante_1.json")
    for i, n in enumerate(datos["nodos"]):
        n["id"] = i + 1
        n["cubre"] = [int(e[1:]) for e in n["cubre"]]
    s = unico(datos)
    assert s.errores == []
    caso, _, _ = variante_1()
    assert [n.cubre for n in s.datos.caso.nodos] == [n.cubre for n in caso.nodos]
    assert [n.id for n in s.datos.caso.nodos] == list(range(1, 11))


def test_etiqueta_repetida_en_un_nodo_es_aviso():
    datos = cargar("variante_1.json")
    datos["nodos"][0]["cubre"].append("e1")
    s = unico(datos)
    assert s.errores == [] and any("nodos[0]" in a for a in s.avisos)
    assert s.datos.caso.nodos[0].cubre == variante_1()[0].nodos[0].cubre


# ---------- E22, E23 y otros errores ----------


def test_e22_lista_los_valores_aceptados():
    datos = cargar("variante_1.json")
    datos["parametros"]["variante"] = "presupuesto_raro"
    s = unico(datos)
    assert codigos(s) == ["E22"] and s.variante is None
    assert "costos_participacion" in s.errores[0].detalle and "grafo_competencia" in s.errores[0].detalle
    datos["parametros"]["variante"] = 7
    assert codigos(unico(datos)) == ["E02"]


def test_e23_nombra_el_campo_y_sus_sinonimos():
    datos = cargar("variante_1.json")
    del datos["parametros"]["presupuesto_participacion_W"]
    del datos["nodos"][3]["costo_participacion"]
    s = unico(datos)
    assert codigos(s) == ["E23", "E23"]
    detalles = [e.detalle for e in s.errores]
    assert (
        "falta parametros.presupuesto_participacion_W (sinónimos: presupuesto_participacion, "
        "presupuesto_costos_participacion_por_ronda, W, P)"
    ) in detalles
    assert "falta nodos[3].costo_participacion (sinónimos: costo)" in detalles


def test_e23_sin_datos_de_f_nombra_cubre():
    datos = cargar("variante_1.json")
    for n in datos["nodos"]:
        del n["cubre"]
    s = unico(datos)
    assert codigos(s) == ["E23"] and "cubre" in s.errores[0].detalle


def test_errores_nombran_el_subcaso_y_no_bloquean_los_demas():
    datos = cargar("variante_3.json")
    datos["competencia"]["parametros"]["gamma"] = 2
    archivo = leer(datos)
    aditivo, competencia = archivo.subcasos
    assert aditivo.errores == [] and aditivo.datos is not None
    assert codigos(competencia) == ["E21"] and competencia.datos is None
    assert competencia.errores[0].detalle.startswith("competencia: ")
    assert competencia.variante == "vecinos_competencia"


@pytest.mark.parametrize(
    "cambio, codigo",
    [
        (lambda d: d["nodos"][1].update(id="N01"), "E04"),
        (lambda d: d["nodos"][2].update(costo_participacion=0), "E18"),
        (lambda d: d["nodos"][2].update(costo_participacion="dos"), "E02"),
        (lambda d: d["nodos"][2].update(costo_participacion=math.inf), "E09"),
        (lambda d: d["parametros"].update(presupuesto_participacion_W=-1), "E19"),
        (lambda d: d["parametros"].update(presupuesto_participacion_W=True), "E02"),
        (lambda d: d["nodos"][0].update(cubre="e1"), "E02"),
        (lambda d: d.update(nodos=[]), "E12"),
        (lambda d: d.update(nodos={"a": 1}), "E02"),
        (lambda d: d.update(parametros=[1]), "E01"),
    ],
)
def test_errores_de_costos(cambio, codigo):
    datos = cargar("variante_1.json")
    cambio(datos)
    s = leer(datos).subcasos
    errores = [e.codigo for sub in s for e in sub.errores] if s else ["E01"]
    assert codigo in errores


def test_costos_con_b_reparte_y_sin_utilidad_es_e23():
    datos = cargar("variante_2.json")
    datos["parametros"] = {"variante": "costos", "W": 6, "B": 5}
    for n in datos["nodos"]:
        n["costo_participacion"] = 1
    s = unico(datos)
    assert s.errores == [] and s.datos.con_reparto and s.datos.caso.B == 5
    del datos["nodos"][4]["utilidad"]
    s = unico(datos)
    assert codigos(s) == ["E23"] and "nodos[4].utilidad" in s.errores[0].detalle


def test_utilidad_lista_no_concava_nombra_el_nodo():
    datos = cargar("variante_2.json")
    datos["nodos"][0]["utilidad"] = [0, 1, 5]
    s = unico(datos)
    assert codigos(s) == ["E08"] and "nodos[0].utilidad" in s.errores[0].detalle


def test_utilidad_como_objeto_y_coeficiente():
    datos = cargar("variante_2.json")
    datos["nodos"][0]["utilidad"] = {"tipo": "log", "a": 2, "b": 1}
    datos["nodos"][1]["utilidad"] = {"tipo": "tabla", "valores": [0, 4, 6]}
    del datos["nodos"][2]["utilidad"]
    datos["nodos"][2]["coeficiente_utilidad"] = 3
    s = unico(datos)
    assert s.errores == []
    nodos = s.datos.caso.nodos
    assert nodos[0].utilidad == UtilidadTruncada(UtilidadLog(2.0, 1.0), 1)
    assert nodos[1].utilidad == UtilidadTruncada(UtilidadTabla((0.0, 4.0, 6.0)), 1)
    assert nodos[2].utilidad == UtilidadLog(3.0, 1.0, tope=1)
    datos["nodos"][0]["utilidad"] = {"tipo": "raro"}
    datos["nodos"][1]["utilidad"] = {"tipo": "tabla"}
    datos["nodos"][3]["utilidad"] = {"valores": [0, 1]}
    s = unico(datos)
    assert codigos(s) == ["E10", "E23", "E23"]


def test_h_no_concava_nombra_h():
    datos = cargar("variante_3.json")
    datos["aditivo"]["h"] = [0, 1, 5]
    s = leer(datos).subcasos[0]
    assert codigos(s) == ["E08"] and "h" in s.errores[0].detalle


def test_h_ausente_es_ln_con_aviso():
    datos = cargar("variante_3.json")
    del datos["aditivo"]["h"]
    s = leer(datos).subcasos[0]
    assert s.errores == [] and s.datos.h is None and any("h" in a for a in s.avisos)


def test_gamma_ausente_toma_la_opcion_con_aviso():
    datos = cargar("variante_3.json")
    del datos["aditivo"]["parametros"]["gamma"]
    del datos["competencia"]["parametros"]["gamma"]
    aditivo, competencia = leer(datos, opciones=Opciones(gamma_aditivo=0.25, gamma_competencia=0.75)).subcasos
    assert aditivo.datos.gamma == 0.25 and competencia.datos.gamma == 0.75
    assert any("gamma" in a for a in aditivo.avisos)


def test_aristas_lista_de_dos_repetidas_lazos_e_ids_desconocidos():
    datos = cargar("variante_3.json")
    grafo = datos["aditivo"]["grafo"]
    grafo[0] = [grafo[0]["u"], grafo[0]["v"]]
    grafo.append({"origen": grafo[1]["v"], "destino": grafo[1]["u"]})
    s = leer(datos).subcasos[0]
    assert s.errores == [] and any("grafo[" in a for a in s.avisos)
    assert vecindad(10, s.datos.aristas) == vecindad(10, variante_3("aditivo")[1])
    grafo.append({"u": "N01", "v": "N01"})
    grafo.append({"u": "N01", "v": "N99"})
    grafo.append({"u": "N01"})
    assert codigos(leer(datos).subcasos[0]) == ["E14", "E13", "E23"]


def test_vecinos_sin_grafo_o_sin_b_es_e23():
    datos = cargar("variante_3.json")
    del datos["aditivo"]["grafo"]
    del datos["competencia"]["parametros"]["presupuesto_ruido_B"]
    aditivo, competencia = leer(datos).subcasos
    assert codigos(aditivo) == ["E23"] and "grafo" in aditivo.errores[0].detalle
    assert codigos(competencia) == ["E23"] and "presupuesto_ruido_B" in competencia.errores[0].detalle


# ---------- vecinos con k ----------


def _variante_3_con_cubre(k):
    datos = cargar("variante_3.json")
    for sub in ("aditivo", "competencia"):
        datos[sub]["parametros"]["cupo_participantes_k"] = k
        for i, n in enumerate(datos[sub]["nodos"]):
            n["cubre"] = [f"e{i}", f"e{i + 1}"]
    return datos


def test_vecinos_con_k_y_cubre_selecciona_primero():
    from src.seleccion import seleccionar

    aditivo, competencia = leer(_variante_3_con_cubre(3)).subcasos
    for s in (aditivo, competencia):
        assert s.errores == [] and s.datos.k == 3
        assert isinstance(s.datos.caso.conjunta, Cobertura)
        resolucion = ejecutar(s.datos)
        esperada = seleccionar(replace(s.datos.caso, k=3)).indices
        assert resolucion.participantes == tuple(esperada)
        assert resolucion.seleccion is not None


def test_vecinos_con_k_fuera_de_rango_es_e12():
    aditivo, _ = leer(_variante_3_con_cubre(11)).subcasos
    assert codigos(aditivo) == ["E12"]


def test_vecinos_con_k_sin_datos_de_f_ignora_k():
    datos = cargar("variante_3.json")
    datos["aditivo"]["parametros"]["k"] = 3
    s = leer(datos).subcasos[0]
    assert s.errores == [] and s.datos.k is None and any("k" in a for a in s.avisos)
    assert ejecutar(s.datos).participantes == tuple(range(10))


# ---------- influencia ----------


def test_costos_con_influencia():
    import json

    docente = json.loads((CASOS / "entrada_G2_red_15_nodos.json").read_text(encoding="utf-8"))
    datos = {
        "parametros": {"variante": "costos", "W": 24, "f": "influencia"},
        "nodos": docente["nodos"],
        "grafo": docente["grafo"],
    }
    s = unico(datos)
    assert s.errores == []
    base = leer_caso(CASOS / "entrada_G2_red_15_nodos.json").caso
    assert isinstance(s.datos.caso.conjunta, Influencia)
    assert s.datos.caso.conjunta == base.conjunta
    assert s.parametros["f"] == "influencia"
    # Sin texto de f y sin cubre, también es influencia.
    del datos["parametros"]["f"]
    assert unico(datos).datos.caso.conjunta == base.conjunta
    datos["grafo"][0]["peso_influencia"] = 3
    assert codigos(unico(datos)) == ["E15"]


def test_texto_de_f_no_reconocido_usa_cobertura_con_aviso():
    datos = cargar("variante_1.json")
    datos["parametros"]["f"] = "algo raro"
    s = unico(datos)
    assert s.errores == [] and any("algo raro" in a for a in s.avisos)


# ---------- rondas y fallas (E24) ----------


def test_rondas_parametros_y_e20():
    datos = cargar("variante_2.json")
    datos["parametros"]["politica"] = "Concentrada"
    datos["parametros"]["modelo_rondas"] = "acumulada"
    s = unico(datos)
    assert s.datos.politicas == ("concentrada",) and s.datos.modelo == "acumulada" and s.avisos == []
    datos["parametros"]["numero_rondas"] = 0
    datos["parametros"]["politica"] = "otra"
    assert codigos(unico(datos)) == ["E20", "E21"]


def test_rondas_decreciente_es_e21():
    datos = cargar("variante_2.json")
    datos["parametros"]["politica"] = "decreciente"
    s = unico(datos)
    assert codigos(s) == ["E21"] and s.datos is None


def test_rondas_b_por_ronda_es_valor_por_ronda():
    datos = cargar("variante_2.json")
    datos["parametros"]["presupuesto_ruido_por_ronda_B"] = datos["parametros"].pop("presupuesto_ruido_B")
    s = unico(datos)
    assert s.errores == [] and s.datos.caso.B == 45 and s.parametros["B"] == 45
    aviso = [a for a in s.avisos if "presupuesto_ruido_por_ronda_B" in a]
    assert len(aviso) == 1 and "15" in aviso[0] and "45" in aviso[0]


def test_rondas_b_total_no_se_multiplica():
    s = unico(cargar("variante_2.json"))
    assert s.datos.caso.B == 15 and s.parametros["B"] == 15
    assert not any("presupuesto_ruido_por_ronda_B" in a for a in s.avisos)


def test_rondas_obligatorios():
    datos = cargar("variante_2.json")
    del datos["parametros"]["numero_rondas"]
    del datos["parametros"]["cupo_participantes_por_ronda_k"]
    del datos["nodos"][0]["presupuesto_total_nodo"]
    s = unico(datos)
    assert codigos(s) == ["E23", "E23", "E23"]


@pytest.mark.parametrize(
    "fallas",
    [
        {"modo": "fijadas", "por_ronda": [["N01"], []]},
        {"modo": "fijadas", "por_ronda": [["N01"], [], ["N77"]]},
        {"modo": "quien sabe", "por_ronda": [[], [], []]},
        {"modo": "aleatorias", "q": 1.5},
        {"modo": "aleatorias", "semilla": 1.5},
        {"modo": "fijadas"},
        "ninguna",
    ],
)
def test_e24(fallas):
    datos = cargar("variante_2.json")
    datos["fallas"] = fallas
    assert codigos(unico(datos)) == ["E24"]


def test_fallas_lista_directa_y_modo_deducido():
    datos = cargar("variante_2.json")
    por_ronda = datos["fallas"]["por_ronda"]
    esperado = unico(datos).datos.fallas
    datos["fallas"] = por_ronda
    assert unico(datos).datos.fallas == esperado
    datos["fallos"] = {"fallan": por_ronda}
    del datos["fallas"]
    assert unico(datos).datos.fallas == esperado
    datos["fallos"]["fallan"][0].append("N09")  # repetido en la misma ronda: no es error
    assert unico(datos).datos.fallas == esperado


def test_fallas_sorteadas_y_ausentes():
    datos = cargar("variante_2.json")
    datos["fallas"] = {"modo": "Sorteo", "q": 0.3, "semilla": 7}
    d = unico(datos).datos
    assert d.modo_fallas == "sorteadas" and (d.q, d.semilla) == (0.3, 7)
    assert d.fallas == matriz_fallas_sorteada(7, 0.3, 3, 10)
    del datos["fallas"]
    s = unico(datos, opciones=Opciones(q=0.2, semilla=5))
    assert s.datos.fallas == matriz_fallas_sorteada(5, 0.2, 3, 10)
    assert any("fallas" in a for a in s.avisos)


# ---------- archivos alterados: nunca un error interno ----------

VALORES_RAROS = [None, True, "x", "", [], {}, [[]], -1, 0, 0.5, 1e308, math.inf, math.nan, ["N01", "N02"], {"tipo": "log"}]


def _alterar(objeto, rng):
    """Cambia, borra o agrega una clave en algún objeto o lista del JSON."""
    contenedores = []

    def recorrer(x):
        if isinstance(x, (dict, list)):
            contenedores.append(x)
            for v in x.values() if isinstance(x, dict) else x:
                recorrer(v)

    recorrer(objeto)
    destino = rng.choice(contenedores)
    if isinstance(destino, dict) and destino:
        clave = rng.choice(list(destino))
        accion = rng.random()
        if accion < 0.3:
            del destino[clave]
        else:
            destino[clave] = copy.deepcopy(rng.choice(VALORES_RAROS))
    elif isinstance(destino, list) and destino:
        destino[rng.randrange(len(destino))] = copy.deepcopy(rng.choice(VALORES_RAROS))


@pytest.mark.parametrize("archivo", ["variante_1.json", "variante_2.json", "variante_3.json"])
def test_archivos_alterados_nunca_fallan(archivo):
    rng = random.Random(2026)
    original = cargar(archivo)
    for _ in range(300):
        datos = copy.deepcopy(original)
        for _ in range(rng.randint(1, 3)):
            _alterar(datos, rng)
        resultado = leer_variante(datos, "alterado")
        for s in resultado.subcasos:
            assert (s.datos is None) == bool(s.errores)
            assert all(e.codigo in {"E01", "E02", "E04", "E07", "E08", "E09", "E10", "E12", "E13", "E14",
                                    "E15", "E16", "E17", "E18", "E19", "E20", "E21", "E22", "E23", "E24"}
                       for e in s.errores)
            # Un B o un T enorme (1e308 es un entero válido) no es un error, solo trabajo largo.
            if s.datos is not None and s.datos.caso.B <= 1000 and getattr(s.datos, "T", 0) <= 1000:
                ejecutar(s.datos)
