"""Regresiones de UI: el chat debe mostrar la respuesta y los casos deben dar feedback."""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app.py"
CODIGO = APP.read_text(encoding="utf-8")
ARBOL = ast.parse(CODIGO)


def cuerpo_de(nombre: str) -> str:
    for nodo in ARBOL.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and nodo.name == nombre:
            return ast.get_source_segment(CODIGO, nodo) or ""
    raise AssertionError(f"No se encontró la función {nombre} en app.py")


def test_consultar_devuelve_la_respuesta_y_no_hace_rerun():
    """El caller necesita el texto para mostrarlo en el chat antes de rerunear."""
    cuerpo = cuerpo_de("_consultar")
    assert "return consulta_resultado" in cuerpo, "_consultar no devuelve la respuesta"
    assert "st.rerun()" not in cuerpo, "_consultar rerunea antes de que el chat pueda mostrar la respuesta"


def test_chat_guarda_y_muestra_el_turno_del_agente():
    """Enviar no puede dejar solo el 'Tú:': la respuesta debe entrar al historial."""
    cuerpo = cuerpo_de("_dialog_chat")
    assert "_consultar(" in cuerpo, "El chat no llama a _consultar"
    assert '"Agente"' in cuerpo, "El chat no guarda la respuesta como turno del agente"


def test_chat_pasa_historial_al_asesor_no_solo_el_ultimo_pedido():
    dialogo = cuerpo_de("_dialog_chat")
    assert "contexto = historial" in dialogo and "historial=contexto" in dialogo
    cuerpo = cuerpo_de("_consultar")
    assert "ejecutar_turno(" in cuerpo
    assert 'modo="chat"' in cuerpo and "historial=historial" in cuerpo


def test_lectura_no_muestra_estado_vacio_cuando_ya_hay_respuesta():
    """Si Consultar respondió, el cartel 'aparece con la propuesta' es ruido."""
    cuerpo = cuerpo_de("_dialog_lectura")
    assert "elif not consulta_resultado" in cuerpo, "Lectura muestra estado vacío junto a la respuesta"


def test_consultar_expone_el_marcador_de_saludo():
    """La UI necesita saber si la respuesta fue un saludo para no tratarla como rechazo."""
    cuerpo = cuerpo_de("_consultar")
    assert '"saludo"' in cuerpo, "_consultar no guarda si la respuesta fue un saludo"


def test_chat_limpia_el_campo_despues_de_enviar():
    """El texto enviado debe desaparecer del input (en el screenshot quedaba 'hola')."""
    cuerpo = cuerpo_de("_dialog_chat")
    # Streamlit prohibe asignar st.session_state[key] despues de instanciar el
    # widget con ese key: se rota el key para que el proximo input nazca vacio.
    assert 'key=f"chat_pregunta_{numero}"' in cuerpo, "El input del chat no usa un key rotativo"
    assert 'st.session_state["chat_numero"] = numero + 1' in cuerpo, "El chat no rota el key al enviar"


def test_chat_muestra_ejemplos_cuando_esta_vacio():
    """Sin historial, el usuario no sabe qué preguntar."""
    cuerpo = cuerpo_de("_dialog_chat")
    assert "no historial" in cuerpo or "not historial" in cuerpo, "El chat no da ayuda inicial"


def test_paquete_no_muestra_saludo_como_sin_alternativa():
    """Si escriben 'hola' en Preparar, no debe aparecer como conflicto de itinerario."""
    cuerpo = cuerpo_de("_paquete_html")
    assert '"saludo"' in cuerpo, "El panel trata el saludo como un itinerario fallido"


def test_bienvenida_del_chat_no_muestra_prompts_de_prueba():
    """Un turista no escribe IDs de paquete: la ayuda debe sonar natural."""
    cuerpo = cuerpo_de("_dialog_chat")
    assert "PAQ-" not in cuerpo, "La bienvenida muestra códigos internos"
    assert "Ejemplos:" not in cuerpo, "La bienvenida parece una lista de comandos"


def test_copy_de_la_ui_es_espanol_neutro():
    """Sin voseo ni modismos rioplatenses en los textos que ve el usuario."""
    voseo = ("Contame", "Probá", "tenés", "Elegí", "Abrí", "prepará", "reabrilo", "confirmá")
    for nombre in ("_dialog_chat", "_paquete_html", "_dialog_reservar", "_preparar"):
        try:
            cuerpo = cuerpo_de(nombre)
        except AssertionError:
            continue
        for forma in voseo:
            assert forma not in cuerpo, f"{nombre} usa '{forma}' (no es español neutro)"
    # textos sueltos fuera de esas funciones
    for forma in voseo:
        assert forma not in CODIGO, f"app.py usa '{forma}' (no es español neutro)"
