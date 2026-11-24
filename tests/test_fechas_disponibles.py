import json
from datetime import date
from types import SimpleNamespace

from tools import alternativas_chat


def test_paquetes_sugeridos_ordena_por_coincidencia_con_el_pedido(tmp_path, monkeypatch):
    (tmp_path / "PAQ-001.json").write_text(json.dumps({
        "id": "PAQ-001", "nombre": "Kayak en Chiloé", "region": "Los Lagos",
        "tipo_actividad": "kayak", "dificultad": "principiante", "resumen": "Travesía suave",
    }), encoding="utf-8")
    (tmp_path / "PAQ-002.json").write_text(json.dumps({
        "id": "PAQ-002", "nombre": "Trekking en Torres del Paine", "region": "Magallanes",
        "tipo_actividad": "trekking", "dificultad": "exigente", "resumen": "Base torres",
    }), encoding="utf-8")
    monkeypatch.setattr(alternativas_chat, "DIR_PAQUETES", tmp_path)
    sugeridos = alternativas_chat.paquetes_sugeridos("kayak suave en chiloe")
    assert [p["id"] for p in sugeridos] == ["PAQ-001", "PAQ-002"]


def test_fechas_para_paquete_devuelve_solo_fechas_con_guia_en_temporada(monkeypatch):
    monkeypatch.setattr(alternativas_chat, "buscar_opciones", lambda *a, **k: {
        "fechas": ["2027-01-03", "2027-01-05", "2027-01-06", "2027-01-07"], "paquetes": [],
    })
    assert alternativas_chat.fechas_para_paquete("PAQ-001", "2027-01-02", limite=3) == [
        "2027-01-03", "2027-01-05", "2027-01-06",
    ]


def test_fechas_para_paquete_no_inventa_si_no_hay_agenda(monkeypatch):
    monkeypatch.setattr(alternativas_chat, "buscar_opciones", lambda *a, **k: {"fechas": [], "paquetes": []})
    assert alternativas_chat.fechas_para_paquete("PAQ-001", "2027-01-02") == []
