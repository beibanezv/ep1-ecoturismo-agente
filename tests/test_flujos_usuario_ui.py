"""Flujos A-D con UI aislada, dados ficticios y clientes stub (sin red real)."""
import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_chat_preparacion import Rerun, ui  # noqa: F401 - fixture compartida

RAIZ = Path(__file__).resolve().parents[1]


def test_flujo_a_opciones_elegir_preparar_y_registrar_sin_ids(ui, monkeypatch):
    import tools.reserva

    st, espacio, llamadas = ui
    registradas = []
    monkeypatch.setattr(tools.reserva, "crear_reserva", lambda *a: registradas.append(a) or {
        "ruta": "tmp/solicitud.json", "duplicado": False, "reserva": {},
    })
    st.accion, st.mensaje = "Enviar", "quiero un paseo suave en Chiloé"
    espacio["_consultar"] = lambda *a, **k: {
        "texto": "Opciones del catálogo", "borrador": {"paquete_id": "PAQ-019", "fecha": "2027-01-30"},
    }
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Cliente Ficticio", "flujo-a", True)
    assert st.session_state["chat_borrador"]["paquete_id"] == "PAQ-019"

    st.accion = "Preparar este itinerario"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Cliente Ficticio", "flujo-a", True)
    assert st.session_state["resultado"]["paquete_id"] == "PAQ-019"
    assert st.session_state["resultado"]["fecha"] == "2027-01-30"

    st.accion, st.mensaje = "Registrar solicitud", ""
    with pytest.raises(Rerun):
        espacio["_dialog_reservar"](
            st.session_state["resultado"], "2027-01-09", "Cliente Ficticio", True, "flujo-a"
        )
    assert registradas and registradas[0][0] == "PAQ-019"
    assert registradas[0][1] == "2027-01-30"


def test_flujo_b_conflicto_motivo_alternativa_y_reverificacion(ui, monkeypatch):
    import tools.alternativas_chat

    st, espacio, llamadas = ui
    st.session_state["chat_revision"] = {
        "datos": {"paquete_id": "PAQ-019", "fecha": "2027-01-30", "detalle": "guia no disponible"},
        "accion": "fechas",
    }
    monkeypatch.setattr(
        tools.alternativas_chat, "buscar_opciones",
        lambda pid, fecha: {"fechas": ["2027-02-06"], "paquetes": []},
    )
    vistos = []

    def consultar(*a, **k):
        vistos.append(k)
        return {"texto": "Otra fecha", "borrador": {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}}

    espacio["_consultar"] = consultar
    st.accion, st.mensaje = "Enviar", "¿por qué no se puede?"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Cliente Ficticio", "flujo-b", True)
    assert vistos and vistos[0]["revisacion"]["detalle"] == "guia no disponible"

    espacio["_ejecutar"] = lambda *a, **k: st.session_state.update({
        "resultado": {"paquete_id": "PAQ-019", "fecha": "2027-02-06", "conflicto": False}
    }) or True
    st.accion = "Replanificar el 06/02/2027"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Cliente Ficticio", "flujo-b", True)
    assert st.session_state["chat_borrador"]["fecha"] == "2027-02-06"
    assert not st.session_state.get("chat_revision")


def test_flujo_c_clima_desconocido_y_fallo_de_escritura_son_recuperables(ui, monkeypatch):
    import tools.reserva

    st, espacio, llamadas = ui
    codigo = (RAIZ / "app.py").read_text(encoding="utf-8")
    arbol = ast.parse(codigo)
    panel = next(n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == "_paquete_html")
    cuerpo = ast.unparse(panel)
    assert "VERIFICACIÓN PENDIENTE" in cuerpo
    assert "estado_verificacion" in cuerpo

    def fallar(*a, **k):
        raise OSError("disco no disponible")

    monkeypatch.setattr(tools.reserva, "crear_reserva", fallar)
    espacio["_reservar"](
        {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}, "2027-01-09", "Cliente Ficticio", "", True
    )
    assert st.session_state.get("reservando") is False
    assert not st.session_state.get("reserva")
    assert any("Reserva no registrada" in t for t in st.textos)


def test_flujo_d_cambiar_contexto_invalida_el_resultado_anterior(ui):
    st, espacio, llamadas = ui
    st.session_state["resultado"] = {
        "origen": "chat", "contexto_preparacion": {"consulta": "kayak", "seleccion": "PAQ-019", "fecha": "2027-01-30"},
        "thread_id": "flujo-d", "modo_ejecucion": "falso", "paquete_id": "PAQ-019", "fecha": "2027-01-30",
    }
    firma = espacio["firma_preparacion"](st.session_state["resultado"])
    assert espacio["preparacion_vigente"](
        st.session_state["resultado"], origen="chat", sesion_id="flujo-d",
        modo_ejecucion="falso", consulta="kayak", paquete_id="PAQ-019", fecha="2027-01-30",
    )
    for cambios in (
        {"fecha": "2027-02-06"}, {"paquete_id": "PAQ-020"}, {"sesion_id": "otra"},
        {"modo_ejecucion": "groq"},
    ):
        args = dict(origen="chat", sesion_id="flujo-d", modo_ejecucion="falso",
                    consulta="kayak", paquete_id="PAQ-019", fecha="2027-01-30")
        args.update(cambios)
        assert not espacio["preparacion_vigente"](st.session_state["resultado"], **args), cambios


def test_evidencia_de_flujos_explica_gaps_sin_llamarlos_validacion_real():
    ruta = RAIZ / "docs" / "evidencia" / "flujos-usuario-ui.md"
    texto = ruta.read_text(encoding="utf-8").lower()
    for necesario in ("flujo a", "flujo b", "flujo c", "flujo d", "1366", "390",
                      "navegador real", "h03", "b05"):
        assert necesario in texto, necesario
