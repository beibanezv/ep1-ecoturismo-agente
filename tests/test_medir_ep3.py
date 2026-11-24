"""T12: evidencia de medición controlada, por lote y sin destruir la anterior."""
import csv
import json
from pathlib import Path
from types import SimpleNamespace

from agent import metricas
from scripts import medir_ep3


class AgenteFalso:
    def __init__(self):
        self.llamadas = 0

    def planificar(self, consulta, fecha=None, sesion_id=None):
        self.llamadas += 1
        return SimpleNamespace(trace_id=f"traza-{self.llamadas}", texto="simulado")


def _preparar(tmp_path, monkeypatch):
    destino = tmp_path / "metricas.jsonl"
    destino.write_text(
        json.dumps({"operacion": "planificar", "modo": "determinista", "latencia_ms": 1})
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(metricas, "ARCHIVO_METRICAS", destino)
    return destino


def test_lote_no_borra_metricas_anteriores_y_identifica_run_id(tmp_path, monkeypatch):
    destino = _preparar(tmp_path, monkeypatch)
    casos = [{"id": "A", "consulta": "kayak Chiloé", "fecha": "2026-12-08"}]
    salida = medir_ep3.medir_lote(
        casos=casos, total=3, planificar=AgenteFalso().planificar,
        destino=destino, raiz=tmp_path, run_id="lote-prueba",
    )
    lineas = destino.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 4
    assert json.loads(lineas[0])["latencia_ms"] == 1
    assert salida["run_id"] == "lote-prueba"
    assert (tmp_path / salida["directorio"] / "lote.json").exists()


def test_lote_separa_warmup_de_caliente_y_registra_trace(tmp_path, monkeypatch):
    destino = _preparar(tmp_path, monkeypatch)
    casos = [{"id": "A", "consulta": "kayak Chiloé", "fecha": "2026-12-08"}]
    salida = medir_ep3.medir_lote(
        casos=casos, total=3, planificar=AgenteFalso().planificar,
        destino=destino, raiz=tmp_path, run_id="lote-caliente",
    )
    with (tmp_path / salida["directorio"] / "mediciones.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert [f["fase"] for f in filas] == ["warmup", "caliente", "caliente"]
    assert [f["trace_id"] for f in filas] == ["traza-1", "traza-2", "traza-3"]
    assert salida["n_medidas"] == 2
    assert filas[0]["run_id"] == "lote-caliente"


def test_resumen_de_lote_separa_fases_y_no_inventa_comparacion(tmp_path, monkeypatch):
    destino = _preparar(tmp_path, monkeypatch)
    casos = [{"id": "A", "consulta": "kayak Chiloé", "fecha": "2026-12-08"}]
    salida = medir_ep3.medir_lote(
        casos=casos, total=3, planificar=AgenteFalso().planificar,
        destino=destino, raiz=tmp_path, run_id="lote-resumen",
    )
    assert salida["resumen"]["n"] == 2
    assert "linea_base_comparable" in salida
    assert salida["linea_base_comparable"] is False
    assert salida["etapa_mas_costosa"] is None or isinstance(
        salida["etapa_mas_costosa"]["latencia_total_ms"], float
    )
