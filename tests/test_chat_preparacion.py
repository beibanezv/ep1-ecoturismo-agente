"""Ejecuta las funciones reales de UI con entradas y proveedor controlados."""
import ast
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest


class Rerun(Exception):
    pass


class Pantalla:
    def __init__(self, accion, estado=None, controles=None, textos=None):
        self.accion = accion
        self.session_state = estado or {}
        self.controles = controles if controles is not None else []
        self.textos = textos if textos is not None else []
        self.mensaje = ""

    def markdown(self, texto, **kwargs):
        self.textos.append(texto)

    caption = markdown
    info = markdown
    success = markdown
    error = markdown

    def button(self, texto, **kwargs):
        self.controles.append(texto)
        return texto == self.accion

    def text_input(self, *args, **kwargs):
        if "key" not in kwargs:
            return kwargs.get("value", "")
        return self.mensaje

    def spinner(self, *args):
        return nullcontext()

    def columns(self, *args, **kwargs):
        total = args[0] if args and isinstance(args[0], int) else len(args) or 2
        return tuple(
            Pantalla(self.accion, self.session_state, self.controles, self.textos)
            for _ in range(total)
        )

    def container(self, *args, **kwargs):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def code(self, texto, **kwargs):
        self.textos.append(texto)

    def empty(self):
        return SimpleNamespace(markdown=lambda *a: None, empty=lambda: None)

    def rerun(self):
        raise Rerun()


@pytest.fixture
def ui(tmp_path):
    llamadas = []
    resultado = SimpleNamespace(
        paquete_id="PAQ-019", paquete_original_id=None, texto="Propuesta real del motor",
        conflicto=False, detalle_conflicto="sin conflictos", fuentes_citadas=["PAQ-019"],
        replanificado=False, archivo_trace="", modo="plan",
    )
    agente = SimpleNamespace(planificar=lambda *a, **k: llamadas.append((a, k)) or resultado)
    st = Pantalla("Preparar este itinerario", {
        "chat_borrador": {"paquete_id": "PAQ-019", "fecha": "2027-01-30"},
        "chat_historial": [("Tú", "el 30 de enero de 2027")],
        "drawer": "chat",
    })
    espacio = {
        "st": st, "RAIZ": tmp_path, "N_PAQUETES": 26, "os": SimpleNamespace(getenv=lambda k: "configurada"),
        "LIMITADOR": SimpleNamespace(permitir=lambda k: True),
        "LIMITADOR_GLOBAL": SimpleNamespace(permitir=lambda: True),
        "nullcontext": nullcontext,
        "ClienteFalso": lambda: None, "ClienteLangChain": lambda: None,
        "AgentePlanificador": lambda **k: agente, "Trazador": lambda: None,
        "MemoriaAgente": lambda: SimpleNamespace(contexto_para_prompt=lambda *a, **k: ""),
        "ejecutar_turno": lambda ag, consulta, **k: (
            ag.conversar(consulta, **{c: k[c] for c in ("historial", "on_chunk", "borrador", "revisacion", "sesion_id") if c in k})
            if k.get("modo") == "chat" else
            ag.planificar(consulta, **{c: k[c] for c in ("fecha", "sesion_id", "modo", "on_chunk", "paquete_id_elegido") if c in k})
        ),
        "pronostico_determinista": None, "pronostico_en_cache": None,
        "_cargar_paquete": lambda pid: {"id": pid, "nombre": "Miradores y costas del Lago Llanquihue"},
        "_contar_lineas": lambda p: 0, "_leer_trace": lambda *a, **k: [],
    }
    arbol = ast.parse((Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8"))
    nombres = {
        "_dialog_chat", "_ejecutar", "_consultar", "_reservar", "_dialog_reservar",
        "_header_html", "firma_contexto", "firma_preparacion", "preparacion_vigente",
        "invalidar_preparacion", "_cambiar_caso", "_requiere_aceptacion",
    }
    espacio["_e"] = str
    nombres.add("_sin_tildes")
    import unicodedata
    espacio["unicodedata"] = unicodedata
    nodos = [n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in nombres]
    for nodo in nodos:
        nodo.decorator_list = []
    exec(compile(ast.Module(body=nodos, type_ignores=[]), "app.py", "exec"), espacio)
    principal = next(n for n in arbol.body if isinstance(n, ast.If)
                     and ast.unparse(n.test) == "resultado and resultado.get('paquete_id')")
    espacio["panel_principal"] = compile(ast.Module(body=[principal], type_ignores=[]), "app.py", "exec")
    return st, espacio, llamadas


def test_boton_chat_ejecuta_motor_con_seleccion_y_fecha_no_preset(ui):
    st, espacio, llamadas = ui
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert llamadas[0][1]["paquete_id_elegido"] == "PAQ-019"
    assert llamadas[0][1]["fecha"] == "2027-01-30"
    assert st.session_state["resultado"]["paquete_id"] == "PAQ-019"
    assert st.session_state["resultado"]["fecha"] == "2027-01-30"
    assert st.session_state["drawer"] is None
    assert st.session_state.get("reserva") is None


def test_no_hay_accion_de_preparar_sin_fecha(ui):
    st, espacio, llamadas = ui
    st.session_state["chat_borrador"]["fecha"] = None
    espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert "Preparar este itinerario" not in st.controles
    assert not llamadas


def test_limpiar_chat_elimina_borrador_para_no_preparar_un_pedido_viejo(ui):
    st, espacio, llamadas = ui
    st.accion = "Limpiar chat"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert not st.session_state.get("chat_borrador")
    assert st.session_state["chat_historial"] == []
    assert not llamadas


def test_preguntar_por_fechas_da_opciones_concretas_sin_llamar_al_modelo(ui, monkeypatch):
    import tools.alternativas_chat as alternativas

    st, espacio, llamadas = ui
    monkeypatch.setattr(alternativas, "buscar_opciones", lambda *a: {
        "fechas": ["2027-02-03", "2027-02-05"], "paquetes": [],
    })
    monkeypatch.setattr(alternativas, "fechas_flexibles", lambda *a, **k: [])
    st.accion = "Enviar"
    st.mensaje = "¿qué fechas tienes?"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)

    conversacion = " ".join(texto for _, texto in st.session_state["chat_historial"])
    assert "03/02/2027" in conversacion and "05/02/2027" in conversacion
    assert llamadas == []


def test_fecha_concreta_en_espanol_prepara_sin_repetir_lista(ui, monkeypatch):
    import tools.alternativas_chat as alternativas

    st, espacio, llamadas = ui
    monkeypatch.setattr(alternativas, "fechas_flexibles", lambda *a, **k: [
        "2026-11-25", "2026-11-26", "2026-12-01",
    ])
    st.accion = "Enviar"
    st.mensaje = "te estoy diciendo que quiero para 1 de diciembre de 2026"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2026-11-24", "Demo", "demo", False)
    assert llamadas[0][1]["fecha"] == "2026-12-01"
    assert llamadas[0][1]["paquete_id_elegido"] == "PAQ-019"


def test_fecha_concreta_sin_paquete_pregunta_cual(ui, monkeypatch):
    st, espacio, llamadas = ui
    st.session_state.pop("chat_borrador")
    st.accion = "Enviar"
    st.mensaje = "quiero para el 1 de diciembre de 2026"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2026-11-24", "Demo", "demo", False)
    conversacion = " ".join(texto for _, texto in st.session_state["chat_historial"])
    assert "qué paseo" in conversacion.lower()
    assert llamadas == []


def test_repetir_pregunta_tras_ofrecer_fechas_no_repite_lista(ui, monkeypatch):
    import tools.alternativas_chat as alternativas

    st, espacio, llamadas = ui
    monkeypatch.setattr(alternativas, "fechas_flexibles", lambda *a, **k: [
        "2026-11-25", "2026-11-26", "2026-12-01",
    ])
    st.session_state["chat_historial"] = [
        ("Tú", "¿qué fechas tienes?"),
        ("Agente", "Estas son las fechas concretas: 25/11/2026, 26/11/2026 y 01/12/2026."),
    ]
    st.accion = "Enviar"
    st.mensaje = "¿qué fechas tienes?"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2026-11-24", "Demo", "demo", False)
    conversacion = " ".join(texto for _, texto in st.session_state["chat_historial"])
    assert "elige una de esas fechas" in conversacion.lower()
    assert llamadas == []


def test_preguntar_por_fechas_sin_fecha_en_el_borrador_usa_la_fecha_actual(ui, monkeypatch):
    import tools.alternativas_chat as alternativas

    st, espacio, llamadas = ui
    recibidos = []

    def buscar(pid, fecha, **kwargs):
        recibidos.append((pid, fecha))
        return {"fechas": ["2027-02-03"], "paquetes": []}

    monkeypatch.setattr(alternativas, "buscar_opciones", buscar)
    monkeypatch.setattr(alternativas, "fechas_flexibles", lambda *a, **k: [])
    st.session_state["chat_borrador"] = {"paquete_id": "PAQ-006", "fecha": None}
    st.accion = "Enviar"
    st.mensaje = "¿qué fechas tienes?"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)

    assert recibidos == [("PAQ-006", "2027-01-09")]
    assert llamadas == []


def test_consulta_flexible_de_fechas_usa_roster_sin_llamar_al_modelo(ui, monkeypatch):
    import tools.alternativas_chat as alternativas

    st, espacio, llamadas = ui
    monkeypatch.setattr(alternativas, "fechas_flexibles", lambda *a, **k: [
        "2027-12-03", "2027-12-10",
    ])
    st.accion = "Enviar"
    st.mensaje = "¿qué fechas tiene PAQ-001 en diciembre?"
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)

    conversacion = " ".join(texto for _, texto in st.session_state["chat_historial"])
    assert "03/12/2027" in conversacion and "10/12/2027" in conversacion
    assert llamadas == []


def test_prompt_asesor_no_promete_inicio_ni_envio():
    from agent.prompts import SISTEMA_ASESOR

    assert "iniciará" not in SISTEMA_ASESOR
    assert "enviaremos" not in SISTEMA_ASESOR
    assert "fechas concretas" in SISTEMA_ASESOR


def test_fallo_de_motor_no_cierra_chat_y_permite_reintentar(ui):
    st, espacio, llamadas = ui
    def fallar(*a, **k):
        raise RuntimeError("sin conexión")
    espacio["AgentePlanificador"] = lambda **k: SimpleNamespace(planificar=fallar)
    espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert st.session_state["drawer"] == "chat"
    assert "resultado" not in st.session_state
    assert any("No se pudo preparar" in t for t in st.textos)


def test_reserva_muestra_y_usa_fecha_del_itinerario_no_del_preset(ui):
    st, espacio, llamadas = ui
    recibidos = []
    espacio["_reservar"] = lambda *a: recibidos.append(a)
    st.accion = "Registrar solicitud"
    r = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    espacio["_dialog_reservar"](r, "2027-01-09", "Demo", False)
    assert recibidos[0][1] == "2027-01-30"
    assert any("2027-01-30" in t for t in st.textos)


def test_reserva_chat_usa_el_contexto_guardado_ante_un_borrador_viejo(ui, monkeypatch):
    import tools.reserva

    st, espacio, _ = ui
    escrituras = []
    monkeypatch.setattr(tools.reserva, "crear_reserva", lambda *a: escrituras.append(a) or {})
    st.session_state["chat_borrador"] = {"paquete_id": "PAQ-006", "fecha": "2027-01-01"}
    st.accion = "Registrar solicitud"
    with pytest.raises(Rerun):
        espacio["_dialog_reservar"](_preparado(), "2027-01-09", "Demo", True, sesion="demo")
    assert escrituras and escrituras[0][0] == "PAQ-019"
    assert not any("ya no corresponde" in t for t in st.textos)


def test_cambiar_opcion_retira_propuesta_anterior_y_su_reserva(ui):
    st, espacio, llamadas = ui
    st.accion, st.mensaje = "Enviar", "mejor otra actividad"
    st.session_state["resultado"] = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    st.session_state["reserva"] = {"reserva": {}}
    espacio["_consultar"] = lambda *a, **k: {
        "texto": "Busquemos otra opción", "borrador": {"paquete_id": None, "fecha": "2027-01-30"},
    }
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert "resultado" not in st.session_state
    assert "reserva" not in st.session_state
    assert st.session_state["chat_borrador"]["paquete_id"] is None


def test_encabezado_no_dice_propuesta_lista_si_no_hay_alternativa(ui):
    st, espacio, llamadas = ui
    html = espacio["_header_html"]({"paquete_id": None, "conflicto": True}, False)
    assert "PROPUESTA LISTA" not in html
    assert "REVISAR PROPUESTA" in html


def test_reservando_se_restablece_si_validacion_falla(ui, monkeypatch):
    import tools.reserva

    st, espacio, llamadas = ui

    def fallar(*a, **k):
        raise ValueError("fecha invalida")

    monkeypatch.setattr(tools.reserva, "crear_reserva", fallar)
    espacio["_reservar"](
        {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}, "2027-01-09", "Demo", "", True
    )
    assert st.session_state.get("reservando") is False
    assert not st.session_state.get("reserva")
    assert any("Reserva no registrada" in t for t in st.textos)


def test_reservando_se_restablece_si_escritura_falla(ui, monkeypatch):
    import tools.reserva

    st, espacio, llamadas = ui

    def fallar(*a, **k):
        raise OSError("disco lleno")

    monkeypatch.setattr(tools.reserva, "crear_reserva", fallar)
    espacio["_reservar"](
        {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}, "2027-01-09", "Demo", "", True
    )
    assert st.session_state.get("reservando") is False
    assert not st.session_state.get("reserva")
    assert any("Reserva no registrada" in t for t in st.textos)


def test_fallo_de_correo_conserva_reserva_y_no_deja_bandera_colgada(ui, monkeypatch):
    import agent.corresponsal
    import tools.correo

    st, espacio, llamadas = ui
    monkeypatch.setattr(
        agent.corresponsal, "redactar_correo",
        lambda reserva, llm: {"asunto": "Confirmación", "cuerpo": "Texto"},
    )
    espacio["ClienteLangChain"] = lambda **k: None

    def fallar(*a, **k):
        raise OSError("smtp caido")

    monkeypatch.setattr(tools.correo, "enviar_correo", fallar)
    resultado = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    st.mensaje = "cliente@example.com"
    st.accion = "Vista previa del correo"
    with pytest.raises(Rerun):
        espacio["_dialog_reservar"](resultado, "2027-01-30", "Demo", False)
    with pytest.raises(Rerun):
        espacio["_reservar"](
            resultado, "2027-01-30", "Demo", "cliente@example.com", False,
        )
    assert st.session_state.get("reservando") is False
    assert st.session_state["reserva"]["correo"]["ok"] is False
    assert "smtp caido" in st.session_state["reserva"]["correo"]["detalle"]
    assert any("correo no partió" in t for t in st.textos)


def test_dialog_reservar_no_cierra_antes_de_saber_el_resultado(ui, monkeypatch):
    import tools.reserva

    st, espacio, llamadas = ui
    st.session_state["drawer"] = "reservar"
    st.accion = "Registrar solicitud"

    def fallar(*a, **k):
        raise ValueError("fecha invalida")

    monkeypatch.setattr(tools.reserva, "crear_reserva", fallar)
    espacio["_dialog_reservar"](
        {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}, "2027-01-09", "Demo", True
    )
    assert st.session_state["drawer"] == "reservar"
    assert any("Reserva no registrada" in t for t in st.textos)
    assert "Registrar solicitud" in st.controles


def test_preparacion_fallida_no_deja_accion_anterior(ui):
    st, espacio, llamadas = ui
    espacio["_ejecutar"]("pedido A", "2027-01-09", "Demo", "demo", True)
    assert st.session_state["resultado"]["paquete_id"] == "PAQ-019"

    def fallar(*a, **k):
        raise RuntimeError("sin conexión")

    espacio["AgentePlanificador"] = lambda **k: SimpleNamespace(planificar=fallar)
    espacio["_ejecutar"]("pedido B", "2027-01-09", "Demo", "demo", True)
    assert "resultado" not in st.session_state
    assert "reserva" not in st.session_state
    assert any("No se pudo preparar" in t for t in st.textos)


CONTEXTO = dict(
    origen="chat", sesion_id="demo", modo_ejecucion="falso",
    consulta="kayak en Chiloé", paquete_id="PAQ-019", fecha="2027-01-30",
)


def _preparado():
    return {
        "paquete_id": "PAQ-019", "fecha": "2027-01-30", "origen": "chat",
        "thread_id": "demo", "modo_ejecucion": "falso", "destinatario": "Demo <demo@example.com>",
        "contexto_preparacion": {
            "consulta": "kayak en Chiloé", "seleccion": "PAQ-019", "fecha": "2027-01-30",
        },
    }


@pytest.mark.parametrize("cambio", [
    {"fecha": "2027-02-04"}, {"paquete_id": "PAQ-001"}, {"consulta": "otro pedido"},
    {"sesion_id": "otra"}, {"modo_ejecucion": "groq"},
])
def test_cambio_de_contexto_invalida_la_preparacion(ui, cambio):
    _, espacio, _ = ui
    actual = CONTEXTO | cambio
    assert espacio["preparacion_vigente"](_preparado(), **actual) is False


def test_mismo_contexto_si_es_vigente(ui):
    _, espacio, _ = ui
    assert espacio["preparacion_vigente"](_preparado(), **CONTEXTO) is True


def test_cambiar_destinatario_invalida_la_confirmacion(ui):
    _, espacio, _ = ui
    assert espacio["preparacion_vigente"](
        _preparado(), destinatario="Otro <otro@example.com>", **CONTEXTO,
    ) is False


def test_snapshot_de_ejecutar_guarda_origen_contexto_modo_y_thread(ui):
    st, espacio, llamadas = ui
    espacio["_ejecutar"]("kayak en Chiloé", "2027-01-30", "Demo", "demo", True, "PAQ-019")
    preparado = st.session_state["resultado"]
    assert preparado["origen"] == "chat"
    assert preparado["thread_id"] == "demo"
    assert preparado["modo_ejecucion"] == "falso"
    assert preparado["contexto_preparacion"] == {
        "consulta": "kayak en Chiloé", "seleccion": "PAQ-019", "fecha": "2027-01-30",
    }


def test_reservar_bloquea_instantanea_vieja(ui, monkeypatch):
    import tools.reserva

    st, espacio, llamadas = ui
    escrituras = []
    monkeypatch.setattr(tools.reserva, "crear_reserva", lambda *a: escrituras.append(a) or {})
    preparado = _preparado()
    espacio["_reservar"](
        preparado, "2027-01-30", "Demo", "", True,
        origen="chat", sesion_id="otra", modo_ejecucion="falso",
        consulta="kayak en Chiloé", paquete_id="PAQ-019", fecha_contexto="2027-01-30",
    )
    assert escrituras == []
    assert "reserva" not in st.session_state
    assert any("ya no corresponde" in t and "Cambió: sesión" in t for t in st.textos)


def test_resultado_falso_no_se_reserva_con_toggle_real(ui, monkeypatch):
    import tools.correo
    import tools.reserva

    st, espacio, _ = ui
    escrituras = []
    monkeypatch.setattr(tools.reserva, "crear_reserva", lambda *a: escrituras.append(a) or {})
    monkeypatch.setattr(tools.correo, "enviar_correo", lambda *a: pytest.fail("SMTP real"))
    espacio["_ejecutar"]("kayak en Chiloé", "2027-01-30", "Demo", "demo", True, "PAQ-019")
    espacio["_reservar"](
        st.session_state["resultado"], "2027-01-30", "Demo", "demo@example.com", False,
        origen="chat", sesion_id="demo", consulta="kayak en Chiloé",
        paquete_id="PAQ-019", fecha_contexto="2027-01-30",
    )
    assert escrituras == []
    assert any("modo" in t for t in st.textos)


def test_cambiar_cliente_conserva_itinerario_pero_no_confirmacion_antigua(ui, monkeypatch):
    import tools.reserva

    st, espacio, _ = ui
    escrituras = []
    monkeypatch.setattr(
        tools.reserva, "crear_reserva",
        lambda pid, fecha, cliente: escrituras.append((pid, fecha, cliente))
        or {"reserva": {"paquete_id": pid, "fecha": fecha, "cliente": cliente}, "ruta": "x.json"},
    )
    st.session_state["reserva"] = {
        "reserva": {"cliente": "Demo"}, "correo": {"ok": True, "detalle": "enviado"},
    }
    espacio["_ejecutar"]("kayak en Chiloé", "2027-01-30", "Otro", "demo", True, "PAQ-019")
    with pytest.raises(Rerun):
        espacio["_reservar"](
            st.session_state["resultado"], "2027-01-30", "Otro", "", True,
            origen="chat", sesion_id="demo", modo_ejecucion="falso",
            consulta="kayak en Chiloé", paquete_id="PAQ-019", fecha_contexto="2027-01-30",
            destinatario=st.session_state["resultado"]["destinatario"],
        )
    assert len(escrituras) == 1
    assert st.session_state["reserva"]["correo"] is None


def test_invalidar_solo_la_preparacion_del_origen_indicado(ui):
    st, espacio, _ = ui
    st.session_state["resultado"] = _preparado()
    st.session_state["reserva"] = {"reserva": {"paquete_id": "PAQ-019"}}
    espacio["invalidar_preparacion"]("caso")
    assert "resultado" in st.session_state
    espacio["invalidar_preparacion"]("chat")
    assert "resultado" not in st.session_state
    assert "reserva" not in st.session_state


def test_cambiar_caso_limpia_borrador_y_revision(ui):
    st, espacio, _ = ui
    st.session_state["resultado"] = {"origen": "caso", "paquete_id": "PAQ-019"}
    st.session_state["chat_borrador"] = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    st.session_state["chat_revision"] = {"datos": {}}
    espacio["_cambiar_caso"](
        {"consulta": "ballenas"}, "ballenas", "Ballenas · Corcovado",
    )
    assert "resultado" not in st.session_state
    assert "chat_borrador" not in st.session_state
    assert "chat_revision" not in st.session_state
    assert st.session_state["caso_activo"]["clave"] == "ballenas"


def test_crear_reserva_no_puede_recibir_fecha_distinta_de_la_preparada(ui, monkeypatch):
    import tools.reserva
    st, espacio, llamadas = ui
    guardadas = []
    monkeypatch.setattr(tools.reserva, "crear_reserva", lambda pid, fecha, cliente: (
        guardadas.append((pid, fecha)) or {"reserva": {}, "ruta": "prueba.json"}
    ))
    with pytest.raises(Rerun):
        espacio["_reservar"]({"paquete_id": "PAQ-019", "fecha": "2027-01-30"},
                            "2027-01-09", "Demo", "", True)
    assert guardadas == [("PAQ-019", "2027-01-30")]


def test_consulta_fallida_no_deja_preparar_ni_reservar_el_estado_anterior(ui, monkeypatch):
    import tools.alternativas_chat as alternativas

    monkeypatch.setattr(alternativas, "fechas_flexibles", lambda *a, **k: [])
    st, espacio, llamadas = ui
    st.accion, st.mensaje = "Enviar", "quiero revisar otra opción"
    st.session_state["resultado"] = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    espacio["_consultar"] = lambda *a, **k: None
    espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert not st.session_state.get("chat_borrador")
    assert not st.session_state.get("resultado")
    assert "Preparar este itinerario" not in st.controles
    assert "Ver itinerario" not in st.controles


def test_sin_alternativa_muestra_motivo_en_panel_principal(ui):
    st, espacio, llamadas = ui
    espacio["resultado"] = {"paquete_id": None, "texto": "El sendero está cerrado y no hay alternativa"}
    espacio["_paquete_html"] = lambda r: "SIN ALTERNATIVA"
    exec(espacio["panel_principal"], espacio)
    assert any("El sendero está cerrado" in t for t in st.textos)
    assert not any("Seleccione un caso" in t for t in st.textos)


REVISION_UI = {
    "paquete_id": "PAQ-019",
    "fecha": "2027-01-30",
    "detalle": "guia no disponible: Diego sin agenda",
    "conflicto": True,
    "replanificado": False,
    "paquete_alternativo": None,
    "accion": "general",
}


def test_preparar_con_conflicto_vuelve_al_chat_sin_repetir_el_aviso(ui):
    st, espacio, llamadas = ui
    fallido = SimpleNamespace(
        paquete_id=None, paquete_original_id="PAQ-019", texto="guia no disponible",
        conflicto=True, detalle_conflicto="guia no disponible: Diego sin agenda",
        fuentes_citadas=[], replanificado=False, archivo_trace="", modo="plan",
    )
    espacio["AgentePlanificador"] = lambda **k: SimpleNamespace(
        planificar=lambda *a, **kw: fallido,
    )
    espacio["_consultar"] = lambda *a, **k: pytest.fail("La recuperación no debe pedir opciones al LLM")
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert st.session_state["drawer"] == "chat"
    assert st.session_state["chat_revision"]["datos"]["detalle"] == REVISION_UI["detalle"]
    assert st.session_state["chat_historial"] == [("Tú", "el 30 de enero de 2027")]
    assert "chat_borrador" not in st.session_state


def test_consultar_pasa_revision_al_asesor_y_la_marca(ui):
    st, espacio, llamadas = ui
    vistos = {}

    class Respuesta:
        texto = "Alternativas revisadas"
        borrador = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
        detalle_conflicto = "revision_no_disponible"
        fuentes_citadas = []
        archivo_trace = ""
        modo = "chat"

    def conversar(*a, **kw):
        vistos.update(kw)
        return Respuesta()

    espacio["AgentePlanificador"] = lambda **k: SimpleNamespace(conversar=conversar)
    salida = espacio["_consultar"](
        "Ver alternativas", "2027-01-09", "Demo", "demo", False,
        historial=[], revisacion=REVISION_UI,
    )
    assert vistos["revisacion"] == REVISION_UI
    assert salida["revision"] is True
    assert salida["texto"] == "Alternativas revisadas"


def test_preguntar_por_fechas_y_elegir_una_revisa_sin_salir_del_chat(ui, monkeypatch):
    from tools import alternativas_chat
    st, espacio, llamadas = ui
    st.session_state.pop("chat_borrador", None)
    st.session_state["chat_revision"] = {"datos": REVISION_UI}
    monkeypatch.setattr(alternativas_chat, "buscar_opciones", lambda *a: {
        "fechas": ["2027-02-02"], "paquetes": [],
    })
    espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert "Buscar otra fecha" in st.controles
    assert "Ver paquetes similares" in st.controles
    st.accion, st.mensaje = "Enviar", "¿Qué fecha tienes entonces?"
    espacio["_consultar"] = lambda *a, **k: pytest.fail("Debe leer la agenda y no delegar al LLM")
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert st.session_state["chat_revision"]["accion"] == "fechas"
    st.accion, st.mensaje = "Revisar el 02/02/2027", ""
    with pytest.raises(Rerun):
        espacio["_dialog_chat"]("2027-01-09", "Demo", "demo", False)
    assert llamadas[0][1]["fecha"] == "2027-02-02"
    assert llamadas[0][1]["paquete_id_elegido"] == "PAQ-019"
    assert st.session_state["drawer"] == "chat"
    assert st.session_state.get("reserva") is None


def test_envia_exactamente_el_correo_previsualizado(ui, monkeypatch):
    import agent.corresponsal
    import tools.correo

    st, espacio, _ = ui
    espacio["ClienteLangChain"] = lambda **k: None
    borrador = {"asunto": "Solicitud registrada", "cuerpo": "Cuerpo de prueba"}
    redacciones = []
    monkeypatch.setattr(
        agent.corresponsal, "redactar_correo",
        lambda reserva, llm: redacciones.append(reserva) or borrador,
    )
    enviados = []
    monkeypatch.setattr(
        tools.correo, "enviar_correo",
        lambda destino, asunto, cuerpo: enviados.append((destino, asunto, cuerpo))
        or {"ok": True, "detalle": "enviado"},
    )
    resultado = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    st.mensaje = "cliente@example.com"
    st.accion = "Vista previa del correo"
    with pytest.raises(Rerun):
        espacio["_dialog_reservar"](resultado, "2027-01-30", "Demo", False)
    assert st.session_state["correo_previsualizado"]["asunto"] == "Solicitud registrada"
    assert len(redacciones) == 1
    st.accion = "Registrar y enviar correo"
    with pytest.raises(Rerun):
        espacio["_dialog_reservar"](resultado, "2027-01-30", "Demo", False)
    assert enviados == [("cliente@example.com", "Solicitud registrada", "Cuerpo de prueba")]
    assert len(redacciones) == 1


def test_el_dialogo_pide_revisar_el_correo_si_cambia_el_destino(ui, monkeypatch):
    import agent.corresponsal

    st, espacio, _ = ui
    monkeypatch.setattr(
        agent.corresponsal, "redactar_correo",
        lambda *a: {"asunto": "Solicitud registrada", "cuerpo": "Cuerpo de prueba"},
    )
    resultado = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    st.mensaje = "primero@example.com"
    st.accion = "Vista previa del correo"
    with pytest.raises(Rerun):
        espacio["_dialog_reservar"](resultado, "2027-01-30", "Demo", True)
    assert st.session_state["correo_previsualizado"]["destino"] == st.mensaje

    st.mensaje = "segundo@example.com"
    st.accion = None
    st.controles.clear()
    espacio["_dialog_reservar"](resultado, "2027-01-30", "Demo", True)
    assert "Vista previa del correo" in st.controles
    assert not any(b.startswith("Registrar") for b in st.controles)
    assert not st.session_state.get("reserva")


@pytest.mark.parametrize(
    "previa",
    [
        None,
        {
            "firma": ("desactualizada",),
            "asunto": "Viejo",
            "cuerpo": "Viejo",
            "destino": "cliente@example.com",
        },
    ],
)
def test_sin_vista_previa_vigente_no_se_envia_correo(ui, monkeypatch, previa):
    import agent.corresponsal
    import tools.correo
    import tools.reserva

    st, espacio, _ = ui
    redacciones = []
    monkeypatch.setattr(
        agent.corresponsal,
        "redactar_correo",
        lambda reserva, llm: redacciones.append(reserva)
        or {"asunto": "Nuevo", "cuerpo": "Nuevo"},
    )
    enviados = []
    monkeypatch.setattr(
        tools.correo,
        "enviar_correo",
        lambda destino, asunto, cuerpo: enviados.append((destino, asunto, cuerpo))
        or {"ok": True},
    )
    escrituras = []
    monkeypatch.setattr(
        tools.reserva,
        "crear_reserva",
        lambda paquete, fecha, cliente: escrituras.append((paquete, fecha, cliente))
        or {"reserva": {"paquete_id": paquete, "fecha": fecha, "cliente": cliente}},
    )
    resultado = {"paquete_id": "PAQ-019", "fecha": "2027-01-30", "trace_id": "t-nueva"}
    if previa is not None:
        st.session_state["correo_previsualizado"] = previa
    st.accion = "Registrar reserva"
    with pytest.raises(Rerun):
        espacio["_reservar"](
            resultado, "2027-01-30", "Demo", "cliente@example.com", False
        )
    assert len(escrituras) == 1
    assert enviados == []
    assert redacciones == []
    assert "vista previa" in " ".join(st.textos).lower()


def _resultado_caso():
    return {
        "paquete_id": "PAQ-019",
        "fecha": "2027-01-30",
        "origen": "caso",
        "thread_id": "demo",
        "modo_ejecucion": "falso",
        "destinatario": "Demo <demo@example.com>",
        "contexto_preparacion": {
            "consulta": "kayak en Chiloé",
            "seleccion": "PAQ-019",
            "fecha": "2027-01-30",
        },
        "trace_id": "t-caso",
    }


def test_editar_fecha_del_caso_invalida_la_preparacion(ui, monkeypatch):
    import tools.reserva

    st, espacio, _ = ui
    escrituras = []
    monkeypatch.setattr(
        tools.reserva,
        "crear_reserva",
        lambda paquete, fecha, cliente: escrituras.append((paquete, fecha, cliente))
        or {"reserva": {"paquete_id": paquete, "fecha": fecha, "cliente": cliente}},
    )
    resultado = _resultado_caso()
    st.session_state["consulta"] = "kayak en Chiloé"
    st.accion = "Registrar solicitud"
    espacio["_dialog_reservar"](resultado, "2027-02-10", "Demo", True, sesion="demo")
    assert escrituras == []
    assert "ya no corresponde" in " ".join(st.textos).lower()


def test_chat_conserva_su_fecha_ante_cambio_del_sidebar(ui, monkeypatch):
    import tools.reserva

    st, espacio, _ = ui
    escrituras = []
    monkeypatch.setattr(
        tools.reserva,
        "crear_reserva",
        lambda paquete, fecha, cliente: escrituras.append((paquete, fecha, cliente))
        or {"reserva": {"paquete_id": paquete, "fecha": fecha, "cliente": cliente}},
    )
    st.session_state["chat_borrador"] = {"paquete_id": "PAQ-019", "fecha": "2027-01-30"}
    resultado = dict(
        _preparado(),
        origen="chat",
        paquete_id="PAQ-019",
        fecha="2027-01-30",
        trace_id="t-chat",
        contexto_preparacion={
            "consulta": "Miradores y costas del Lago Llanquihue",
            "seleccion": "PAQ-019",
            "fecha": "2027-01-30",
        },
    )
    st.session_state["resultado"] = resultado
    st.accion = "Registrar solicitud"
    with pytest.raises(Rerun):
        espacio["_dialog_reservar"](resultado, "2027-02-10", "Demo", True, sesion="demo")
    assert escrituras == [("PAQ-019", "2027-01-30", "Demo")]
