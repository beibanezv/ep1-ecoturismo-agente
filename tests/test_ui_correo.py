"""Contrato de la vista previa del correo: redacta sin enviar ni mostrar nombres."""
import ast
from pathlib import Path

CODIGO = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")


def cuerpo_de(nombre):
    arbol = ast.parse(CODIGO)
    return next(
        nodo
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.FunctionDef) and nodo.name == nombre
    )


def test_reservar_ofrece_vista_previa_sin_enviar():
    cuerpo = ast.get_source_segment(CODIGO, cuerpo_de("_dialog_reservar"))
    assert '"Vista previa del correo"' in cuerpo
    assert "redactar_correo(" in cuerpo
    assert "st.code(" in cuerpo
    assert "enviar_correo(" not in cuerpo


def test_vista_previa_no_recibe_nombre_del_cliente():
    cuerpo = ast.get_source_segment(CODIGO, cuerpo_de("_dialog_reservar"))
    assert '"cliente": ""' in cuerpo


def test_vista_previa_guarda_el_borrador_que_luego_se_enva():
    dialogo = ast.get_source_segment(CODIGO, cuerpo_de("_dialog_reservar"))
    reservar = ast.get_source_segment(CODIGO, cuerpo_de("_reservar"))
    assert "correo_previsualizado" in dialogo
    assert "correo_previsualizado" in reservar
    assert "enviar_correo(" in reservar


def test_texto_de_reserva_no_promete_definitiva():
    reservar = ast.get_source_segment(CODIGO, cuerpo_de("_reservar"))
    assert "solicitud" in reservar.lower() or "no confirma" in reservar.lower()
