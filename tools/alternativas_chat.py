"""Preselección local: temporada y agenda de inicio, sin confirmar cupos."""

import json
import re
import unicodedata
from datetime import date

from tools.guia_disponibilidad import cargar_roster, consultar_guia
from tools.replanner import mes_de_fecha
from tools.reserva import DIR_PAQUETES


def pide_fechas(mensaje: str) -> bool:
    # shortcut: reconoce preguntas comunes sin fecha escrita; ampliar si aparecen más variantes.
    texto = "".join(c for c in unicodedata.normalize("NFD", mensaje.lower())
                    if not unicodedata.combining(c))
    return not re.search(r"\d", texto) and bool(re.search(
        r"\b(?:fechas?|cuando|agenda|que dias?|dias disponibles)\b", texto
    ))


def paquetes_sugeridos(consulta: str, limite: int = 3) -> list[dict]:
    texto = "".join(c for c in unicodedata.normalize("NFD", consulta.lower())
                    if not unicodedata.combining(c))
    terminos = [p for p in re.findall(r"[a-z]{4,}", texto)
                if p not in {"quiero", "para", "paseo", "hacer", "fecha", "fechas", "dias"}]
    paquetes = [json.loads(a.read_text(encoding="utf-8"))
                for a in sorted(DIR_PAQUETES.glob("PAQ-*.json"))]
    def coincidencias(paquete):
        campos = " ".join(str(paquete.get(c, "")) for c in
                          ("nombre", "region", "tipo_actividad", "resumen")).lower()
        return sum(termino in campos for termino in terminos)
    paquetes.sort(key=lambda p: (-coincidencias(p), p["id"]))
    return paquetes[:limite]


def fechas_para_paquete(paquete_id: str, fecha: str, *, limite: int = 3,
                        hoy: date | None = None) -> list[str]:
    return buscar_opciones(paquete_id, fecha, hoy=hoy)["fechas"][:limite]


def buscar_opciones(paquete_id: str, fecha: str, *, hoy: date | None = None) -> dict:
    catalogo = {}
    for archivo in sorted(DIR_PAQUETES.glob("PAQ-*.json")):
        paquete = json.loads(archivo.read_text(encoding="utf-8"))
        catalogo[paquete["id"]] = paquete
    original = catalogo.get(paquete_id)
    if not original:
        return {"fechas": [], "paquetes": []}
    hoy = hoy or date.today()
    objetivo = date.fromisoformat(fecha)
    mes = mes_de_fecha(fecha)
    guia = cargar_roster().get(original["guia_asignado"], {})
    fechas = sorted({
        dia for valores in guia.get("disponibilidad", {}).values() for dia in valores
        if dia != fecha and dia > hoy.isoformat() and mes_de_fecha(dia) in original["temporada"]
    }, key=lambda dia: (abs((date.fromisoformat(dia) - objetivo).days), dia))
    candidatos = [
        p for p in catalogo.values()
        if fecha > hoy.isoformat() and p["id"] != paquete_id and mes in p["temporada"]
        and (p["tipo_actividad"] == original["tipo_actividad"] or p["region"] == original["region"])
        and consultar_guia(p["guia_asignado"], fecha)["disponible"]
    ]
    candidatos.sort(key=lambda p: (
        p["tipo_actividad"] != original["tipo_actividad"],
        p["dificultad"] != original["dificultad"],
        p["region"] != original["region"],
        p["id"],
    ))
    return {"fechas": fechas[:3], "paquetes": candidatos[:2]}
