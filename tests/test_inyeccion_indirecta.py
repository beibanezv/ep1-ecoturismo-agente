"""Datos no confiables (recuerdos) no deben inyectarse como instrucciones."""
import ast
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parents[1] / "agent" / "reasoning_loop.py"
CODIGO = ARCHIVO.read_text(encoding="utf-8")


def test_recuerdos_se_sanean_antes_de_entrar_como_herramienta():
    arbol = ast.parse(CODIGO)
    usos = [
        ast.get_source_segment(CODIGO, nodo)
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.ListComp)
        and isinstance(nodo.elt, ast.Tuple)
        and len(nodo.elt.elts) == 2
    ]
    inyecciones = [
        uso for uso in usos
        if uso and "r.fuente" in uso and "r.texto" in uso and "recuerdos" in uso
    ]
    assert inyecciones, "no se encontró la inyección de recuerdos como herramientas"
    assert all("sanear_no_confiable" in uso for uso in inyecciones), (
        "los recuerdos se pasan crudos; una instrucción guardada podría interpretarse como orden"
    )


def test_historial_del_chat_ya_sanea_antes_de_prompt():
    assert CODIGO.count("sanear_no_confiable(texto[:2000])") == 1
