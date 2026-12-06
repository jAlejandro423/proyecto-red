"""Prueba de reproducir_evidencia.py (sección 7, ítem 20)."""

import csv
import importlib.util
import json
import re

import pytest

import experimentos
import reproducir_evidencia

TABLAS = (
    *(f"tiempos_{nombre}.tex" for nombre in experimentos.EXPERIMENTOS_TIEMPO),
    "ajustes.tex",
    "e5_razon.tex",
    "e6_rondas.tex",
    "e7_global.tex",
    "e7_grupos.tex",
    "traza_docente_seleccion.tex",
    "traza_docente_reparto.tex",
    "traza_variante_1.tex",
    "traza_variante_2_por_ronda.tex",
    "traza_variante_2_acumulada.tex",
    "traza_variante_3_aditivo.tex",
    "traza_variante_3_competencia.tex",
    "traza_control_competencia.tex",
)


@pytest.fixture(scope="module")
def evidencia(tmp_path_factory):
    salida = tmp_path_factory.mktemp("evidencia")
    viejo = salida / "casos" / "viejo.txt"
    viejo.parent.mkdir(parents=True)
    viejo.write_text("de una corrida anterior", encoding="utf-8")
    ajeno = salida / "notas.txt"
    ajeno.write_text("no lo genera el script", encoding="utf-8")
    assert reproducir_evidencia.main(["--rapido", "--salida", str(salida)]) == 0
    return salida


def test_cada_caso_de_control_da_su_codigo_esperado(evidencia):
    with open(evidencia / "casos" / "indice.csv", encoding="utf-8", newline="") as archivo:
        indice = list(csv.DictReader(archivo))
    assert [f["caso"] for f in indice] == [c[0] for c in reproducir_evidencia.CASOS_CONTROL]
    for fila in indice:
        assert fila["codigo"] == fila["codigo_esperado"], fila["caso"]
        assert fila["comando"].startswith("python main.py --input ")
    assert {f["caso"]: f["codigo"] for f in indice}["invalido_01"] == "1"


def test_cada_tabla_tiene_su_fuente_y_un_tabular_cerrado(evidencia):
    carpeta = evidencia / "tablas_manual"
    assert sorted(p.name for p in carpeta.glob("*.tex")) == sorted(TABLAS)
    for nombre in TABLAS:
        texto = (carpeta / nombre).read_text(encoding="utf-8")
        assert texto.startswith("% Generado por reproducir_evidencia.py desde "), nombre
        assert texto.count(r"\begin{tabular}") == texto.count(r"\end{tabular}") == 1, nombre
        assert r"\toprule" in texto and r"\bottomrule" in texto, nombre
        assert "\t" not in texto, nombre


def test_resumen_nombra_cada_grafica_y_tabla_y_todas_existen(evidencia):
    resumen = (evidencia / "RESUMEN.md").read_text(encoding="utf-8")
    rutas = set(re.findall(r"`((?:casos|experimentos|tablas_manual)/[^`\s]+\.(?:png|pdf|tex|csv))`", resumen))
    for nombre in TABLAS:
        assert f"tablas_manual/{nombre}" in rutas, nombre
    if importlib.util.find_spec("matplotlib"):
        for nombre in (*experimentos.EXPERIMENTOS_TIEMPO, "e6_rondas", "e7_competencia"):
            assert f"experimentos/{nombre}.png" in rutas and f"experimentos/{nombre}.pdf" in rutas, nombre
    for ruta in rutas:
        assert (evidencia / ruta).is_file(), ruta


def test_resumen_tiene_los_valores_de_referencia(evidencia):
    resumen = (evidencia / "RESUMEN.md").read_text(encoding="utf-8")
    assert "S = {0, 2}, f = 6, utilidad = 16.5917" in resumen
    assert "f = 145.5795, utilidad = 88.5640" in resumen
    assert "costo = 12 / 12" in resumen
    assert "uniforme 344, concentrada 326" in resumen
    assert "Commit del código: " in resumen


def test_borra_lo_que_ya_no_genera_y_respeta_lo_ajeno(evidencia):
    assert not (evidencia / "casos" / "viejo.txt").exists()
    assert (evidencia / "notas.txt").is_file()


def test_entorno_registra_el_commit(evidencia):
    entorno = json.loads((evidencia / "entorno.json").read_text(encoding="utf-8"))
    assert {"commit", "codigo_modificado", "semilla", "python", "fecha"} <= set(entorno)
    assert "duracion_s" not in entorno


def test_repeticiones_invalidas_dan_codigo_2(tmp_path):
    with pytest.raises(SystemExit) as salida:
        reproducir_evidencia.main(["--repeticiones", "0", "--salida", str(tmp_path)])
    assert salida.value.code == 2
