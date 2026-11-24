"""Recorrido visible de Streamlit, con el motor sustituido por datos ficticios."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def pantalla(monkeypatch):
    import dotenv
    from agent import orquestacion
    from agent import reasoning_loop

    llamadas = []

    def responder(agente, consulta, **opciones):
        llamadas.append((consulta, opciones))
        return SimpleNamespace(
            paquete_id="PAQ-003", paquete_original_id=None, texto="Propuesta de prueba",
            conflicto=False, detalle_conflicto="", fuentes_citadas=["PAQ-003"],
            replanificado=False, archivo_trace="", modo=opciones["modo"], borrador=None,
        )

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(reasoning_loop, "AgentePlanificador", lambda **k: None)
    monkeypatch.setattr(orquestacion, "ejecutar_turno", responder)
    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30,
    ).run()
    assert not app.exception
    return app, llamadas


def _accion(app, etiqueta):
    return next((boton for boton in app.button if boton.label == etiqueta), None)


def test_pedido_y_fecha_se_verifican_en_un_solo_paso(pantalla):
    app, llamadas = pantalla
    principal = [b.label for b in app.main.button if b.proto.type == "primary"]
    assert principal == ["Verificar condiciones"]
    assert app.main.text_area(key="consulta").value
    assert app.main.text_input(key="fecha").value
    assert not llamadas

    _accion(app, "Verificar condiciones").click().run()
    assert not app.exception
    assert len(llamadas) == 1
    assert llamadas[0][1]["fecha"] == "2027-01-09"
    assert _accion(app, "Revisar solicitud") is not None
    assert app.session_state["reserva"] is None


def test_editar_fecha_retira_el_paso_de_solicitud(pantalla):
    app, _ = pantalla
    boton = _accion(app, "Verificar condiciones")
    assert boton is not None
    boton.click().run()
    assert _accion(app, "Revisar solicitud") is not None

    app.text_input(key="fecha").set_value("2027-02-10").run()
    assert not app.exception
    assert _accion(app, "Revisar solicitud") is None
    assert _accion(app, "Verificar condiciones") is not None


def test_cambiar_modo_o_sesion_retira_el_paso_de_solicitud(pantalla):
    app, _ = pantalla
    _accion(app, "Verificar condiciones").click().run()
    assert _accion(app, "Revisar solicitud") is not None

    app.toggle(key="fake").set_value(False).run()
    assert _accion(app, "Revisar solicitud") is None


def test_elegir_caso_carga_pedido_y_fecha_sin_ejecutar_el_motor(pantalla):
    app, llamadas = pantalla
    pedido = app.main.text_area(key="consulta").value
    _accion(app, "Torres · Base Torres").click().run()
    assert not app.exception
    assert app.main.text_area(key="consulta").value != pedido
    assert app.main.text_input(key="fecha").value
    assert not llamadas


def test_consultar_sin_preparar_muestra_la_respuesta(pantalla):
    app, llamadas = pantalla
    _accion(app, "Consultar sin preparar itinerario").click().run()
    assert not app.exception
    assert llamadas[0][1]["modo"] == "consulta"
    assert any(m.value == "Propuesta de prueba" for m in app.markdown)
    assert _accion(app, "Revisar solicitud") is None
