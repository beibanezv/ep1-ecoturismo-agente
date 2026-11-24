"""T07: un unico runtime (LangGraph) para UI y CLI, sin escritura automatica."""
import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent.orquestacion import ejecutar_turno
from agent.reasoning_loop import PlanRespuesta
from agent.trace import Trazador

RAIZ = Path(__file__).resolve().parents[1]


class Espia:
    def __init__(self, tmp_path):
        self.trazador = Trazador(tmp_path / "t.jsonl")
        self.llamadas = []
        self.respuesta = PlanRespuesta(
            texto="respuesta del runtime", paquete_id="PAQ-001",
            conflicto=False, detalle_conflicto="sin conflictos",
        )

    def planificar(self, consulta, **kwargs):
        self.llamadas.append(("planificar", consulta, kwargs))
        return self.respuesta

    def conversar(self, consulta, **kwargs):
        self.llamadas.append(("conversar", consulta, kwargs))
        return self.respuesta


def test_contrato_tres_modos_con_agente_espia(tmp_path):
    agente = Espia(tmp_path)
    trozos = []
    on_chunk = lambda t: trozos.append(t)
    for modo in ("plan", "consulta", "chat"):
        respuesta = ejecutar_turno(
            agente, "kayak en Chiloe", fecha="2027-01-30", sesion_id="S1",
            modo=modo, on_chunk=on_chunk, paquete_id_elegido="PAQ-001",
            historial=[("Tú", "hola")], borrador={"paquete_id": None, "fecha": None},
            revisacion={"paquete_id": "PAQ-001", "fecha": "2027-01-30"},
        )
        assert respuesta is agente.respuesta
        nombre, consulta, kwargs = agente.llamadas[-1]
        assert consulta == "kayak en Chiloe"
        assert kwargs["fecha"] == "2027-01-30" if modo != "chat" else "historial" in kwargs
        assert kwargs["on_chunk"] is on_chunk
    assert [n for n, _, _ in agente.llamadas] == ["planificar", "planificar", "conversar"]


def test_ruta_del_grafo_queda_en_la_traza(tmp_path):
    agente = Espia(tmp_path)
    ejecutar_turno(agente, "hola", modo="plan")
    eventos = [__import__("json").loads(linea) for linea in (tmp_path / "t.jsonl").read_text(encoding="utf-8").splitlines() if linea]
    assert any(e.get("tipo") == "runtime_grafo" and "planificar" in str(e.get("ruta")) for e in eventos)


def test_preparacion_no_escribe_sin_senal_explicita(tmp_path, monkeypatch):
    import tools.reserva

    escrituras = []
    monkeypatch.setattr(tools.reserva, "crear_reserva", lambda *a, **k: escrituras.append((a, k)))
    respuesta = ejecutar_turno(Espia(tmp_path), "kayak en Chiloe", fecha="2027-01-30", paquete_id_elegido="PAQ-001")
    assert respuesta.paquete_id == "PAQ-001"
    assert escrituras == []


@pytest.mark.parametrize("modo,consulta", [
    ("consulta", "¿qué paseos hay en Chiloé?"),
    ("chat", "hola"),
    ("plan", "consulta con fecha inválida"),
])
def test_consultas_saludos_y_errores_no_escriben(tmp_path, monkeypatch, modo, consulta):
    import tools.reserva

    escrituras = []
    monkeypatch.setattr(tools.reserva, "crear_reserva", lambda *a, **k: escrituras.append((a, k)))
    agente = Espia(tmp_path)
    if modo == "plan":
        agente.planificar = lambda *a, **k: (_ for _ in ()).throw(ValueError("fecha inválida"))
        with pytest.raises(ValueError):
            ejecutar_turno(agente, consulta, fecha="no-es-fecha", modo=modo)
    else:
        ejecutar_turno(agente, consulta, modo=modo)
    assert escrituras == []


def test_ui_y_cli_usan_el_mismo_runtime():
    app = (RAIZ / "app.py").read_text(encoding="utf-8")
    cli = (RAIZ / "main.py").read_text(encoding="utf-8")
    arbol = ast.parse(app)
    for nombre in ("_ejecutar", "_consultar"):
        nodo = next(n for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name == nombre)
        fuente = ast.get_source_segment(app, nodo) or ""
        assert "ejecutar_turno(" in fuente
        assert ".planificar(" not in fuente and ".conversar(" not in fuente
    assert "ejecutar_turno(" in cli
    assert "agente.planificar(" not in cli
