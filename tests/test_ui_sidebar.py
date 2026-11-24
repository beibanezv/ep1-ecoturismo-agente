"""Regresiones de la UI: la sidebar debe poder reabrirse y el estado vacío debe explicarlo."""
import ast
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app.py"


def css_inyectado() -> str:
    """Lee el CSS real del app sin importarlo (importar ejecutaría Streamlit)."""
    arbol = ast.parse(APP.read_text(encoding="utf-8"))
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign):
            for destino in nodo.targets:
                if isinstance(destino, ast.Name) and destino.id == "CSS":
                    return ast.literal_eval(nodo.value)
    raise AssertionError("No se encontró la constante CSS en app.py")


def test_toolbar_no_oculta_el_boton_de_reapertura():
    """Ocultar stToolbar esconde stExpandSidebarButton: la sidebar queda irreversible."""
    css = css_inyectado()
    reglas = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    culpables = [
        selector.strip()
        for selector, cuerpo in reglas
        if re.search(r'data-testid=["\']stToolbar["\']', selector)
        and re.search(r"display\s*:\s*none", cuerpo)
    ]
    assert culpables == [], f"El toolbar se oculta y no se puede reabrir la sidebar: {culpables}"


def test_estado_vacio_explica_como_reabrir_la_sidebar():
    """Si el usuario cerró el panel, el copy debe decir cómo volver a abrirlo."""
    codigo = APP.read_text(encoding="utf-8")
    assert "reabr" in codigo.lower(), "El estado vacío no indica cómo reabrir el panel lateral"
