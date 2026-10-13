"""Tests P0: memoria corto/largo plazo (IE3/IE4) + tool escritura (IE1)."""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from agent.llm_client import ClienteFalso
from agent.memoria import MemoriaAgente
from agent.reasoning_loop import AgentePlanificador
from agent.trace import Trazador
from tools.reserva import crear_reserva, describir_reserva


@pytest.fixture()
def agente_memoria(tmp_path):
    mem = MemoriaAgente(
        archivo_sesiones=tmp_path / "sesiones.json",
    )
    ag = AgentePlanificador(
        llm=ClienteFalso(), trazador=Trazador(tmp_path / "t.jsonl"), memoria=mem
    )
    yield ag, mem
    col = mem._coleccion()
    if col is not None:
        for sid in ("T_S1", "T_A", "T_B"):
            try:
                col.delete(where={"sesion_id": sid})
            except Exception:
                pass


def test_buffer_corto_plazo_multi_turno(agente_memoria):
    ag, mem = agente_memoria
    r1 = ag.planificar(
        "kayak suave para principiantes en Chiloe",
        fecha="2026-12-08",
        sesion_id="T_S1",
    )
    assert r1.paquete_id == "PAQ-001"
    r2 = ag.planificar(
        "algo similar pero mas barato",
        fecha="2026-12-08",
        sesion_id="T_S1",
    )
    hist = mem.historial("T_S1")
    assert len(hist) == 2
    assert hist[0]["paquete_id"] == "PAQ-001"
    ctx = mem.contexto_para_prompt("T_S1")
    assert "PAQ-001" in ctx


def test_sesiones_aisladas(agente_memoria):
    ag, mem = agente_memoria
    ag.planificar("kayak suave para principiantes en Chiloe", fecha="2026-12-08", sesion_id="T_A")
    ag.planificar("trekking exigente en Torres del Paine", fecha="2026-12-15", sesion_id="T_B")
    assert len(mem.historial("T_A")) == 1
    assert len(mem.historial("T_B")) == 1
    assert "PAQ-001" in mem.contexto_para_prompt("T_A")


def test_sin_sesion_no_guarda(agente_memoria):
    ag, mem = agente_memoria
    ag.planificar("kayak suave para principiantes en Chiloe", fecha="2026-12-08")
    assert mem.historial("T_S1") == []


def test_reserva_escritura_ok(tmp_path):
    out = crear_reserva("PAQ-001", "2026-12-08", "cliente_demo", )
    assert Path(out["ruta"]).exists()
    assert "PAQ-001" in describir_reserva(out)


def test_reserva_rechaza_datos_malos():
    with pytest.raises(ValueError):
        crear_reserva("PAQ-999", "2026-12-08")
    with pytest.raises(ValueError):
        crear_reserva("PAQ-001", "08-12-2026")
