"""Prueba de humo de experimentos.py (sección 7, ítem 19)."""

import csv
import json
import sys

import pytest

import experimentos

ARCHIVOS_CSV = (
    "t_costos.csv",
    "t_rondas.csv",
    "t_aditivo.csv",
    "t_h1.csv",
    "t_h2.csv",
    "e1_reparto.csv",
    "e3_influencia.csv",
    "e5_razon.csv",
    "e6_rondas.csv",
    "e7_competencia.csv",
    "e7_resumen.csv",
    "ajustes.csv",
)


def leer(ruta):
    with open(ruta, encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


@pytest.fixture(scope="module")
def salida_rapida(tmp_path_factory):
    salida = tmp_path_factory.mktemp("experimentos")
    assert experimentos.main(["--rapido", "--salida", str(salida)]) == 0
    return salida


def test_escribe_todos_los_csv(salida_rapida):
    for nombre in ARCHIVOS_CSV:
        assert leer(salida_rapida / nombre), nombre
    entorno = json.loads((salida_rapida / "entorno.json").read_text(encoding="utf-8"))
    assert {"commit", "codigo_modificado", "semilla", "python"} <= set(entorno)


def test_cada_grafica_sale_en_png_y_pdf(salida_rapida):
    pytest.importorskip("matplotlib")
    nombres = [*experimentos.EXPERIMENTOS_TIEMPO, "e6_rondas", "e7_competencia"]
    for nombre in nombres:
        assert (salida_rapida / f"{nombre}.png").read_bytes()[1:4] == b"PNG", nombre
        assert (salida_rapida / f"{nombre}.pdf").read_bytes().startswith(b"%PDF"), nombre


def test_cada_experimento_de_tiempo_tiene_al_menos_cinco_tamanos(salida_rapida):
    ajustes = leer(salida_rapida / "ajustes.csv")
    assert {a["experimento"] for a in ajustes} == set(experimentos.EXPERIMENTOS_TIEMPO)
    for a in ajustes:
        assert int(a["tamanos"]) >= 5
        assert set(a) >= {"a_ms", "b_ms", "R2", "pendiente_loglog"}


def test_e7_respeta_h1_menor_igual_h2_menor_igual_optimo(salida_rapida):
    filas = leer(salida_rapida / "e7_competencia.csv")
    assert filas
    for f in filas:
        v1, v2, opt = float(f["V_h1"]), float(f["V_h2"]), float(f["V_opt"])
        assert v1 <= v2 + 1e-9
        assert v2 <= opt + 1e-6
        assert int(f["trabajo"]) <= experimentos.LIMITE_ENUMERACION
    total = leer(salida_rapida / "e7_resumen.csv")[-1]
    assert total["densidad"] == "todas"
    assert int(total["instancias"]) == len(filas)
    assert set(total) >= {"h2_mejora_a_h1", "razon_h1_media", "razon_h1_min", "razon_h2_media", "razon_h2_min", "iteraciones_media"}


def test_e5_respeta_las_cotas(salida_rapida):
    for f in leer(salida_rapida / "e5_razon.csv"):
        assert float(f["razon_base"]) >= experimentos.COTA_SELECCION - 1e-9
        assert float(f["razon_costos"]) >= experimentos.COTA_COSTOS - 1e-9


def test_determinista_salvo_tiempos(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for salida in (a, b):
        assert experimentos.main(["--rapido", "--salida", str(salida)]) == 0
    for nombre in ("e5_razon.csv", "e6_rondas.csv", "e7_competencia.csv", "e7_resumen.csv"):
        assert (a / nombre).read_text(encoding="utf-8") == (b / nombre).read_text(encoding="utf-8")


def test_sin_matplotlib_escribe_los_csv_y_avisa(tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "matplotlib", None)
    assert experimentos.main(["--rapido", "--salida", str(tmp_path)]) == 0
    assert "matplotlib" in capsys.readouterr().err
    assert (tmp_path / "e7_resumen.csv").is_file()
    assert not list(tmp_path.glob("*.png"))
    assert not list(tmp_path.glob("*.pdf"))


def test_repeticiones_invalidas_dan_codigo_2(tmp_path):
    with pytest.raises(SystemExit) as salida:
        experimentos.main(["--repeticiones", "0", "--salida", str(tmp_path)])
    assert salida.value.code == 2


def test_e6_separa_victorias_y_empates():
    filas = experimentos.e6_rondas(3, 2026)
    por = {}
    for f in filas:
        por.setdefault((f["modelo"], f["q"]), []).append(f)
    for grupo in por.values():
        assert len({f["empates"] for f in grupo}) == 1
        assert sum(f["ganadas"] for f in grupo) + grupo[0]["empates"] == grupo[0]["instancias"]
