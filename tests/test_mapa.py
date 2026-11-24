"""Coordenadas y accesibilidad del mapa sin importar la app de Streamlit."""
import ast
import json
import unicodedata
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
CODIGO = (RAIZ / "app.py").read_text(encoding="utf-8")
ARBOL = ast.parse(CODIGO)


def puntos(paquete_id):
    entorno = {"unicodedata": unicodedata}
    for nodo in ARBOL.body:
        if isinstance(nodo, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "_COORDENADAS" for t in nodo.targets
        ):
            exec(compile(ast.Module(body=[nodo], type_ignores=[]), "app.py", "exec"), entorno)
        if isinstance(nodo, ast.FunctionDef) and nodo.name in {"_sin_tildes", "_puntos_paquete"}:
            exec(compile(ast.Module(body=[nodo], type_ignores=[]), "app.py", "exec"), entorno)
    def cargar(pid):
        archivo = next((RAIZ / "data/internal/paquetes").glob(f"{pid}-*.json"), None)
        return json.loads(archivo.read_text(encoding="utf-8")) if archivo else None
    entorno["_cargar_paquete"] = cargar
    return entorno["_puntos_paquete"](paquete_id)


def test_lago_ranco_muestra_ambos_dias_en_el_mapa():
    lugares = puntos("PAQ-026")
    assert lugares and [p["lugar"] for p in lugares] == ["Lago Ranco", "Isla Huapi"]
    assert all(-41 < p["lat"] < -39 and -73 < p["lon"] < -72 for p in lugares)


@pytest.mark.parametrize("numero", range(17, 27))
def test_paquetes_nuevos_tienen_ubicaciones(numero):
    assert puntos(f"PAQ-{numero:03}")


def test_mapa_es_visible_y_ausencia_de_coordenadas_no_es_silenciosa():
    assert 'st.expander("Mapa aproximado del itinerario", expanded=True)' in CODIGO
    assert "No hay coordenadas verificadas" in CODIGO


def test_presets_no_asignan_nombre_al_usuario():
    for nodo in ARBOL.body:
        if isinstance(nodo, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id.startswith("CASO_") for t in nodo.targets
        ):
            assert ast.literal_eval(nodo.value).get("cliente") == ""
