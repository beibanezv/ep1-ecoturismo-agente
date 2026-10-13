"""Tests P0: grafo LangGraph (IE2/IE5) + wiring CrewAI (IE2, sin kickoff)."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from agent.llm_client import ClienteFalso
from agent.memoria import MemoriaAgente
from agent.orquestacion import build_grafo, crear_crew, modelo_groq_con_prefijo
from agent.reasoning_loop import AgentePlanificador
from agent.trace import Trazador


def _agente(tmp_path):
    mem = MemoriaAgente(archivo_sesiones=tmp_path / "sesiones.json")
    ag = AgentePlanificador(
        llm=ClienteFalso(), trazador=Trazador(tmp_path / "t.jsonl"), memoria=mem
    )
    return ag, mem


def _limpiar(mem):
    col = mem._coleccion()
    if col is not None:
        for sid in ("T_G1", "T_G2"):
            try:
                col.delete(where={"sesion_id": sid})
            except Exception:
                pass


def test_grafo_planifica_y_guarda_memoria(tmp_path):
    ag, mem = _agente(tmp_path)
    try:
        grafo = build_grafo(ag)
        estado = grafo.invoke({
            "consulta": "kayak suave para principiantes en Chiloe",
            "fecha": "2026-12-08",
            "sesion_id": "T_G1",
        })
        assert estado["paquete_id"] == "PAQ-001"
        assert len(mem.historial("T_G1")) == 1
    finally:
        _limpiar(mem)


def test_grafo_con_reserva(tmp_path):
    ag, mem = _agente(tmp_path)
    try:
        grafo = build_grafo(ag)
        estado = grafo.invoke({
            "consulta": "kayak suave para principiantes en Chiloe",
            "fecha": "2026-12-08",
            "sesion_id": "T_G2",
            "reservar": True,
            "cliente": "test_grafo",
        })
        assert estado["paquete_id"] == "PAQ-001"
        assert estado.get("reserva_ruta", "").endswith(".json")
    finally:
        _limpiar(mem)


def test_modelo_groq_prefijo():
    assert modelo_groq_con_prefijo().startswith("groq/")


def test_crew_sin_key_lanza(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    try:
        crear_crew()
    except RuntimeError:
        return
    raise AssertionError("crear_crew debio exigir GROQ_API_KEY")
