"""Pruebas de la CLI con las variantes (secciones 4.5–4.7 de la especificación)."""

import json
import shutil

import pytest

from src.salida_variantes import COLUMNAS_VARIANTES
from tests.test_cli import CASOS_EJEMPLO, ejecutar, leer_json, leer_resumen

VARIANTES = CASOS_EJEMPLO / "variantes"
DOCENTE = CASOS_EJEMPLO / "entrada_G2_red_15_nodos.json"
EJEMPLO = CASOS_EJEMPLO / "ejemplo_01.json"


def _encabezado(salida):
    return (salida / "resumen.csv").read_text(encoding="utf-8").splitlines()[0].split(",")


def _filas(salida):
    return {(f["caso"], f["variante"]): f for f in leer_resumen(salida)}


# ---------------------------------------------------------------- camino B


@pytest.fixture(scope="module")
def camino_b(tmp_path_factory):
    salida = tmp_path_factory.mktemp("camino_b")
    proceso = ejecutar("--input", VARIANTES, "--output", salida)
    return proceso, salida


def test_camino_b_termina_bien_y_cuenta_subcasos(camino_b):
    proceso, _ = camino_b
    assert proceso.returncode == 0, proceso.stderr
    # control (1) + variante_1 (1) + variante_2 (1) + variante_3 (2 subcasos)
    assert "5 casos, 5 resueltos" in proceso.stdout


def test_camino_b_carpetas(camino_b):
    _, salida = camino_b
    for carpeta in ("control_competencia", "variante_1", "variante_2", "variante_3/aditivo", "variante_3/competencia"):
        assert (salida / carpeta / "resultado.json").is_file(), carpeta
        assert (salida / carpeta / "traza.json").is_file(), carpeta


def test_camino_b_encabezado_variantes(camino_b):
    _, salida = camino_b
    assert _encabezado(salida) == list(COLUMNAS_VARIANTES)


def test_variante_1_valores_de_referencia(camino_b):
    _, salida = camino_b
    r = leer_json(salida / "variante_1" / "resultado.json")
    assert r["formato"] == "variante" and r["variante"] == "costos"
    assert r["seleccion"]["nodos"] == ["N01", "N08", "N05", "N02"]
    assert r["seleccion"]["utilidad_conjunta"] == 12.0
    assert r["seleccion"]["costo_total"] == 12.0
    assert r["reparto"] is None
    assert r["garantia"]["reparto"] is None
    assert r["verificacion_optimo"]["parte2"]["f_optimo"] == 12.0


def test_variante_2_salidas_de_rondas(camino_b):
    _, salida = camino_b
    r = leer_json(salida / "variante_2" / "resultado.json")
    assert len(r["avisos"]) == 2
    totales = {p["politica"]: p["utilidad_total"] for p in r["politicas"]}
    assert totales == {"uniforme": 344.0, "concentrada": 326.0}
    assert r["ganadora"] == "uniforme"
    for politica in r["politicas"]:
        assert "presupuesto_sin_usar" in politica
        for ronda in politica["rondas"]:
            for clave in ("asignado", "disponible", "sobrante", "presupuesto_restante"):
                assert clave in ronda
            assert ronda["reparto"]["presupuesto_usado"] + ronda["sobrante"] == ronda["disponible"]
        # Exactos por ronda (camino B los ejecuta siempre).
        assert len(politica["verificacion_optimo"]) == len(politica["rondas"])


def test_variante_3_aditivo(camino_b):
    _, salida = camino_b
    r = leer_json(salida / "variante_3" / "aditivo" / "resultado.json")
    assert r["subcaso"] == "aditivo"
    assert r["reparto"]["utilidad_total"] == 118.0
    assert r["verificacion_optimo"]["parte1"]["utilidad_optima"] == 118.0


def test_variante_3_competencia_h1_y_busqueda_local(camino_b):
    _, salida = camino_b
    r = leer_json(salida / "variante_3" / "competencia" / "resultado.json")
    reparto = r["reparto"]
    assert reparto["utilidad_total"] == 18.0
    assert reparto["asignacion"]["N09"] == 2
    assert reparto["h1"]["utilidad_total"] == 16.0
    assert reparto["h1"]["asignacion"]["N10"] == 2
    assert len(reparto["busqueda_local"]["movimientos"]) == 1
    assert r["verificacion_optimo"]["parte1"]["razon_h1"] == 0.8889
    assert set(r["tiempos_ms"]) >= {"reparto", "busqueda_local", "total"}


def test_control_competencia(camino_b):
    _, salida = camino_b
    r = leer_json(salida / "control_competencia" / "resultado.json")
    assert r["reparto"]["h1"]["utilidad_total"] == 7.0
    assert r["reparto"]["utilidad_total"] == 9.0
    assert r["verificacion_optimo"]["parte1"]["utilidad_optima"] == 9.0
    assert r["verificacion_optimo"]["parte1"]["razon_h1"] == 0.7778


def test_camino_b_filas_csv(camino_b):
    _, salida = camino_b
    filas = _filas(salida)
    assert filas[("variante_2", "rondas:uniforme")]["utilidad_total"] == "344.0"
    assert filas[("variante_2", "rondas:concentrada")]["utilidad_total"] == "326.0"
    assert filas[("variante_3/aditivo", "vecinos_aditivo")]["utilidad_total"] == "118.0"
    assert filas[("variante_1", "costos")]["razon_seleccion"] == "1.0"


def test_consola_es_ascii_y_legible(camino_b):
    proceso, _ = camino_b
    assert proceso.stdout.isascii()
    assert "variante_2 [rondas, modelo por_ronda] ok" in proceso.stdout
    assert "2 avisos: ver resultado.json" in proceso.stdout


# ------------------------------------------------- opciones y prioridades


def test_politica_fija_da_una_sola_politica(tmp_path):
    proceso = ejecutar("--input", VARIANTES / "variante_2.json", "--output", tmp_path, "--politica", "uniforme")
    assert proceso.returncode == 0, proceso.stderr
    r = leer_json(tmp_path / "variante_2" / "resultado.json")
    assert [p["politica"] for p in r["politicas"]] == ["uniforme"]


def test_modelo_rondas_acumulada(tmp_path):
    proceso = ejecutar(
        "--input", VARIANTES / "variante_2.json", "--output", tmp_path, "--modelo-rondas", "acumulada"
    )
    assert proceso.returncode == 0, proceso.stderr
    r = leer_json(tmp_path / "variante_2" / "resultado.json")
    assert r["parametros"]["modelo_rondas"] == "acumulada"
    totales = {p["politica"]: p["utilidad_total"] for p in r["politicas"]}
    assert totales == {"uniforme": 324.0, "concentrada": 326.0}
    assert r["ganadora"] == "concentrada"


def test_valores_del_archivo_mandan_sobre_la_cli(tmp_path):
    datos = json.loads((VARIANTES / "variante_2.json").read_text(encoding="utf-8"))
    datos["parametros"]["politica"] = "concentrada"
    datos["parametros"]["modelo_rondas"] = "por_ronda"
    ruta = tmp_path / "v2.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    salida = tmp_path / "out"
    proceso = ejecutar(
        "--input", ruta, "--output", salida, "--politica", "uniforme", "--modelo-rondas", "acumulada"
    )
    assert proceso.returncode == 0, proceso.stderr
    r = leer_json(salida / "v2" / "resultado.json")
    assert [p["politica"] for p in r["politicas"]] == ["concentrada"]
    assert r["parametros"]["modelo_rondas"] == "por_ronda"
    assert "avisos" not in r or not r["avisos"]


def test_limite_trabajo_cero_omite_los_exactos(tmp_path):
    proceso = ejecutar("--input", VARIANTES / "variante_1.json", "--output", tmp_path, "--limite-trabajo", "0")
    assert proceso.returncode == 0, proceso.stderr
    r = leer_json(tmp_path / "variante_1" / "resultado.json")
    assert r["verificacion_optimo"]["parte2"]["omitida"]
    assert "optimo omitido" in proceso.stdout


@pytest.mark.parametrize(
    "argumentos",
    [
        ("--variantes", "foo"),
        ("--q", "2"),
        ("--limite-trabajo", "-1"),
        ("--politica", "decreciente"),
        ("--modelo-rondas", "otra"),
    ],
)
def test_argumentos_invalidos_salen_con_2(tmp_path, argumentos):
    proceso = ejecutar("--input", EJEMPLO, "--output", tmp_path, *argumentos)
    assert proceso.returncode == 2


# ---------------------------------------------------------------- camino A


@pytest.fixture(scope="module")
def camino_a(tmp_path_factory):
    salida = tmp_path_factory.mktemp("camino_a")
    proceso = ejecutar("--input", DOCENTE, "--output", salida, "--variantes", "todas", "--verificar")
    return proceso, salida


def test_camino_a_subcarpetas(camino_a):
    proceso, salida = camino_a
    assert proceso.returncode == 0, proceso.stderr
    caso = salida / "entrada_G2_red_15_nodos"
    for variante in ("base", "costos", "rondas", "vecinos_aditivo", "vecinos_competencia"):
        assert (caso / variante / "resultado.json").is_file(), variante


def test_camino_a_base_igual_que_sin_variantes(camino_a, tmp_path):
    _, salida = camino_a
    ejecutar("--input", DOCENTE, "--output", tmp_path, "--verificar")
    sola = leer_json(tmp_path / "entrada_G2_red_15_nodos" / "resultado.json")
    base = leer_json(salida / "entrada_G2_red_15_nodos" / "base" / "resultado.json")
    assert base["variante"] == "base"
    assert "garantia" in base
    claves = list(base)
    assert claves.index("garantia") == claves.index("tiempos_ms") - 1
    for clave in ("parametros", "seleccion", "reparto", "verificacion_optimo"):
        assert base[clave] == sola[clave]


def test_camino_a_valores_de_referencia(camino_a):
    _, salida = camino_a
    filas = _filas(salida)
    caso = "entrada_G2_red_15_nodos"
    assert filas[(caso, "base")]["f_S"] == "145.5795"
    assert filas[(caso, "base")]["utilidad_total"] == "88.564"
    assert filas[(caso, "costos")]["f_S"] == "145.9911"
    assert filas[(caso, "costos")]["utilidad_total"] == "95.9552"
    assert filas[(caso, "rondas:uniforme")]["utilidad_total"] == "272.0606"
    assert filas[(caso, "rondas:concentrada")]["utilidad_total"] == "263.9273"
    assert filas[(caso, "vecinos_aditivo")]["utilidad_total"] == "107.9406"
    assert filas[(caso, "vecinos_competencia")]["utilidad_total"] == "67.4397"


def test_camino_a_sin_verificar_no_imprime_optimo(tmp_path):
    proceso = ejecutar("--input", DOCENTE, "--output", tmp_path, "--variantes", "costos")
    assert proceso.returncode == 0, proceso.stderr
    assert "optimo" not in proceso.stdout
    r = leer_json(tmp_path / "entrada_G2_red_15_nodos" / "costos" / "resultado.json")
    assert r["verificacion_optimo"] is None


def test_formato_propio_da_no_aplica(tmp_path):
    proceso = ejecutar("--input", EJEMPLO, "--output", tmp_path, "--variantes", "costos,rondas")
    assert proceso.returncode == 0, proceso.stderr
    r = leer_json(tmp_path / "ejemplo_01" / "costos" / "resultado.json")
    assert r == {
        "caso": "ejemplo_01",
        "estado": "no_aplica",
        "variante": "costos",
        "motivo": "requiere el formato de la docente",
    }
    assert not (tmp_path / "ejemplo_01" / "costos" / "traza.json").exists()
    assert (tmp_path / "ejemplo_01" / "base" / "resultado.json").is_file()
    assert not (tmp_path / "ejemplo_01" / "vecinos_aditivo").exists()
    variantes = [f["variante"] for f in leer_resumen(tmp_path)]
    assert variantes == ["base", "costos", "rondas"]


# --------------------------------------------- recursivo y lotes mixtos


@pytest.fixture
def lote_mixto(tmp_path):
    entrada = tmp_path / "entrada"
    (entrada / "variantes").mkdir(parents=True)
    shutil.copy(EJEMPLO, entrada / "ejemplo_01.json")
    shutil.copy(VARIANTES / "variante_1.json", entrada / "variantes" / "variante_1.json")
    return entrada


def test_sin_recursivo_ignora_subcarpetas(lote_mixto, tmp_path):
    salida = tmp_path / "out"
    proceso = ejecutar("--input", lote_mixto, "--output", salida)
    assert proceso.returncode == 0, proceso.stderr
    assert "1 casos, 1 resueltos" in proceso.stdout
    assert not (salida / "variantes").exists()
    # Sin archivo de variante ni --variantes: el encabezado de la primera entrega.
    assert "variante" not in _encabezado(salida)


def test_recursivo_lote_mixto_usa_encabezado_de_variantes(lote_mixto, tmp_path):
    salida = tmp_path / "out"
    proceso = ejecutar("--input", lote_mixto, "--output", salida, "--recursivo")
    assert proceso.returncode == 0, proceso.stderr
    assert "2 casos, 2 resueltos" in proceso.stdout
    assert (salida / "variantes" / "variante_1" / "resultado.json").is_file()
    assert _encabezado(salida) == list(COLUMNAS_VARIANTES)
    filas = _filas(salida)
    assert ("ejemplo_01", "base") in filas
    assert ("variantes/variante_1", "costos") in filas
