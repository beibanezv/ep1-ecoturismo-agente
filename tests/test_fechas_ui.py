"""Los paneles de fechas se ejecutan desde el AST real de app.py."""
import ast
from contextlib import nullcontext
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest


class Rerun(Exception):
    pass


class Pantalla:
    def __init__(self, accion, estado=None):
        self.accion = accion
        self.session_state = estado or {}
        self.controles = []
        self.textos = []

    def button(self, texto, **kwargs):
        self.controles.append(texto)
        return texto == self.accion

    def caption(self, texto, **kwargs):
        self.textos.append(texto)

    def rerun(self):
        raise Rerun()


NOMBRES = {"_panel_fechas", "_panel_conflicto"}


@pytest.fixture
def paneles(monkeypatch):
    arbol = ast.parse((Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8"))
    nodos = [n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in NOMBRES]
    assert len(nodos) == 2, "faltan los paneles de fechas en app.py"
    for nodo in nodos:
        nodo.decorator_list = []
    espacio = {"date": date, "nullcontext": nullcontext, "st": None}
    exec(compile(ast.Module(body=nodos, type_ignores=[]), "app.py", "exec"), espacio)

    def crear(accion="", estado=None, fechas=()):
        st = Pantalla(accion, estado)
        espacio["st"] = st
        espacio["paquetes_sugeridos"] = lambda consulta: [
            {"id": "PAQ-001", "nombre": "Kayak en Chiloé"},
            {"id": "PAQ-002", "nombre": "Trekking en Torres del Paine"},
        ]
        espacio["fechas_para_paquete"] = lambda *a, **k: list(fechas)
        espacio["_cargar_paquete"] = lambda pid: {"nombre": "Kayak en Chiloé"}
        espacio["_sin_tildes"] = lambda s: s
        llamadas = []
        espacio["_ejecutar"] = lambda *a, **k: llamadas.append((a, k)) or True
        return st, espacio, llamadas

    espacio["crear"] = crear
    return espacio


def test_panel_fechas_ofrece_paseos_antes_de_pedir_fecha(paneles):
    st, espacio, llamadas = paneles["crear"]("Ver fechas: Kayak en Chiloé")
    with pytest.raises(Rerun):
        espacio["_panel_fechas"]("kayak en chiloe", "", "", "demo", False)
    assert st.session_state["paquete_elegido"] == "PAQ-001"
    assert llamadas == []


def test_panel_fechas_acepta_paquete_elegido_en_el_chat(paneles):
    st, espacio, llamadas = paneles["crear"](estado={}, fechas=())
    vistos = []
    espacio["fechas_para_paquete"] = lambda pid, referencia: vistos.append(pid) or ["2027-01-03"]

    espacio["_panel_fechas"]("trekking", "", "", "", False, pid_forzado="PAQ-002")

    assert vistos == ["PAQ-002"]
    assert st.controles == ["Preparar el 03/01/2027"]


def test_panel_fechas_prepara_con_un_clic_en_una_fecha_real(paneles):
    st, espacio, llamadas = paneles["crear"](
        "Preparar el 03/01/2027", {"paquete_elegido": "PAQ-001"}, ["2027-01-03"],
    )
    with pytest.raises(Rerun):
        espacio["_panel_fechas"]("kayak", "2027-01-02", "", "demo", False)
    assert llamadas[0][0] == ("kayak", "2027-01-03", "", "demo", False)
    assert llamadas[0][1]["paquete_id_elegido"] == "PAQ-001"
    assert st.session_state["fecha"] == "2027-01-03"


def test_panel_conflicto_ofrece_fechas_sin_abrir_chat(paneles):
    st, espacio, llamadas = paneles["crear"](
        "Preparar el 05/01/2027", fechas=["2027-01-05"],
    )
    resultado = {
        "conflicto": True, "detalle": "guia no disponible", "paquete_id": "PAQ-001",
    }
    with pytest.raises(Rerun):
        espacio["_panel_conflicto"](resultado, "kayak", "2027-01-02", "", "demo", False)
    assert any("guía no tiene agenda" in t for t in st.textos)
    assert llamadas[0][1]["paquete_id_elegido"] == "PAQ-001"


def test_panel_conflicto_ignora_otro_tipo_de_conflicto(paneles):
    st, espacio, llamadas = paneles["crear"]()
    espacio["_panel_conflicto"](
        {"conflicto": True, "detalle": "sendero cerrado", "paquete_id": "PAQ-001"},
        "kayak", "2027-01-02", "", "demo", False,
    )
    assert st.controles == [] and st.textos == [] and llamadas == []
