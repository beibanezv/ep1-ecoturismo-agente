import json
from datetime import date

from tools import alternativas_chat, guia_disponibilidad


def test_opciones_cruzan_agenda_y_temporada_y_priorizan_paseos_cercanos(tmp_path, monkeypatch):
    base = {"id": "PAQ-001", "nombre": "Pingüinos", "region": "Los Lagos",
            "tipo_actividad": "fauna", "dificultad": "principiante",
            "temporada": ["enero"], "guia_asignado": "a"}
    for pid, cambios in (
        ("PAQ-001", {}),
        ("PAQ-002", {"nombre": "Ballenas", "region": "Aysén", "dificultad": "intermedio", "guia_asignado": "b"}),
        ("PAQ-003", {"nombre": "Aves", "guia_asignado": "b"}),
        ("PAQ-004", {"nombre": "Sin guía"}),
    ):
        (tmp_path / f"{pid}-paseo.json").write_text(json.dumps({**base, **cambios, "id": pid}), encoding="utf-8")
    monkeypatch.setattr(alternativas_chat, "DIR_PAQUETES", tmp_path)
    monkeypatch.setattr(guia_disponibilidad, "CACHE_ROSTER", {
        "a": {"nombre": "A", "disponibilidad": {"enero": [
            "2026-01-10", "2027-01-03", "2027-01-06", "2027-01-05", "2027-01-04", "2027-02-01",
        ]}},
        "b": {"nombre": "B", "disponibilidad": {"enero": ["2027-01-02"]}},
    })
    opciones = alternativas_chat.buscar_opciones("PAQ-001", "2027-01-02", hoy=date(2027, 1, 1))
    assert opciones["fechas"] == ["2027-01-03", "2027-01-04", "2027-01-05"]
    assert [p["id"] for p in opciones["paquetes"]] == ["PAQ-003", "PAQ-002"]
    cercanas = alternativas_chat.buscar_opciones("PAQ-001", "2027-01-07", hoy=date(2027, 1, 1))
    assert cercanas["fechas"] == ["2027-01-06", "2027-01-05", "2027-01-04"]


def test_distingue_una_consulta_de_fechas_de_una_eleccion():
    assert alternativas_chat.pide_fechas("¿qué fecha tienes para el de pingüinos entonces?")
    assert alternativas_chat.pide_fechas("¿Cuándo se puede hacer?")
    assert not alternativas_chat.pide_fechas("prefiero el 9 de enero")
    assert not alternativas_chat.pide_fechas("¿Tienen fecha para el 9 de enero?")
