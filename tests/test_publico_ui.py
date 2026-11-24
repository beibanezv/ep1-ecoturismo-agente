"""Regresiones de la build pública: sesión por navegador, tope global y clima."""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app.py"
CODIGO = APP.read_text(encoding="utf-8")
ARBOL = ast.parse(CODIGO)


def cuerpo_de(nombre: str) -> str:
    for nodo in ARBOL.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and nodo.name == nombre:
            return ast.get_source_segment(CODIGO, nodo) or ""
    raise AssertionError(f"No se encontró {nombre}")


def test_sesion_publica_es_por_navegador():
    assert "id_sesion_navegador(st.session_state) if publica" in CODIGO
    assert 'sesion = "publico" if publica' not in CODIGO


def test_tope_global_se_aplica_en_preparar_y_consultar():
    for nombre in ("_ejecutar", "_consultar"):
        cuerpo = cuerpo_de(nombre)
        assert "LIMITADOR_GLOBAL.permitir()" in cuerpo, f"{nombre} no aplica el tope global"


def test_clima_publico_tiene_boton_propio():
    assert 'if publica:\n    comparar_clima = st.button("Consultar pronóstico regional"' in CODIGO
