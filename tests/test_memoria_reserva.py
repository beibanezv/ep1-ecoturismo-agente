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


def test_cliente_invalido_se_rechaza_en_la_funcion(tmp_path, monkeypatch):
    import tools.reserva as modulo_reserva

    monkeypatch.setattr(modulo_reserva, "DIR_RESERVAS", tmp_path / "reservas")
    for cliente in ("", "   ", "x" * 81, "Ana\r\nBcc: otro@ejemplo.cl", "Ana\x00"):
        with pytest.raises(ValueError, match="cliente"):
            crear_reserva("PAQ-001", "2026-12-08", cliente)


def test_nombres_largos_con_prefijo_comun_no_colisionan(tmp_path, monkeypatch):
    import tools.reserva as modulo_reserva

    monkeypatch.setattr(modulo_reserva, "DIR_RESERVAS", tmp_path / "reservas")
    base = "Ana María González del Valle López Muñoz"
    primero = crear_reserva("PAQ-001", "2026-12-08", base + " Primera")
    segundo = crear_reserva("PAQ-001", "2026-12-08", base + " Segunda")
    assert Path(primero["ruta"]).name != Path(segundo["ruta"]).name
    assert primero["reserva"]["estado"] == "solicitud_pendiente"
    assert "no confirma cupos" in describir_reserva(primero).lower()
    duplicado = crear_reserva("PAQ-001", "2026-12-08", base + " Primera")
    assert duplicado["duplicado"] is True
    assert Path(duplicado["ruta"]) == Path(primero["ruta"])


def test_registro_legado_de_otro_cliente_nunca_se_sobrescribe(tmp_path, monkeypatch):
    import json

    import tools.reserva as modulo_reserva

    monkeypatch.setattr(modulo_reserva, "DIR_RESERVAS", tmp_path / "reservas")
    salida = crear_reserva("PAQ-001", "2026-12-08", "Ana")
    ruta = Path(salida["ruta"])
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["cliente"] = "Otro cliente"
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="otro cliente"):
        crear_reserva("PAQ-001", "2026-12-08", "Ana")
    assert json.loads(ruta.read_text(encoding="utf-8"))["cliente"] == "Otro cliente"


def test_30_turnos_conservan_30_ids_y_buffer_20(tmp_path):
    mem = MemoriaAgente(
        archivo_sesiones=tmp_path / "sesiones.json", dir_chroma=tmp_path / "chroma"
    )
    for i in range(30):
        mem.registrar_turno("T_S1", f"consulta {i}", "2026-12-08", "PAQ-001", False, False)
    col = mem._coleccion()
    assert len(col.datos) == 30
    assert len(set(col.datos)) == 30
    historial = mem.historial("T_S1", ultimos=20)
    assert len(historial) == 20
    assert all(t.get("turno_id") for t in historial)


def test_reinicio_no_reutiliza_ids(tmp_path):
    archivo = tmp_path / "sesiones.json"
    primero = MemoriaAgente(archivo_sesiones=archivo, dir_chroma=tmp_path / "chroma")
    primero.registrar_turno("T_S1", "consulta 1", None, None, False, False)
    col = primero._coleccion()

    segundo = MemoriaAgente(archivo_sesiones=archivo, dir_chroma=tmp_path / "chroma")
    segundo._col_ram = col
    segundo.registrar_turno("T_S1", "consulta 2", None, None, False, False)
    assert len(col.datos) == 2
    assert len(set(col.datos)) == 2


def test_lectura_formato_antiguo(tmp_path):
    import json

    archivo = tmp_path / "sesiones.json"
    antiguos = [{"consulta": f"viejo {i}", "paquete_id": None} for i in range(3)]
    archivo.write_text(json.dumps({"T_OLD": antiguos}, ensure_ascii=False), encoding="utf-8")
    mem = MemoriaAgente(archivo_sesiones=archivo, dir_chroma=tmp_path / "chroma")
    assert [t["consulta"] for t in mem.historial("T_OLD")] == [t["consulta"] for t in antiguos]
    mem.registrar_turno("T_OLD", "nuevo", None, None, False, False)
    assert [t["consulta"] for t in mem.historial("T_OLD")][-1] == "nuevo"


def test_recuperacion_filtrada_por_sesion(tmp_path):
    class _ColeccionConFiltro:
        def __init__(self):
            self.datos = {}

        def upsert(self, ids, documents, metadatas):
            for id_, doc, meta in zip(ids, documents, metadatas):
                self.datos[id_] = (doc, meta)

        def query(self, query_texts, n_results, where, include):
            pares = [
                (doc, meta)
                for doc, meta in self.datos.values()
                if all(meta.get(k) == v for k, v in where.items())
            ]
            return {
                "documents": [[doc for doc, _ in pares]],
                "metadatas": [[meta for _, meta in pares]],
                "distances": [[0.1] * len(pares)],
            }

    mem = MemoriaAgente(
        archivo_sesiones=tmp_path / "sesiones.json", dir_chroma=tmp_path / "chroma"
    )
    mem._col_ram = _ColeccionConFiltro()
    mem.registrar_turno("T_A", "solo A", None, None, False, False)
    mem.registrar_turno("T_B", "solo B", None, None, False, False)
    assert [r.fuente for r in mem.recuperar("consulta", "T_A")] == [
        "memoria:T_A (no confiable)"
    ]
    assert mem.recuperar("consulta", "T_A")[0].score == 0.1


def test_fallo_de_persistencia_no_pierde_json(tmp_path, monkeypatch):
    import json

    import agent.memoria as modulo_memoria

    archivo = tmp_path / "sesiones.json"
    archivo.write_text(json.dumps({"T_S1": [{"consulta": "anterior"}]}), encoding="utf-8")
    mem = MemoriaAgente(archivo_sesiones=archivo, dir_chroma=tmp_path / "chroma")

    def _falla(*args, **kwargs):
        raise OSError("disco lleno")

    monkeypatch.setattr(modulo_memoria.os, "replace", _falla)
    with pytest.raises(RuntimeError, match="memoria") as error:
        mem.registrar_turno("T_S1", "SECRETO_NO_DEBE_APARECER", None, None, False, False)
    assert "SECRETO_NO_DEBE_APARECER" not in str(error.value)
    assert json.loads(archivo.read_text(encoding="utf-8")) == {"T_S1": [{"consulta": "anterior"}]}


def test_json_corrupto_no_se_sobrescribe_silenciosamente(tmp_path):
    archivo = tmp_path / "sesiones.json"
    archivo.write_text("{no json", encoding="utf-8")
    mem = MemoriaAgente(archivo_sesiones=archivo, dir_chroma=tmp_path / "chroma")
    with pytest.raises(ValueError, match="sesiones"):
        mem.registrar_turno("T_S1", "SECRETO_NO_DEBE_APARECER", None, None, False, False)
    assert archivo.read_text(encoding="utf-8") == "{no json"
