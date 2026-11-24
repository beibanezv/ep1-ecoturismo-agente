"""T09: el panel filtra la corrida actual y separa datos operativos de simulación."""
import ast
from pathlib import Path

from agent.metricas import filtrar_mediciones, leer_metricas_detallado, resumen

CODIGO = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
ARBOL = ast.parse(CODIGO)


def _cuerpo(nombre):
    for nodo in ARBOL.body:
        if isinstance(nodo, ast.FunctionDef) and nodo.name == nombre:
            return ast.get_source_segment(CODIGO, nodo) or ""
    raise AssertionError(f"falta {nombre}")


BASE = {"modo": "determinista", "operacion": "planificar", "trace_id": "traza-1", "sesion_id": "S1"}
REGISTROS = [
    {**BASE, "latencia_ms": 10.0, "tokens_entrada": 3, "tokens_salida": 2},
    {**BASE, "trace_id": "traza-2", "latencia_ms": 30.0},
    {"modo": "groq", "operacion": "planificar", "trace_id": "traza-3", "latencia_ms": 900.0},
    {"modo": "determinista", "operacion": "conversar", "trace_id": "traza-4", "latencia_ms": 50.0},
    {"operacion": "planificar", "latencia_ms": 5.0},
]


def test_filtrar_plan_falso_no_incluye_real_chat_ni_legado():
    filtrado = filtrar_mediciones(REGISTROS, modo="determinista", operacion="planificar")
    assert len(filtrado["seleccionadas"]) == 2
    assert len(filtrado["legado"]) == 1
    assert len(filtrado["ignoradas"]) == 2
    r = resumen(filtrado["seleccionadas"])
    assert r["n"] == 2
    assert r["p50"] == 20.0
    assert r["p95"] == 30.0


def test_filtro_por_trace_id_y_sesion():
    filtrado = filtrar_mediciones(REGISTROS, trace_id="traza-2", sesion_id="S1")
    assert [m["latencia_ms"] for m in filtrado["seleccionadas"]] == [30.0]
    assert len(filtrado["ignoradas"]) == 3


def test_leer_metricas_detallado_ignora_lineas_corruptas(tmp_path):
    archivo = tmp_path / "metricas.jsonl"
    archivo.write_text(
        '{"operacion":"planificar","modo":"determinista","latencia_ms":12}\n'
        "linea rota\n"
        '{"operacion":"planificar","modo":"groq","latencia_ms":90}\n',
        encoding="utf-8",
    )
    detalle = leer_metricas_detallado(archivo)
    assert len(detalle["registros"]) == 2
    assert detalle["ignoradas"] == [2]
    assert leer_metricas_detallado(tmp_path / "no-existe.jsonl")["registros"] == []


def test_resumen_separa_errores_degradaciones_y_tokens():
    datos = [
        {**BASE, "latencia_ms": 10, "error": "boom", "tokens_entrada": 3, "tokens_salida": 2},
        {**BASE, "latencia_ms": 20, "degradado": "clima desconocido", "tokens_entrada": 4, "tokens_salida": None},
    ]
    r = resumen(datos)
    assert r["errores_tecnicos"] == 1
    assert r["degradaciones"] == 1
    assert r["tokens_entrada"] == 7
    assert r["tokens_salida"] == 2
    assert r["periodo"] == {"desde": 10, "hasta": 20}


def test_panel_filtra_por_la_corrida_actual_no_el_ultimo_renglon():
    cuerpo = _cuerpo("_dashboard_html")
    assert "filtrar_mediciones(" in cuerpo
    assert "resultado" in cuerpo and "trace_id" in cuerpo
    for texto in ("Filtros:", "N/D", "pico Python", "registros ignorados"):
        assert texto in cuerpo


def test_dashboard_no_usa_el_historico_global_como_resumen():
    cuerpo = _cuerpo("_dashboard_html")
    assert "leer_metricas()" not in cuerpo
    assert "resumen(mediciones)" not in cuerpo
