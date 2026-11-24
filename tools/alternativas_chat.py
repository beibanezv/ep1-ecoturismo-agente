"""Preselección local: temporada y agenda de inicio, sin confirmar cupos."""

import json
import re
import unicodedata
from datetime import date

from tools.guia_disponibilidad import cargar_roster, consultar_guia
from tools.replanner import mes_de_fecha
from tools.reserva import DIR_PAQUETES


MESES_TEXTO = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def _normalizar(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if not unicodedata.combining(c))


def extraer_fecha(mensaje: str, *, hoy: date | None = None) -> str | None:
    """Convierte una fecha concreta en texto a ISO; None si solo hay lenguaje flexible."""
    texto = _normalizar(mensaje)
    referencia = hoy or date.today()

    def iso(dia: int, mes: int, anio: int) -> str | None:
        try:
            return date(anio, mes, dia).isoformat()
        except ValueError:
            return None

    encontrado = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", texto)
    if encontrado:
        a, m, d = (int(x) for x in encontrado.groups())
        return iso(d, m, a)
    encontrado = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", texto)
    if encontrado:
        d, m, a = (int(x) for x in encontrado.groups())
        return iso(d, m, a)
    encontrado = re.search(
        r"\b(\d{1,2})\s+de\s+(" + "|".join(MESES_TEXTO) + r")(?:\s+de\s+(\d{4}))?\b",
        texto,
    )
    if encontrado:
        d = int(encontrado.group(1))
        m = MESES_TEXTO.index(encontrado.group(2)) + 1
        a = int(encontrado.group(3)) if encontrado.group(3) else referencia.year
        return iso(d, m, a)
    return None


def pide_fechas(mensaje: str) -> bool:
    # shortcut: ampliar si aparecen más variantes de fecha flexible.
    texto = _normalizar(mensaje)
    if re.search(r"\d", texto):
        return False
    if re.search(r"\b(?:" + "|".join(MESES_TEXTO) + r"|semana)\b", texto):
        return False
    return bool(re.search(
        r"\b(?:fechas?|cuando|agenda|que dias?|dias disponibles)\b", texto
    ))


def fechas_flexibles(mensaje: str, paquete_id: str | None = None, *,
                     limite: int = 3, hoy: date | None = None) -> list[str]:
    """Propone fechas del roster, nunca inventadas, para lenguaje flexible."""
    texto = _normalizar(mensaje)
    id_dicho = re.search(r"\bpaq-\d+\b", texto)
    pid = id_dicho.group(0).upper() if id_dicho else paquete_id
    if not pid:
        sugeridos = paquetes_sugeridos(mensaje, limite=1)
        pid = sugeridos[0]["id"] if sugeridos else None
    if not pid:
        return []
    paquete = None
    for archivo in sorted(DIR_PAQUETES.glob("PAQ-*.json")):
        candidato = json.loads(archivo.read_text(encoding="utf-8"))
        if candidato["id"] == pid:
            paquete = candidato
            break
    if not paquete:
        return []
    mes = next((m for m in MESES_TEXTO if re.search(rf"\b{m}\b", texto)), None)
    semana = bool(re.search(r"\b(?:esta|proxima)\s+semana\b|\bsemana\s+que\s+viene\b", texto))
    pregunta = bool(re.search(
        r"\b(?:fechas?|cuando|agenda|que dias?|dias disponibles)\b", texto
    ))
    if not (mes or semana or pregunta):
        return []
    hoy = hoy or date.today()
    guia = cargar_roster().get(paquete["guia_asignado"], {})
    fechas = sorted({
        dia for valores in guia.get("disponibilidad", {}).values() for dia in valores
        if dia > hoy.isoformat()
    })
    if mes:
        fechas = [dia for dia in fechas if mes_de_fecha(dia) == mes]
    if semana:
        fechas = [dia for dia in fechas if 0 <= (date.fromisoformat(dia) - hoy).days <= 7]
    fechas = [dia for dia in fechas if mes_de_fecha(dia) in paquete["temporada"]]
    return fechas[:limite]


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
