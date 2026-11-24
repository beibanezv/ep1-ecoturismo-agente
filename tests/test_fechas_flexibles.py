import json
from datetime import date

from tools import alternativas_chat, guia_disponibilidad


def _catalogo(tmp_path, monkeypatch):
    paquete = {
        "id": "PAQ-001", "nombre": "Pingüinos", "region": "Los Lagos",
        "tipo_actividad": "fauna", "dificultad": "principiante",
        "temporada": ["enero", "diciembre"], "guia_asignado": "a",
    }
    (tmp_path / "PAQ-001.json").write_text(json.dumps(paquete), encoding="utf-8")
    monkeypatch.setattr(alternativas_chat, "DIR_PAQUETES", tmp_path)
    monkeypatch.setattr(guia_disponibilidad, "CACHE_ROSTER", {
        "a": {"nombre": "A", "disponibilidad": {"enero": [
            "2027-01-03", "2027-01-04", "2027-01-06",
        ], "diciembre": ["2026-12-10", "2026-12-11"]}},
    })


def test_pregunta_por_fechas_de_paquete_devuelve_fechas_reales(tmp_path, monkeypatch):
    _catalogo(tmp_path, monkeypatch)
    assert alternativas_chat.fechas_flexibles(
        "¿qué fechas tiene PAQ-001?", hoy=date(2026, 12, 1)
    ) == ["2026-12-10", "2026-12-11", "2027-01-03"]


def test_fecha_por_mes_devuelve_solo_fechas_de_ese_mes(tmp_path, monkeypatch):
    _catalogo(tmp_path, monkeypatch)
    assert alternativas_chat.fechas_flexibles(
        "en diciembre", paquete_id="PAQ-001", hoy=date(2026, 12, 1)
    ) == ["2026-12-10", "2026-12-11"]


def test_semana_proxima_devuelve_fechas_cercanas(tmp_path, monkeypatch):
    _catalogo(tmp_path, monkeypatch)
    assert alternativas_chat.fechas_flexibles(
        "la próxima semana", paquete_id="PAQ-001", hoy=date(2027, 1, 1)
    ) == ["2027-01-03", "2027-01-04", "2027-01-06"]


def test_pide_fechas_acepta_id_y_no_inventa(tmp_path, monkeypatch):
    _catalogo(tmp_path, monkeypatch)
    assert not alternativas_chat.pide_fechas("¿qué fechas tiene PAQ-001?")
    assert alternativas_chat.fechas_flexibles("quiero kayak", hoy=date(2027, 1, 1)) == []
