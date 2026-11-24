"""Mesa de Viaje: interfaz Streamlit del agente de itinerarios (EP2).

La UI usa el mismo `AgentePlanificador` que el nodo `planificar` del grafo:
RAG, tools, replanificación, memoria y traza. Por defecto usa `ClienteFalso`
(sin red ni cuota); el interruptor permite activar Groq y queda rotulado.
"""
import html
import json
import os
import unicodedata
from contextlib import nullcontext
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent
load_dotenv(RAIZ / ".env")

from config_publica import es_publica
from tools.alternativas_chat import fechas_para_paquete, paquetes_sugeridos

from agent.llm_client import ClienteFalso, ClienteLangChain
from agent.metricas import (
    fases_desde_trace,
    filtrar_mediciones,
    leer_metricas_detallado,
    resumen,
)
from agent.memoria import MemoriaAgente
from agent.observabilidad import init_langsmith
from agent.orquestacion import ejecutar_turno
from agent.reasoning_loop import AgentePlanificador
from agent.seguridad import (
    Limitador,
    LimitadorGlobal,
    id_sesion_navegador,
    verificar_corpus,
)
from agent.trace import Trazador
from tools.weather import (
    describir_pronostico,
    es_conflicto_climatico,
    estado_climatico,
    pronostico_determinista,
    pronostico_en_cache,
)

init_langsmith()

CHECKSUM_CORPUS = (RAIZ / "data/internal/.checksum_paquetes").read_text().strip()
N_PAQUETES = len(list((RAIZ / "data/internal/paquetes").glob("PAQ-*.json")))
if not verificar_corpus(RAIZ / "data/internal/paquetes", CHECKSUM_CORPUS):
    st.error("Corpus modificado: la demo se detiene por integridad (OWASP LLM05).")
    st.stop()
@st.cache_resource
def _limitador() -> Limitador:
    return Limitador()


LIMITADOR = _limitador()
LIMITADOR_GLOBAL = LimitadorGlobal()

st.set_page_config(
    page_title="Mesa de Viaje · Itinerarios",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CASO_BALLENAS = {
    "consulta": "observacion de ballenas en el corcovado con guia biologo",
    "fecha": "2027-01-09",
    "cliente": "",
    "sesion": "demo-ep2",
}
CASO_KAYAK = {
    "consulta": "kayak suave para principiantes en Chiloe",
    "fecha": "2026-12-08",
    "cliente": "",
    "sesion": "demo-ep2",
}
CASO_ALERCE = {
    "consulta": "trekking en el parque Alerce Andino cerca de Puerto Montt",
    "fecha": "2026-11-03",
    "cliente": "",
    "sesion": "demo-ep2",
}
CASO_TORRES = {
    "consulta": "trekking exigente en Torres del Paine, quiero hacer la base torres",
    "fecha": "2026-11-05",
    "cliente": "",
    "sesion": "demo-ep2",
}
CASO_VINA = {
    "consulta": "kayak viña del mar diciembre",
    "fecha": "2026-12-15",
    "cliente": "",
    "sesion": "demo-ep2",
}


def _e(valor) -> str:
    return html.escape(str(valor if valor is not None else ""))


def _leer_json(ruta: Path, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return defecto


GUIAS = {
    g["id"]: g
    for g in _leer_json(RAIZ / "data" / "internal" / "guias_roster.json", {"guias": []})[
        "guias"
    ]
}


def _cargar_paquete(paquete_id: str | None) -> dict | None:
    if not paquete_id:
        return None
    archivos = sorted((RAIZ / "data" / "internal" / "paquetes").glob(f"{paquete_id}-*.json"))
    if not archivos:
        return None
    try:
        return json.loads(archivos[0].read_text(encoding="utf-8"))
    except Exception:
        return None


def _requiere_aceptacion(pid_original: str | None, pid_nuevo: str, catalogo: dict) -> bool:
    """Una alternativa distinta en atributos del servicio no se adopta sola."""
    if not pid_original or pid_original == pid_nuevo:
        return False
    original, alternativa = catalogo.get(pid_original), catalogo.get(pid_nuevo)
    if not original or not alternativa:
        return True
    return any(
        original.get(clave) != alternativa.get(clave)
        for clave in ("region", "tipo_actividad", "dificultad", "precio_clp")
    )


def _clp(valor) -> str:
    try:
        return "$" + f"{int(valor):,}".replace(",", ".")
    except Exception:
        return "—"


# Coordenadas de los lugares del catalogo (clave en minusculas sin tildes,
# se compara por substring contra el campo "lugar" de cada dia).
# Orden importa: las claves mas especificas van antes.
_COORDENADAS = [
    ("laguna cerro castillo", -46.067, -72.200),
    ("refugio paine grande", -51.073, -73.095),
    ("cueva del milodon", -51.566, -72.619),
    ("fiordo ultima esperanza", -51.700, -72.600),
    ("dientes de navarino", -54.983, -67.667),
    ("laguna san rafael", -46.650, -73.850),
    ("lago todos los santos", -41.083, -72.250),
    ("nahuelbuta", -37.817, -73.013),
    ("puerto williams", -54.933, -67.617),
    ("puerto aysen", -45.400, -72.683),
    ("cerro castillo", -46.061, -72.191),
    ("coyhaique", -45.575, -72.067),
    ("puerto varas", -41.319, -72.985),
    ("petrohue", -41.139, -72.403),
    ("corral", -39.889, -73.431),
    ("isla mancera", -39.890, -73.394),
    ("lago ranco", -40.321, -72.480),
    # Referencia insular, no punto de embarque: es.wikipedia.org/wiki/Isla_Huapi
    ("isla huapi", -40.222, -72.378),
    ("punihuil", -41.878, -73.928),
    ("volcan villarrica", -39.420, -71.930),
    ("parque alerce andino", -41.474, -72.658),
    ("lago chapo", -41.471, -72.585),
    ("puerto montt - angelmo", -41.476, -72.945),
    ("caleta la arena", -41.445, -72.770),
    ("cochamo", -41.498, -72.317),
    ("mirador base torres", -50.957, -73.318),
    ("valle del frances", -50.980, -73.250),
    ("torres del paine", -50.941, -73.402),
    ("lago grey", -50.977, -73.386),
    ("lago caburgua", -39.145, -71.988),
    ("termas de huife", -39.133, -71.930),
    ("isla lemuy", -42.700, -73.530),
    ("fjord comau", -42.333, -72.417),
    ("hornopiren", -42.037, -72.468),
    ("golfo de corcovado", -43.588, -74.450),
    ("conguillio", -38.364, -71.660),
    ("quetrupillan", -39.493, -71.966),
    ("puerto natales", -51.730, -72.505),
    ("chonchi", -42.625, -73.770),
    ("ancud", -41.909, -73.824),
    ("castro", -42.480, -73.763),
    ("pucon", -39.283, -71.954),
    ("villarrica", -39.286, -72.228),
]


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto.lower())
        if unicodedata.category(c) != "Mn"
    )


def _puntos_paquete(paquete_id: str | None) -> list[dict] | None:
    if not paquete_id:
        return None
    paquete = _cargar_paquete(paquete_id)
    if not paquete:
        return None
    puntos = []
    for dia in paquete.get("itinerario", []):
        lugar = _sin_tildes(str(dia.get("lugar", "")))
        for clave, lat, lon in _COORDENADAS:
            if clave in lugar:
                puntos.append({"lat": lat, "lon": lon, "dia": dia.get("dia"), "lugar": dia.get("lugar")})
                break
    return puntos or None


def _contar_lineas(ruta: str | Path) -> int:
    try:
        return len(Path(ruta).read_text(encoding="utf-8").splitlines())
    except Exception:
        return 0


def _leer_trace(ruta: str | Path, desde: int = 0, *, trace_id: str | None = None) -> list[dict]:
    try:
        lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
    except Exception:
        return []
    eventos = []
    for linea in lineas:
        try:
            evento = json.loads(linea)
        except Exception:
            continue
        if trace_id and evento.get("trace_id") != trace_id:
            continue
        eventos.append(evento)
    return eventos[desde:]


def _memoria(sesion: str) -> list[dict]:
    if not sesion:
        return []
    datos = _leer_json(RAIZ / "memoria" / "sesiones.json", {})
    return datos.get(sesion, [])[-8:]


def _panel(titulo: str, meta: str, cuerpo: str, clase: str = "") -> str:
    meta_html = f'<span class="panel-meta">{_e(meta)}</span>' if meta else ""
    return (
        f'<section class="panel {clase}">'
        f'<header class="panel-head"><h2>{_e(titulo)}</h2>{meta_html}</header>'
        f'<div class="panel-body">{cuerpo}</div></section>'
    )


def _empty(titulo: str, texto: str) -> str:
    return (
        f'<div class="empty"><p class="empty-title">{_e(titulo)}</p>'
        f"<p>{_e(texto)}</p></div>"
    )


def _chips(valores: list[str]) -> str:
    if not valores:
        return '<span class="minor">Sin fuentes citadas en esta corrida.</span>'
    return "".join(f'<span class="chip">{_e(v)}</span>' for v in valores)


def _paquete_html(resultado: dict | None) -> str:
    if not resultado:
        return _empty(
            "La propuesta aparece aquí",
            "Elige un caso o escribe un pedido y pulsa Preparar itinerario.",
        )

    if resultado.get("detalle") == "fuera_de_dominio":
        return (
            '<div class="outside"><span class="outside-label">FUERA DE DOMINIO</span>'
            "<p>La consulta no se parece a los paquetes de la agencia. "
            "El agente no fuerza un itinerario ni quema herramientas.</p></div>"
        )

    if resultado.get("detalle") == "saludo":
        return _empty("¡Hola!", resultado.get("texto", ""))

    paquete = _cargar_paquete(resultado.get("paquete_id"))
    if not paquete:
        detalle = resultado.get("detalle") or "sin conflicto registrado"
        # B3: badge anti-alucinación con [SIN_COBERTURA] (rechazo geográfico)
        badge_cobertura = ""
        detalle_lower = detalle.lower()
        if detalle and ("cobertura" in detalle_lower or "sur" in detalle_lower or "viña" in detalle_lower or "valparaíso" in detalle_lower or "santiago" in detalle_lower):
            badge_cobertura = (
                '<span style="display:inline-block;background:#b91c1c;color:#fff;padding:3px 8px;border-radius:4px;font-size:0.72rem;font-weight:700;margin-bottom:6px;letter-spacing:0.02em;">RECHAZADO · cobertura sur de Chile</span>'
                '<p style="font-size:0.78rem;color:#a33;margin-top:4px;"><b>[SIN_COBERTURA]</b> El agente no inventa un paquete: rechaza la zona (Viña del Mar / Valparaíso / Santiago) porque está fuera del ámbito de la agencia del sur.</p>'
            )
        return (
            '<div class="conflict"><div class="conflict-head">SIN ALTERNATIVA VIABLE</div>'
            + badge_cobertura +
            f"<p>{_e(detalle)}</p>"
            + '<p class="minor">El agente no inventa un paquete: deja el conflicto visible.</p></div>'
        )

    original = _cargar_paquete(resultado.get("original_id"))
    final_id = paquete.get("id", "—")
    ruta_html = ""
    if original and original.get("id") != final_id:
        ruta_html = (
            '<div class="route"><span class="route-label">RUTA DE DECISIÓN</span>'
            '<div class="route-line">'
            f'<span class="route-old mono">{_e(original.get("id"))}</span>'
            '<span class="route-arrow">→</span>'
            f'<span class="route-new mono">{_e(final_id)}</span>'
            "</div></div>"
        )
    elif original:
        ruta_html = (
            '<div class="route"><span class="route-label">RUTA DE DECISIÓN</span>'
            f'<div class="route-line"><span class="route-new mono">{_e(final_id)}</span>'
            '<span class="route-tag route-tag-ok">SIN CAMBIO</span></div></div>'
        )

    # B1: diff antes/después del replan (comparación lado a lado)
    diff_html = ""
    if original and original.get("id") != final_id:
        o, f_ = original, paquete
        campos = [
            ("Paquete", o.get("id"), f_.get("id")),
            ("Región", o.get("region", "—"), f_.get("region", "—")),
            ("Temporada", ", ".join(o.get("temporada", [])), ", ".join(f_.get("temporada", []))),
            ("Senderos", ", ".join(o.get("senderos", [])) or "—", ", ".join(f_.get("senderos", [])) or "—"),
            ("Guía", o.get("guia_asignado", "—"), f_.get("guia_asignado", "—")),
            ("Precio", _clp(o.get("precio_clp")), _clp(f_.get("precio_clp"))),
            ("Duración", f"{o.get('dias', '—')} días", f"{f_.get('dias', '—')} días"),
        ]
        def columna(titulo, indice, clase):
            filas = "".join(
                f'<div class="compare-row"><span>{_e(etiqueta)}</span><span>{_e(valores[indice])}</span></div>'
                for etiqueta, *valores in campos
            )
            return f'<div class="compare-col {clase}"><h4>{titulo}</h4>{filas}</div>'
        diff_html = (
            '<div class="compare"><div class="compare-head"><span>ANTES → DESPUÉS</span>'
            '<span class="compare-tag">REPLANIFICADO</span></div>'
            '<div class="compare-grid">'
            + columna("ANTES", 0, "compare-old")
            + columna("DESPUÉS", 1, "compare-new")
            + "</div></div>"
        )
    ruta_html += diff_html
    guia = GUIAS.get(paquete.get("guia_asignado"), {})
    guia_nombre = guia.get("nombre", paquete.get("guia_asignado", "—"))
    temporada = ", ".join(paquete.get("temporada", []))
    dias = paquete.get("dias", "—")
    precio = _clp(paquete.get("precio_clp"))

    tags = "".join(
        f'<span class="chip">{_e(t)}</span>'
        for t in (
            str(paquete.get("tipo_actividad", "")).replace("_", " "),
            str(paquete.get("dificultad", "")),
            f"{dias} días",
            f"hasta {paquete.get('capacidad_max', '—')} personas",
            f"guía {guia_nombre}",
        )
        if t and not t.startswith("None")
    )

    itinerario = []
    for dia in paquete.get("itinerario", []):
        itinerario.append(
            '<div class="day">'
            f'<span class="day-num">D{_e(dia.get("dia"))}</span>'
            '<div class="day-body">'
            f'<p>{_e(dia.get("actividad"))}</p>'
            f'<small>{_e(dia.get("lugar"))}'
            + (f' · {_e(dia.get("sendero"))}' if dia.get("sendero") else "")
            + "</small></div></div>"
        )

    conflicto_html = ""
    if resultado.get("conflicto"):
        detalle = resultado.get("detalle") or "conflicto sin detalle"
        if resultado.get("replanificado"):
            conflicto_html = (
                '<div class="conflict"><div class="conflict-head">CONFLICTO RESUELTO</div>'
                f"<p>{_e(detalle)}</p>"
                '<p class="minor">La propuesta final ya fue validada contra las fuentes consultadas.</p>'
                "</div>"
            )
        else:
            conflicto_html = (
                '<div class="conflict"><div class="conflict-head">CONFLICTO ABIERTO</div>'
                f"<p>{_e(detalle)}</p></div>"
            )
    elif resultado.get("estado_verificacion", "pendiente") == "verificado":
        conflicto_html = (
            '<div class="ok-line"><span class="dot ok"></span>'
            "Sin conflictos en las fuentes consultadas para esta fecha.</div>"
        )
    else:
        conflicto_html = (
            '<div class="conflict"><div class="conflict-head">VERIFICACIÓN PENDIENTE</div>'
            "<p>Faltan datos para validar todas las condiciones. Esta propuesta no es una "
            "reserva confirmada ni una garantía de seguridad.</p></div>"
        )

    return (
        f'<div class="package">'
        f'<div class="package-head"><div><span class="pkg-id mono">{_e(final_id)}</span>'
        f'<h2>{_e(paquete.get("nombre"))}</h2>'
        f'<p class="pkg-region">{_e(paquete.get("region"))} · {_e(dias)} días</p></div>'
        f'<div class="pkg-price"><span>VALOR DEL PAQUETE</span><b>{_e(precio)}</b>'
        '<small>CLP</small></div></div>'
        f'<div class="chips pkg-tags">{tags}</div>'
        f'<p class="pkg-summary">{_e(paquete.get("resumen"))}</p>'
        f'<div class="season"><span>TEMPORADA</span> {_e(temporada)}</div>'
        f"{ruta_html}"
        f'<div class="sec-label">ITINERARIO PROPUESTO</div>'
        f'<div class="itinerary">{"".join(itinerario)}</div>'
        f"{conflicto_html}"
        f'<div class="sec-label">FUENTES CITADAS</div>'
        f'<div class="chips">{_chips(resultado.get("fuentes", []))}</div>'
        "</div>"
    )


def _memoria_html(sesion: str) -> str:
    turnos = _memoria(sesion)
    if not turnos:
        return _panel(
            "Memoria de la sesión",
            sesion or "sin sesión",
            _empty(
                "Todavía no hay turnos",
                "Cada pedido queda en el buffer de corto plazo y en la memoria semántica de largo plazo.",
            ),
        )
    filas = []
    for i, turno in enumerate(turnos, start=1):
        estado = (
            "replanificado"
            if turno.get("replanificado")
            else "conflicto"
            if turno.get("conflicto")
            else "ok"
        )
        paquete = turno.get("paquete_id") or "sin paquete"
        fecha = turno.get("fecha") or "sin fecha"
        filas.append(
            '<div class="memory-row">'
            f'<span class="memory-index">T{i}</span>'
            '<div class="memory-body">'
            f'<p>{_e(turno.get("consulta"))}</p>'
            f'<small>{_e(fecha)} · <span class="mono">{_e(paquete)}</span> · {_e(estado)}</small>'
            "</div></div>"
        )
    return _panel(
        "Memoria de la sesión",
        f"{sesion} · {len(turnos)} turnos",
        "".join(filas)
        + '<p class="minor">La recuperación semántica de largo plazo se cita como '
        "<span class=\"mono\">memoria:&lt;sesión&gt;</span> cuando aporta al pedido.</p>",
    )


def _trace_html(resultado: dict | None, trace: list[dict]) -> str:
    if not resultado:
        return _panel(
            "Trazabilidad",
            "trace.jsonl",
            _empty(
                "La traza aparece después del itinerario",
                "Recuperación, tools, conflicto, respuesta y memoria quedan en el archivo.",
            ),
        )
    filas = []
    for evento in trace[-18:]:
        detalle = " · ".join(
            f"{k}={str(v)[:80]}"
            for k, v in evento.items()
            if k not in ("paso", "tipo", "hora_utc", "t_ms")
        )
        filas.append(
            '<div class="trace-row">'
            f'<span class="trace-step">{int(evento.get("paso", 0)):02d}</span>'
            f'<span class="trace-type">{_e(evento.get("tipo"))}</span>'
            f'<span class="trace-detail">{_e(detalle)}</span></div>'
        )
    cuerpo = (
        f'<div class="kv"><span>Modelo</span><b class="mono">{_e(resultado.get("modelo"))}</b></div>'
        f'<div class="kv"><span>Paquete final</span><b class="mono">{_e(resultado.get("paquete_id") or "—")}</b></div>'
        f'<div class="kv"><span>Replanificado</span><b>{"sí" if resultado.get("replanificado") else "no"}</b></div>'
        '<div class="sec-label">EVENTOS DE ESTA CORRIDA</div>'
        + ('<div class="trace">' + "".join(filas) + "</div>" if filas else '<p class="minor">Sin eventos nuevos.</p>')
    )
    return _panel("Trazabilidad", "trace.jsonl", cuerpo)


def _dashboard_html(resultado: dict | None, trace: list[dict]) -> str:
    if not resultado:
        return _panel(
            "Observabilidad",
            "latencia · errores · memoria",
            _empty(
                "El dashboard aparece después del itinerario",
                "Métricas de la corrida, duración por fase y resumen acumulado.",
            ),
        )
    detalle = leer_metricas_detallado()
    modo = "determinista" if resultado.get("modo_ejecucion") == "falso" else resultado.get("modo_ejecucion")
    sesion = resultado.get("thread_id") or "todas"
    traza = resultado.get("trace_id") or "actual"
    filtradas = filtrar_mediciones(
        detalle["registros"],
        modo=modo,
        operacion="planificar",
        trace_id=resultado.get("trace_id") or None,
        sesion_id=resultado.get("thread_id") or None,
    )
    seleccionadas = filtradas["seleccionadas"]
    actual = seleccionadas[-1] if seleccionadas else {}
    historico = resumen(seleccionadas)
    fases = fases_desde_trace(trace)
    max_ms = max((f["latencia_ms"] for f in fases), default=0) or 1
    filas = "".join(
        '<div class="fase-row">'
        f'<span class="trace-type">{_e(f["de"])} → {_e(f["a"])}</span>'
        f'<span class="trace-detail">{f["latencia_ms"]:.0f} ms</span>'
        '<span class="fase-bar" style="width:'
        f'{max(2, 100 * f["latencia_ms"] / max_ms):.0f}%"></span></div>'
        for f in fases
    )
    n = historico.get("n", 0)
    cuerpo = (
        '<div class="kv"><span>Filtros:</span><b class="mono">'
        f'{_e(modo or "todos")} · planificar · sesión {_e(sesion or "todas")} · traza {_e(traza or "actual")}'
        '</b></div>'
        f'<div class="kv"><span>Corridas (n)</span><b class="mono">{n}</b></div>'
        f'<div class="kv"><span>Latencia total</span><b class="mono">{actual.get("latencia_ms", 0):.0f} ms</b></div>'
        + (
            f'<div class="kv"><span>p50 / p95 ({n} corridas, ms)</span>'
            f'<b class="mono">{historico.get("latencia_p50_ms", 0):.0f} / {historico.get("latencia_p95_ms", 0):.0f}</b></div>'
            if n else '<div class="kv"><span>p50 / p95</span><b class="mono">N/D</b></div>'
        )
        + (
            f'<div class="kv"><span>Errores técnicos / degradaciones</span>'
            f'<b class="mono">{historico.get("errores_tecnicos", 0)} / {historico.get("degradaciones", 0)}</b></div>'
            if n else '<div class="kv"><span>Errores técnicos / degradaciones</span><b class="mono">N/D</b></div>'
        )
        + (
            f'<div class="kv"><span>Tokens entrada / salida (si se conocen)</span>'
            f'<b class="mono">{historico.get("tokens_entrada", 0)} / {historico.get("tokens_salida", 0)}</b></div>'
            if n else ""
        )
        + (
            f'<div class="kv"><span>pico Python ({n} corridas, KB)</span>'
            f'<b class="mono">{historico.get("memoria_pico_kb", 0):.0f}</b></div>'
            if n else '<div class="kv"><span>pico Python</span><b class="mono">N/D</b></div>'
        )
        + (
            f'<div class="kv"><span>Legado / registros ignorados</span>'
            f'<b class="mono">{len(filtradas["legado"])} / {len(filtradas["ignoradas"]) + len(detalle["ignoradas"])}</b></div>'
        )
        + '<div class="sec-label">DURACIÓN POR FASE (ms)</div>'
        + ('<div class="trace">' + filas + "</div>" if filas else '<p class="minor">Sin fases medidas (N/D): no se inventan tiempos a partir de marcas antiguas.</p>')
    )
    return _panel("Observabilidad", "latencia · errores · memoria", cuerpo)


def _header_html(resultado: dict | None, fake: bool) -> str:
    estado = "PROPUESTA LISTA" if resultado and resultado.get("paquete_id") else ("REVISAR PROPUESTA" if resultado else "SIN PREPARAR")
    modo = "DETERMINISTA · SIN GROQ" if fake else "GROQ REAL"
    modo_clase = "mode-fake" if fake else "mode-real"
    return (
        '<div class="topbar">'
        '<div class="brand"><span class="brand-mark">MV</span>'
        "<div><h1>Mesa de Viaje</h1>"
        "<p>Agencia boutique · sur de Chile</p></div></div>"
        f'<div class="top-meta"><span class="dot"></span><span>{_e(estado)}</span>'
        f'<span class="sep"></span><span class="mode {modo_clase}">{_e(modo)}</span></div>'
        "</div>"
    )


def firma_contexto(*, origen, sesion_id, modo_ejecucion, consulta, paquete_id, fecha) -> tuple:
    return (
        origen, (sesion_id or "").strip(), modo_ejecucion, (consulta or "").strip(),
        (paquete_id or "").strip(), (fecha or "").strip(),
    )


def firma_preparacion(resultado: dict) -> tuple:
    contexto = resultado.get("contexto_preparacion") or {}
    return firma_contexto(
        origen=resultado.get("origen"), sesion_id=resultado.get("thread_id"),
        modo_ejecucion=resultado.get("modo_ejecucion"), consulta=contexto.get("consulta"),
        paquete_id=contexto.get("seleccion") or resultado.get("paquete_id"),
        fecha=contexto.get("fecha") or resultado.get("fecha"),
    )


def preparacion_vigente(resultado: dict, *, origen, sesion_id, modo_ejecucion, consulta, paquete_id, fecha, destinatario=None) -> bool:
    if not resultado or not resultado.get("paquete_id"):
        return False
    if firma_preparacion(resultado) != firma_contexto(
        origen=origen, sesion_id=sesion_id, modo_ejecucion=modo_ejecucion,
        consulta=consulta, paquete_id=paquete_id, fecha=fecha,
    ):
        return False
    guardado = resultado.get("destinatario")
    return guardado is None or destinatario is None or guardado == (destinatario or "").strip()


def invalidar_preparacion(origen: str) -> None:
    if (st.session_state.get("resultado") or {}).get("origen") != origen:
        return
    for clave in ("resultado", "trace", "reserva", "reserva_error", "consulta_resultado", "correo_previsualizado"):
        st.session_state.pop(clave, None)


def _cambiar_caso(caso: dict, clave: str, etiqueta: str) -> None:
    st.session_state.update(caso)
    st.session_state["caso_activo"] = {
        "clave": clave, "etiqueta": etiqueta, "consulta": caso["consulta"],
    }
    invalidar_preparacion("caso")
    invalidar_preparacion("chat")
    for clave_limpia in ("chat_borrador", "chat_revision", "chat_alternativa_pendiente"):
        st.session_state.pop(clave_limpia, None)
    st.session_state["drawer"] = None


def _ejecutar(consulta: str, fecha: str, cliente: str, sesion: str, fake: bool, paquete_id_elegido: str | None = None) -> bool:
    if not consulta.strip():
        st.error("Escribe un pedido antes de preparar el itinerario.")
        return
    if not LIMITADOR.permitir(f"{sesion or 'anon'}:planificar") or not LIMITADOR_GLOBAL.permitir():
        st.error("Limite de solicitudes alcanzado. Espera un minuto (OWASP LLM06).")
        return
    if not fake and not os.getenv("GROQ_API_KEY"):
        st.error("Falta GROQ_API_KEY en .env. Activa el modo determinista o configura la clave.")
        return
    # Un intento nuevo sustituye al anterior: si falla, no queda una propuesta
    # vieja que se pueda reservar como si correspondiera a este pedido.
    for clave in ("resultado", "trace", "reserva", "consulta_resultado", "reserva_error"):
        st.session_state.pop(clave, None)
    archivo_trace = RAIZ / "logs" / "trace.jsonl"
    previas = _contar_lineas(archivo_trace)
    llm = ClienteFalso() if fake else ClienteLangChain()
    agente = AgentePlanificador(
        llm=llm,
        trazador=Trazador(),
        proveedor_clima=pronostico_determinista if fake else pronostico_en_cache,
        memoria=MemoriaAgente(),
    )
    live = st.empty()
    estado = []
    try:
        with st.spinner("Recuperando paquetes, verificando senderos, clima y guía..."):
            respuesta = ejecutar_turno(
                agente, consulta.strip(),
                fecha=fecha.strip() or None,
                sesion_id=sesion.strip() or None,
                modo="plan",
                on_chunk=lambda t: (estado.append(t), live.markdown("".join(estado) + "▌")),
                paquete_id_elegido=paquete_id_elegido,
            )
    except ValueError as exc:
        st.error(f"Revisa la fecha: {exc}")
        return
    except Exception as exc:
        st.error(f"No se pudo preparar el itinerario: {exc}")
        return
    live.empty()

    st.session_state["resultado"] = {
        "fecha": fecha.strip(),
        "solicitud_chat": {"paquete_id": paquete_id_elegido, "fecha": fecha.strip()} if paquete_id_elegido else None,
        "paquete_id": respuesta.paquete_id,
        "original_id": respuesta.paquete_original_id,
        "texto": respuesta.texto,
        "conflicto": respuesta.conflicto,
        "detalle": respuesta.detalle_conflicto,
        "fuentes": respuesta.fuentes_citadas,
        "replanificado": respuesta.replanificado,
        "modelo": "ClienteFalso (sin Groq)" if fake else getattr(llm, "modelo", type(llm).__name__),
        "trace": respuesta.archivo_trace,
        "trace_id": getattr(respuesta, "trace_id", ""),
        "modo": respuesta.modo,
        "origen": "chat" if paquete_id_elegido else "caso",
        "contexto_preparacion": {
            "consulta": consulta.strip(), "seleccion": paquete_id_elegido, "fecha": fecha.strip(),
        },
        "modo_ejecucion": "falso" if fake else "groq",
        "thread_id": sesion.strip(),
        "destinatario": cliente.strip() or "sin-nombre",
    }
    st.session_state["trace"] = _leer_trace(
        respuesta.archivo_trace, trace_id=getattr(respuesta, "trace_id", "")
    )
    st.session_state["reserva"] = None
    st.session_state.pop("consulta_resultado", None)
    return True


def _panel_fechas(consulta: str, fecha: str, cliente: str, sesion: str, fake: bool) -> None:
    """Muestra fechas reales del guía antes de pedir una al usuario."""
    pid = st.session_state.get("paquete_elegido")
    if not pid:
        for paquete in paquetes_sugeridos(consulta):
            if st.button(f'Ver fechas: {paquete["nombre"]}'):
                st.session_state["paquete_elegido"] = paquete["id"]
                st.rerun()
        return
    nombre = (_cargar_paquete(pid) or {}).get("nombre", pid)
    st.caption(f"Fechas registradas con guía para {nombre} (temporada y agenda comprobadas):")
    referencia = fecha.strip() or date.today().isoformat()
    for dia in fechas_para_paquete(pid, referencia):
        if st.button(f"Preparar el {date.fromisoformat(dia):%d/%m/%Y}"):
            st.session_state["fecha"] = dia
            if _ejecutar(consulta, dia, cliente, sesion, fake, paquete_id_elegido=pid):
                st.session_state.pop("drawer", None)
                st.rerun()


def _panel_conflicto(resultado: dict | None, consulta: str, fecha: str, cliente: str,
                     sesion: str, fake: bool) -> None:
    """Convierte un conflicto de guía en fechas concretas listas para preparar."""
    if not resultado or not resultado.get("conflicto") or resultado.get("replanificado"):
        return
    if "guia no disponible" not in _sin_tildes((resultado.get("detalle") or "").lower()):
        return
    pid = resultado.get("paquete_id") or resultado.get("original_id")
    if not pid:
        return
    fechas = fechas_para_paquete(pid, fecha.strip() or date.today().isoformat())
    if not fechas:
        return
    st.caption("El guía no tiene agenda ese día. Estas fechas sí están registradas con guía:")
    for dia in fechas:
        if st.button(f"Preparar el {date.fromisoformat(dia):%d/%m/%Y}"):
            if _ejecutar(consulta, dia, cliente, sesion, fake, paquete_id_elegido=pid):
                st.session_state.pop("drawer", None)
                st.rerun()


def _consultar(consulta: str, fecha: str, cliente: str, sesion: str, fake: bool, historial: list | None = None, revisacion: dict | None = None) -> dict | None:
    if not consulta.strip():
        st.error("Escribe una consulta antes de preguntar.")
        return
    if not LIMITADOR.permitir(f"{sesion or 'anon'}:consultar") or not LIMITADOR_GLOBAL.permitir():
        st.error("Limite de solicitudes alcanzado. Espera un minuto (OWASP LLM06).")
        return
    if not fake and not os.getenv("GROQ_API_KEY"):
        st.error("Falta GROQ_API_KEY en .env. Activa el modo determinista o configura la clave.")
        return
    archivo_trace = RAIZ / "logs" / "trace.jsonl"
    previas = _contar_lineas(archivo_trace)
    llm = ClienteFalso() if fake else ClienteLangChain()
    agente = AgentePlanificador(
        llm=llm,
        trazador=Trazador(),
        proveedor_clima=pronostico_determinista if fake else pronostico_en_cache,
        memoria=MemoriaAgente(),
    )
    live = st.empty()
    estado = []
    try:
        with st.spinner("Consultando paquetes, memoria y fuentes internas..."):
            on_chunk = lambda t: (estado.append(t), live.markdown("".join(estado) + "▌"))
            if historial is not None:
                respuesta = ejecutar_turno(
                    agente, consulta.strip(), sesion_id=sesion.strip() or None,
                    modo="chat", on_chunk=on_chunk, historial=historial,
                    borrador=st.session_state.get("chat_borrador"), revisacion=revisacion,
                )
            else:
                respuesta = ejecutar_turno(
                    agente, consulta.strip(),
                    fecha=fecha.strip() or None,
                    sesion_id=sesion.strip() or None,
                    modo="consulta", on_chunk=on_chunk,
                )
    except ValueError as exc:
        st.error(str(exc) if historial is not None else f"Revisa la fecha: {exc}")
        return
    except Exception as exc:
        st.error(f"No se pudo responder la consulta: {exc}")
        return
    live.empty()

    consulta_resultado = {
        "texto": respuesta.texto,
        "borrador": respuesta.borrador,
        "fuera_de_dominio": respuesta.detalle_conflicto == "fuera_de_dominio",
        "saludo": respuesta.detalle_conflicto == "saludo",
        "revision": respuesta.detalle_conflicto == "revision_no_disponible",
        "fuentes": respuesta.fuentes_citadas,
        "modelo": "ClienteFalso (sin Groq)" if fake else getattr(llm, "modelo", type(llm).__name__),
        "trace": _leer_trace(respuesta.archivo_trace, trace_id=getattr(respuesta, "trace_id", "")),
    }
    st.session_state["consulta_resultado"] = consulta_resultado
    return consulta_resultado


def _voucher_texto(resultado: dict | None, reserva: dict) -> str:
    r = reserva["reserva"]
    paquete = _cargar_paquete(r.get("paquete_id")) or {}
    guia = GUIAS.get(paquete.get("guia_asignado"), {})
    lineas = [
        "MESA DE VIAJE · COMPROBANTE DE SOLICITUD",
        f"Código: {Path(reserva['ruta']).stem}",
        f"Paquete: {r.get('paquete_id', '—')}",
        f"Nombre: {r.get('paquete_nombre', '—')}",
        f"Cliente: {r.get('cliente', '—')}",
        f"Fecha: {r.get('fecha', '—')}",
        f"Región: {paquete.get('region', '—')}",
        f"Guía previsto en el catálogo (sin asignación): {guia.get('nombre', paquete.get('guia_asignado', '—'))}",
        f"Precio: {_clp(paquete.get('precio_clp'))}",
        "Itinerario:",
    ]
    for dia in paquete.get("itinerario", []):
        lugar = dia.get("lugar", "—")
        sendero = dia.get("sendero")
        detalle = f"{lugar} · {sendero}" if sendero else lugar
        lineas.append(f"  D{dia.get('dia', '—')}: {dia.get('actividad', '—')} ({detalle})")
    correo_salida = reserva.get("correo")
    if correo_salida:
        estado = "confirmación enviada" if correo_salida.get("ok") else "correo no enviado"
        lineas.append(f"Correo: {estado} · {correo_salida.get('detalle', '')}")
    return "\n".join(lineas) + "\n"


def _reservar(resultado: dict | None, fecha: str, cliente: str, correo: str, fake: bool, *, origen=None, sesion_id=None, modo_ejecucion=None, consulta=None, paquete_id=None, fecha_contexto=None, destinatario=None) -> None:
    if not resultado or not resultado.get("paquete_id"):
        st.error("No hay un paquete final para reservar.")
        return
    validacion = dict(
        origen=resultado.get("origen") if origen is None else origen,
        sesion_id=resultado.get("thread_id", "") if sesion_id is None else sesion_id,
        modo_ejecucion=("falso" if fake else "groq") if modo_ejecucion is None else modo_ejecucion,
        consulta=(resultado.get("contexto_preparacion") or {}).get("consulta", "") if consulta is None else consulta,
        paquete_id=resultado.get("paquete_id") if paquete_id is None else paquete_id,
        fecha=resultado.get("fecha", "") if fecha_contexto is None else fecha_contexto,
        destinatario=(cliente.strip() or "sin-nombre") if destinatario is None else destinatario,
    )
    if "contexto_preparacion" in resultado and not preparacion_vigente(resultado, **validacion):
        etiquetas = ("origen", "sesión", "modo", "pedido", "paquete", "fecha")
        actual = firma_contexto(**{k: validacion[k] for k in (
            "origen", "sesion_id", "modo_ejecucion", "consulta", "paquete_id", "fecha",
        )})
        cambiados = [
            nombre for nombre, antes, despues in zip(etiquetas, firma_preparacion(resultado), actual)
            if antes != despues
        ]
        guardado = resultado.get("destinatario")
        if guardado is not None and validacion["destinatario"] is not None and guardado != validacion["destinatario"].strip():
            cambiados.append("destinatario")
        detalle = f" Cambió: {', '.join(cambiados)}." if cambiados else ""
        st.error(
            "Esta preparación ya no corresponde al pedido, la sesión o el modo actuales."
            + detalle + " Vuelve a Verificar condiciones."
        )
        return
    fecha = resultado.get("fecha", fecha)
    if not fecha.strip():
        st.error("La reserva necesita una fecha ISO (YYYY-MM-DD).")
        return
    # Bloquea doble clic mientras JSON y SMTP corren; se activa solo tras validar.
    if st.session_state.get("reservando"):
        return
    st.session_state["reservando"] = True
    ruta_traza = resultado.get("trace")
    trazador = Trazador(ruta_traza) if ruta_traza else None
    if trazador:
        trazador.nueva_peticion(
            trace_id=resultado.get("trace_id") or None,
            thread_id=sesion_id or resultado.get("thread_id"),
            operacion="reservar",
            modo=modo_ejecucion or ("falso" if fake else "groq"),
        )
    from tools.correo import enviar_correo
    from tools.reserva import crear_reserva

    try:
        try:
            with (trazador.span("crear_solicitud", resultado="creada") if trazador else nullcontext()) as medicion_crear:
                salida = crear_reserva(resultado["paquete_id"], fecha.strip(), cliente.strip() or "sin-nombre")
                if salida.get("duplicado") and medicion_crear is not None:
                    medicion_crear["resultado"] = "duplicado"
        except Exception as exc:
            mensaje = f"Reserva no registrada: {exc}"
            st.session_state["reserva_error"] = mensaje
            st.error(mensaje)
            return
        if salida.get("duplicado"):
            with (trazador.span("enviar_correo", resultado="omitido_duplicado") if trazador else nullcontext()):
                pass
            salida["correo"] = {
                "ok": False,
                "detalle": "solicitud ya existente: correo no reenviado (puede haberse enviado antes)",
            }
        elif correo.strip():
            firma_actual = (
                resultado.get("paquete_id"), fecha, cliente.strip().casefold(),
                correo.strip().casefold(), "falso" if fake else "groq",
                resultado.get("trace_id", ""),
            )
            guardado = st.session_state.get("correo_previsualizado")
            if guardado and guardado.get("firma") == firma_actual:
                # Se envía exactamente el objeto mostrado en la vista previa.
                borrador = {"asunto": guardado["asunto"], "cuerpo": guardado["cuerpo"]}
            else:
                # Sin vista previa vigente no se envía: el borrador nunca fue consentido.
                st.session_state.pop("correo_previsualizado", None)
                aviso = (
                    "Solicitud registrada sin correo: no había una vista previa vigente. "
                    "No se enviará ningún mensaje automáticamente."
                )
                salida["correo"] = {"ok": False, "detalle": aviso}
                st.info(aviso)
                borrador = None
            if borrador is not None:
                with (trazador.span("enviar_correo", resultado="enviado" if not fake else "omitido_determinista") if trazador else nullcontext()) as medicion_envio:
                    try:
                        salida["correo"] = (
                            {"ok": False, "detalle": "modo determinista: correo no enviado (sin red)"}
                            if fake
                            else enviar_correo(correo.strip(), borrador["asunto"], borrador["cuerpo"])
                        )
                    except Exception as exc:
                        if medicion_envio is not None:
                            medicion_envio["resultado"] = "fallo"
                            medicion_envio["error_tecnico"] = type(exc).__name__
                        # La escritura ya ocurrió: conservar el identificador y avisar.
                        salida["correo"] = {"ok": False, "detalle": f"correo no enviado: {exc}"}
                        st.error(f"Solicitud registrada, pero el correo no partió: {exc}")
        else:
            with (trazador.span("enviar_correo", resultado="omitido_sin_destino") if trazador else nullcontext()):
                pass
            salida["correo"] = None
        st.session_state["reserva"] = salida
        st.session_state.pop("reserva_error", None)
        st.session_state["drawer"] = None
        st.rerun()
    finally:
        st.session_state["reservando"] = False


CSS = r"""
:root {
  --paper: #f3eee4;
  --paper-2: #ede5d7;
  --panel: #fbf7ef;
  --panel-2: #f7f0e4;
  --ink: #232a26;
  --muted: #65655b;
  --dim: #8a877a;
  --line: #d4c8b6;
  --line-strong: #b9aa94;
  --forest: #2d5847;
  --forest-2: #3f725d;
  --terra: #a44f36;
  --ochre: #8a5a1f;
  --wash: #e9dfcf;
  --ok: #2d5847;
  --mono: "Cascadia Mono", "Consolas", "SFMono-Regular", monospace;
  --sans: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
}
html, body, .stApp, [data-testid="stAppViewContainer"] {
  background: var(--paper);
  color: var(--ink);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stAppDeployButton"], [data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stToolbarActions"] { display: none !important; }
#MainMenu, footer { visibility: hidden; }
.block-container { max-width: 1540px; padding: 1rem 1.6rem 2.5rem; }
* { box-sizing: border-box; }
::selection { background: var(--forest); color: var(--paper); }
* { scrollbar-width: thin; scrollbar-color: var(--line-strong) transparent; }
::-webkit-scrollbar { width: 9px; height: 9px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--line-strong); border: 2px solid var(--paper); border-radius: 6px; }
:focus-visible { outline: 2px solid var(--forest); outline-offset: 2px; }
h1, h2, h3, p, li, label, .stMarkdown { font-family: var(--sans); }
h1, h2, h3 { letter-spacing: -0.02em; }
.mono, code { font-family: var(--mono); font-variant-numeric: tabular-nums; }
.topbar { display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: 0.3rem 0 0.9rem; border-bottom: 1px solid var(--line); }
.brand { display: flex; align-items: center; gap: 0.8rem; }
.brand-mark { display: grid; place-items: center; width: 2.35rem; height: 2.35rem; background: var(--forest); color: var(--paper); font: 600 0.7rem/1 var(--mono); letter-spacing: 0.08em; }
.brand h1 { margin: 0; font-size: 1.6rem; line-height: 1.04; font-weight: 650; color: var(--ink); }
.brand p { margin: 0.2rem 0 0; color: var(--muted); font-size: 0.76rem; }
.top-meta { display: flex; align-items: center; gap: 0.55rem; color: var(--muted); font-size: 0.7rem; letter-spacing: 0.06em; }
.sep { width: 1px; height: 1rem; background: var(--line); }
.mode { padding: 0.2rem 0.45rem; border: 1px solid var(--line); }
.mode-real { color: var(--forest); border-color: rgba(45,88,71,0.4); }
.mode-fake { color: var(--ochre); border-color: rgba(138,90,31,0.45); background: #f1e4cf; }
.dot { width: 0.45rem; height: 0.45rem; border-radius: 50%; background: var(--terra); display: inline-block; }
.dot.ok { background: var(--ok); }
.panel { border: 1px solid var(--line); background: var(--panel); margin-bottom: 0.8rem; }
.panel-head { display: flex; align-items: baseline; justify-content: space-between; gap: 0.6rem; padding: 0.6rem 0.8rem; border-bottom: 1px solid var(--line); background: var(--panel-2); }
.panel-head h2 { margin: 0; color: var(--forest); font: 600 0.66rem/1.3 var(--mono); letter-spacing: 0.1em; text-transform: uppercase; }
.panel-meta { color: var(--dim); font: 0.64rem/1.3 var(--mono); text-align: right; }
.panel-body { padding: 0.8rem; }
.panel-title { margin: 0 0 0.15rem; color: var(--forest); font: 600 0.68rem/1.3 var(--mono); letter-spacing: 0.1em; text-transform: uppercase; }
.panel-copy { margin: 0 0 0.8rem; color: var(--muted); font-size: 0.74rem; line-height: 1.5; }
.minor { color: var(--dim); font-size: 0.7rem; line-height: 1.55; margin: 0.5rem 0 0; }
.sec-label { margin: 0.75rem 0 0.35rem; color: var(--dim); font: 600 0.58rem/1.3 var(--mono); letter-spacing: 0.1em; }
.chips { display: flex; flex-wrap: wrap; gap: 0.28rem; }
.chip { display: inline-flex; align-items: center; max-width: 100%; padding: 0.14rem 0.38rem; border: 1px solid var(--line); color: var(--muted); font: 0.61rem/1.35 var(--mono); overflow-wrap: anywhere; }
.package-head { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 1rem; padding-bottom: 0.7rem; border-bottom: 1px solid var(--line); }
.pkg-id { color: var(--terra); font-size: 0.72rem; }
.package-head h2 { margin: 0.2rem 0 0; color: var(--ink); font-size: 1.55rem; line-height: 1.15; font-weight: 650; }
.pkg-region { margin: 0.2rem 0 0; color: var(--muted); font-size: 0.76rem; }
.pkg-price { text-align: right; align-self: start; }
.pkg-price span { display: block; color: var(--dim); font: 600 0.58rem/1.3 var(--mono); letter-spacing: 0.08em; }
.pkg-price b { display: block; margin-top: 0.2rem; color: var(--forest); font: 650 1.45rem/1.1 var(--mono); }
.pkg-price small { color: var(--dim); font: 0.58rem/1.3 var(--mono); }
.pkg-tags { margin-top: 0.6rem; }
.pkg-summary { margin: 0.6rem 0 0; color: var(--muted); font-size: 0.8rem; line-height: 1.6; }
.season { margin-top: 0.5rem; color: var(--dim); font-size: 0.68rem; }
.season span { color: var(--forest); font: 600 0.58rem/1.3 var(--mono); letter-spacing: 0.06em; }
.route { margin: 0.75rem 0 0; padding: 0.5rem 0.6rem; border: 1px solid var(--line); background: var(--wash); }
.route-label { color: var(--muted); font: 600 0.58rem/1.3 var(--mono); letter-spacing: 0.08em; }
.route-line { display: flex; align-items: center; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.3rem; }
.route-old { color: var(--dim); text-decoration: line-through; font-size: 0.8rem; }
.route-new { color: var(--forest); font-size: 0.9rem; font-weight: 600; }
.route-arrow { color: var(--terra); font-size: 0.95rem; }
.route-tag { padding: 0.1rem 0.32rem; border: 1px solid rgba(164,79,54,0.4); color: var(--terra); font: 600 0.56rem/1.3 var(--mono); letter-spacing: 0.06em; }
.route-tag-ok { border-color: rgba(45,88,71,0.4); color: var(--forest); }
.compare { margin-top: 0.75rem; border: 1px solid var(--line-strong); background: var(--panel); }
.compare-head { display: flex; justify-content: space-between; gap: 0.5rem; padding: 0.45rem 0.6rem; border-bottom: 1px solid var(--line); color: var(--muted); font: 600 0.58rem/1.3 var(--mono); letter-spacing: 0.08em; }
.compare-tag { color: var(--terra); }
.compare-grid { display: grid; grid-template-columns: 1fr 1fr; }
.compare-col { min-width: 0; padding: 0.55rem 0.6rem; }
.compare-col + .compare-col { border-left: 1px solid var(--line); }
.compare-col h4 { margin: 0 0 0.45rem; color: var(--muted); font: 600 0.58rem/1.3 var(--mono); letter-spacing: 0.08em; }
.compare-row { display: grid; grid-template-columns: 6.2rem minmax(0, 1fr); gap: 0.4rem; padding: 0.24rem 0; border-top: 1px dashed var(--line); font-size: 0.73rem; line-height: 1.35; }
.compare-row:first-of-type { border-top: 0; }
.compare-row span:first-child { color: var(--dim); }
.compare-old .compare-row span:last-child { color: #8b4f45; text-decoration: line-through; overflow-wrap: anywhere; }
.compare-new .compare-row span:last-child { color: var(--ink); font-weight: 600; overflow-wrap: anywhere; }
.voucher { margin-top: 1rem; border: 1px solid var(--forest); background: var(--panel); padding: 0.8rem 0.9rem; }
.voucher-head { display: flex; justify-content: space-between; gap: 0.6rem; align-items: baseline; color: var(--forest); font: 600 0.62rem/1.3 var(--mono); letter-spacing: 0.08em; }
.voucher h3 { margin: 0.35rem 0 0.4rem; font-family: Fraunces, Georgia, serif; font-size: 1.1rem; font-weight: 500; color: var(--ink); }
.voucher p { margin: 0.15rem 0; color: var(--muted); font-size: 0.73rem; line-height: 1.5; }
.voucher code { font-family: var(--mono); color: var(--ink); }
.itinerary { border-top: 1px solid var(--line); }
.day { display: grid; grid-template-columns: 2.3rem minmax(0, 1fr); gap: 0.55rem; padding: 0.5rem 0; border-bottom: 1px dashed rgba(185,170,148,0.6); }
.day:last-child { border-bottom: 0; }
.day-num { color: var(--terra); font: 600 0.68rem/1.45 var(--mono); }
.day-body p { margin: 0; color: var(--ink); font-size: 0.76rem; line-height: 1.5; }
.day-body small { display: block; margin-top: 0.12rem; color: var(--dim); font-size: 0.66rem; }
.conflict { margin-top: 0.75rem; padding: 0.55rem 0.6rem; border: 1px solid #d8b7a9; background: #f4e3db; }
.conflict-head { color: var(--terra); font: 600 0.58rem/1.3 var(--mono); letter-spacing: 0.08em; }
.conflict p { margin: 0.3rem 0 0; color: var(--muted); font-size: 0.72rem; line-height: 1.5; }
.ok-line { display: flex; align-items: baseline; gap: 0.4rem; margin-top: 0.75rem; color: var(--forest); font-size: 0.72rem; line-height: 1.5; }
.outside { padding: 0.75rem; border: 1px solid var(--line); background: var(--wash); }
.outside-label { color: var(--terra); font: 600 0.6rem/1.3 var(--mono); letter-spacing: 0.08em; }
.outside p { margin: 0.35rem 0 0; color: var(--muted); font-size: 0.78rem; line-height: 1.55; }
.memory-row { display: grid; grid-template-columns: 2rem minmax(0, 1fr); gap: 0.5rem; padding: 0.45rem 0; border-bottom: 1px dashed rgba(185,170,148,0.6); }
.memory-row:last-child { border-bottom: 0; }
.memory-index { color: var(--terra); font: 0.64rem/1.5 var(--mono); }
.memory-body p { margin: 0; color: var(--ink); font-size: 0.72rem; line-height: 1.45; }
.memory-body small { display: block; margin-top: 0.1rem; color: var(--dim); font-size: 0.64rem; }
.kv { display: grid; grid-template-columns: 6.2rem minmax(0, 1fr); gap: 0.45rem; padding: 0.35rem 0; border-bottom: 1px dashed rgba(185,170,148,0.6); color: var(--muted); font-size: 0.7rem; }
.kv span { color: var(--dim); font: 600 0.6rem/1.45 var(--mono); text-transform: uppercase; }
.kv b { font-weight: 500; }
.trace { max-height: 15rem; overflow: auto; border-top: 1px solid var(--line); }
.fase-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 0.35rem; padding: 0.28rem 0; border-bottom: 1px dashed rgba(185,170,148,0.55); font: 0.6rem/1.4 var(--mono); }
.fase-bar { grid-column: 1 / -1; height: 3px; background: var(--forest); border-radius: 2px; }
.trace-row { display: grid; grid-template-columns: 1.7rem 6.8rem minmax(0, 1fr); gap: 0.35rem; padding: 0.28rem 0; border-bottom: 1px dashed rgba(185,170,148,0.55); font: 0.6rem/1.4 var(--mono); }
.trace-step { color: var(--dim); }
.trace-type { color: var(--forest); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.trace-detail { color: var(--muted); overflow-wrap: anywhere; }
.empty { padding: 1rem 0.7rem; border: 1px dashed var(--line); text-align: center; }
.empty-title { margin: 0 0 0.25rem; color: var(--muted); font-size: 0.76rem; font-weight: 600; }
.empty p:last-child { margin: 0; color: var(--dim); font-size: 0.68rem; line-height: 1.5; }
.hint { margin: 0.1rem 0 0.7rem; color: var(--dim); font-size: 0.68rem; }
.footer { margin-top: 0.8rem; padding-top: 0.6rem; border-top: 1px solid var(--line); color: var(--dim); font-size: 0.64rem; line-height: 1.5; }
.stButton > button { min-height: 2.35rem; border-radius: 2px; border: 1px solid var(--line-strong); background: var(--panel); color: var(--ink); font: 600 0.74rem/1.2 var(--sans); transition: background 160ms ease, border-color 160ms ease, color 160ms ease; }
.stButton > button:hover { border-color: var(--forest); color: var(--forest); background: var(--panel-2); }
.stButton > button[kind="primary"] { background: var(--forest); border-color: var(--forest); color: var(--paper); }
.stButton > button[kind="primary"]:hover { background: var(--forest-2); border-color: var(--forest-2); color: var(--paper); }
.stButton > button:disabled { opacity: 0.38; }
.stButton > button:focus-visible { outline: 2px solid var(--forest); outline-offset: 2px; }
label, .stTextInput label, .stTextArea label, .stToggle label { color: var(--muted) !important; font: 600 0.6rem/1.4 var(--mono) !important; letter-spacing: 0.07em; text-transform: uppercase; }
div[data-baseweb="input"], div[data-baseweb="textarea"] { background: #fffdf8 !important; border: 1px solid var(--line) !important; border-radius: 1px !important; }
div[data-baseweb="input"]:focus-within, div[data-baseweb="textarea"]:focus-within { border-color: var(--forest) !important; }
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea { background: transparent !important; color: var(--ink) !important; caret-color: var(--forest); }
div[data-baseweb="textarea"] textarea { font-size: 0.78rem; line-height: 1.5; }
[data-testid="stVerticalBlockBorderWrapper"] { background: var(--panel) !important; border: 1px solid var(--line) !important; border-radius: 2px !important; padding: 0.9rem 1rem !important; }
[data-testid="stVerticalBlockBorderWrapper"] .stMarkdown p { color: var(--muted); font-size: 0.8rem; line-height: 1.65; }
[data-testid="stVerticalBlockBorderWrapper"] .stMarkdown h3 { color: var(--ink); font-size: 0.95rem; }
[data-testid="stSpinner"] { color: var(--muted); }
[data-testid="stAlert"] { border-radius: 2px; }
@media (max-width: 900px) {
  .block-container { padding: 0.8rem 0.9rem 2rem; }
  .topbar { align-items: flex-start; flex-direction: column; }
  .package-head { grid-template-columns: 1fr; }
  .pkg-price { text-align: left; }
  .trace-row { grid-template-columns: 1.7rem 5.8rem minmax(0, 1fr); }
}
@media (max-width: 560px) {
  .package-head h2 { font-size: 1.3rem; }
  .route-line { align-items: flex-start; }
}

/* Los controles de demostración no forman parte del recorrido principal. */
section[data-testid="stSidebar"] { background: #EDE8DE; border-right: 1px solid #D8D0C2; }
section[data-testid="stSidebar"] .side-brand { font-family: Fraunces, Georgia, serif; font-size: 1.45rem; color: var(--ink); margin: 0 0 .2rem; }
section[data-testid="stSidebar"] .side-note { font-size: .78rem; color: #5C5348; margin: 0 0 1.2rem; }
div[data-testid="stDialog"] {
  left: auto !important; right: 0 !important; top: 0 !important; bottom: 0 !important;
  width: min(540px, 94vw) !important; max-width: none !important; height: 100vh !important;
  margin: 0 !important; border-radius: 0 !important; padding: 1.6rem 1.5rem !important;
  animation: drawerIn 280ms cubic-bezier(.2,.8,.2,1) both !important;
}
@keyframes drawerIn { from { transform: translateX(24px); opacity: .4; } to { transform: none; opacity: 1; } }
@media (prefers-reduced-motion: reduce) {
  div[data-testid="stDialog"] { animation: none !important; }
}
@media (max-width: 700px) {
  .compare-grid { grid-template-columns: 1fr; }
  .compare-col + .compare-col { border-left: 0; border-top: 1px solid var(--line); }
}
"""

st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

for clave, valor in CASO_BALLENAS.items():
    st.session_state.setdefault(clave, valor)
st.session_state.setdefault(
    "caso_activo",
    {
        "clave": "ballenas",
        "etiqueta": "Ballenas · Corcovado",
        "consulta": CASO_BALLENAS["consulta"],
    },
)

header_slot = st.empty()

resultado = st.session_state.get("resultado")
consulta_resultado = st.session_state.get("consulta_resultado")
trace = st.session_state.get("trace", [])
reserva = st.session_state.get("reserva")

CASOS_UI = [
    ("ballenas", "Ballenas · Corcovado", CASO_BALLENAS, "Observación de fauna en Los Lagos."),
    ("kayak", "Kayak · Chiloé", CASO_KAYAK, "Kayak suave para principiantes."),
    ("alerce", "Alerce · Pto. Montt", CASO_ALERCE, "Sendero en precaución y comprobación del pronóstico."),
    ("torres", "Torres · Base Torres", CASO_TORRES, "Sendero cerrado: muestra por qué cambia la propuesta."),
    ("vina", "Viña · Fuera de cobertura", CASO_VINA, "Ejemplo de un destino fuera de la zona del catálogo."),
]

publica = es_publica()
fake = False if publica else None
sesion = id_sesion_navegador(st.session_state) if publica else None
ver_metricas = comparar_clima = consultar_sin_verificar = False

with st.sidebar:
    st.markdown('<p class="side-brand">Mesa de Viaje</p>', unsafe_allow_html=True)
    st.markdown('<p class="side-note">Agencia boutique · sur de Chile</p>', unsafe_allow_html=True)
    with st.expander("Casos de demostración"):
        for clave_caso, etiqueta, caso, ayuda in CASOS_UI:
            st.button(
                etiqueta,
                key=f"caso_{clave_caso}",
                help=ayuda,
                use_container_width=True,
                on_click=_cambiar_caso,
                args=(caso, clave_caso, etiqueta),
            )
    if not publica:
        with st.expander("Herramientas de evaluación"):
            contexto_actual = ((resultado or {}).get("origen"),)
            sesion = st.text_input("Sesión", key="sesion", on_change=invalidar_preparacion, args=contexto_actual)
            fake = st.toggle(
                "Modo determinista",
                value=not publica,
                key="fake",
                help="No llama a Groq ni consulta clima real. Desactívalo solo para una prueba controlada.",
                on_change=invalidar_preparacion,
                args=contexto_actual,
            )
            ver_metricas = st.button("Ver métricas y trazas", use_container_width=True)
            comparar_clima = st.button("Consultar pronóstico regional", use_container_width=True)
            consultar_sin_verificar = st.button("Consultar sin preparar itinerario", use_container_width=True)
            st.caption(f"RAG · {N_PAQUETES} paquetes · ChromaDB · LangGraph")
if publica:
    comparar_clima = st.button("Consultar pronóstico regional", use_container_width=True)

header_slot.markdown(_header_html(resultado, fake), unsafe_allow_html=True)
_panel_conflicto(
    resultado,
    (resultado or {}).get("contexto_preparacion", {}).get("consulta", ""),
    st.session_state.get("fecha", ""), st.session_state.get("cliente", "") or "", sesion, fake,
)

listo = bool(resultado and resultado.get("paquete_id") and resultado.get("fecha"))
retomar_chat = bool(st.session_state.get("chat_revision") or st.session_state.get("chat_alternativa_pendiente"))
st.subheader("Tu itinerario" if listo else "Planifica tu viaje")
if not listo and not retomar_chat:
    st.caption("Describe el paseo y elige una fecha. Revisaremos el catálogo, el sendero, el guía y el pronóstico.")
    st.caption("Si quieres probar otro ejemplo, reabre el panel lateral y elige un caso de demostración.")
with st.expander("Cambiar el pedido o la fecha") if listo or retomar_chat else nullcontext():
    consulta = st.text_area(
        "¿Qué paseo buscas?", key="consulta", height=85,
        on_change=invalidar_preparacion, args=("caso",),
    )
    fecha = st.text_input(
        "Fecha de inicio (AAAA-MM-DD)", key="fecha",
        on_change=invalidar_preparacion, args=("caso",),
    )
    if not (consulta.strip() and fecha.strip()):
        st.caption("Completa el paseo y la fecha para verificar las condiciones.")
    cliente = st.session_state.get("cliente", "")
    _panel_fechas(consulta, fecha, cliente, sesion, fake)
    if st.button(
        "Verificar condiciones",
        type="secondary" if listo or retomar_chat else "primary",
        disabled=not (consulta.strip() and fecha.strip()),
    ) and _ejecutar(consulta, fecha, cliente, sesion, fake):
        for clave_chat in ("chat_revision", "chat_alternativa_pendiente"):
            st.session_state.pop(clave_chat, None)
        st.session_state["drawer"] = None
        st.rerun()

if listo and not reserva:
    st.caption("Revisa los detalles del itinerario antes de registrar una solicitud. No confirma cupos.")
    if st.button("Revisar solicitud", type="primary"):
        st.session_state["drawer"] = "reservar"
        st.rerun()
if not publica and (resultado or consulta_resultado):
    if st.button("Ver fuentes y comprobaciones"):
        st.session_state["drawer"] = "lectura"
        st.rerun()
if st.button("Retomar opciones del chat" if retomar_chat else "Pedir ayuda para elegir",
             type="primary" if retomar_chat and not listo else "secondary"):
    st.session_state["drawer"] = "chat"
    st.rerun()

if ver_metricas:
    st.session_state["drawer"] = "pulso"
    st.rerun()
if comparar_clima:
    st.session_state["drawer"] = "tormenta"
    st.rerun()
if consultar_sin_verificar and _consultar(consulta, fecha, cliente, sesion, fake):
    st.session_state["drawer"] = "lectura"
    st.rerun()

if resultado and resultado.get("paquete_id"):
    if resultado.get("fecha"):
        st.caption(f'Inicio del itinerario: {resultado["fecha"]}')
    st.markdown(_paquete_html(resultado), unsafe_allow_html=True)
    puntos = _puntos_paquete(resultado["paquete_id"])
    with st.expander("Mapa aproximado del itinerario", expanded=True):
        if puntos:
            st.map(pd.DataFrame([{"lat": p["lat"], "lon": p["lon"]} for p in puntos]), height=350)
            st.caption("Ubicaciones de referencia, no una ruta de navegación ni puntos de encuentro confirmados.")
            st.caption(" · ".join(f'D{p["dia"]}: {p["lugar"]}' for p in puntos))
            itinerario = (_cargar_paquete(resultado["paquete_id"]) or {}).get("itinerario", [])
            if len(puntos) < len(itinerario):
                st.caption("Algunas etapas no tienen coordenadas de referencia y no se representan en el mapa.")
        else:
            st.info("No hay coordenadas verificadas para representar este paquete. Consulte las etapas del itinerario.")
    if reserva:
        r = reserva["reserva"]
        st.markdown(
            '<div class="ok-line"><span class="dot ok"></span>'
            f'Solicitud registrada: <b class="mono">{_e(r.get("paquete_id"))}</b> · '
            f'{_e(r.get("fecha"))} · {_e(r.get("cliente"))}</div>',
            unsafe_allow_html=True,
        )
        st.caption(f"Archivo: {Path(reserva['ruta']).name}")
        correo_salida = reserva.get("correo")
        if correo_salida:
            if correo_salida.get("ok"):
                st.success(f"Confirmación enviada · {correo_salida['detalle']}")
            else:
                st.warning(f"Solicitud registrada, pero el correo no partió: {correo_salida['detalle']}")
        voucher = _voucher_texto(resultado, reserva)
        paquete_reserva = _cargar_paquete(r.get("paquete_id")) or {}
        guia_reserva = GUIAS.get(paquete_reserva.get("guia_asignado"), {})
        st.markdown(
            '<div class="voucher">'
            '<div class="voucher-head"><span>COMPROBANTE DE SOLICITUD</span>'
            f'<code>{_e(Path(reserva["ruta"]).stem)}</code></div>'
            f'<h3>{_e(r.get("paquete_nombre") or r.get("paquete_id"))}</h3>'
            f'<p><b>{_e(r.get("cliente"))}</b> · {_e(r.get("fecha"))} · '
            f'{_e(paquete_reserva.get("region") or r.get("region"))}</p>'
            f'<p>Guía {_e(guia_reserva.get("nombre") or paquete_reserva.get("guia_asignado") or "—")} · '
            f'{_e(_clp(paquete_reserva.get("precio_clp")))}</p></div>',
            unsafe_allow_html=True,
        )
        st.download_button(
            "Descargar comprobante (.txt)",
            data=voucher,
            file_name=f"voucher-{Path(reserva['ruta']).stem}.txt",
            mime="text/plain",
        )
elif resultado:
    st.markdown(_paquete_html(resultado), unsafe_allow_html=True)
    st.markdown(resultado.get("texto", "No se pudo obtener una propuesta viable."))

@st.dialog("Fuentes y comprobaciones")
def _dialog_lectura(consulta_resultado, resultado):
        if consulta_resultado:
            if consulta_resultado.get("fuera_de_dominio"):
                st.warning(consulta_resultado["texto"])
            else:
                st.markdown(consulta_resultado["texto"])
                if consulta_resultado.get("fuentes"):
                    st.caption("Fuentes: " + ", ".join(consulta_resultado["fuentes"]))
            st.caption(f"Modelo: {consulta_resultado.get('modelo', '—')}")
        if resultado:
            st.markdown(resultado.get("texto", "Sin respuesta."))
            st.caption(f"Modelo: {resultado.get('modelo', '—')}")
        elif not consulta_resultado:
            st.markdown(
                _empty(
                    "La explicación aparece con la propuesta",
                    "El agente cita cada decisión y muestra el conflicto que la motivó.",
                ),
                unsafe_allow_html=True,
            )
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


@st.dialog("Métricas y trazas")
def _dialog_pulso(resultado, trace, sesion):
        st.markdown(_dashboard_html(resultado, trace), unsafe_allow_html=True)
        st.markdown(_memoria_html(sesion), unsafe_allow_html=True)
        st.markdown(_trace_html(resultado, trace), unsafe_allow_html=True)
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


@st.dialog("Revisar solicitud")
def _dialog_reservar(resultado, fecha, cliente, fake, sesion=None):
        fecha_preparada = (resultado or {}).get("fecha") or fecha
        origen = (resultado or {}).get("origen", "caso")
        contexto = (resultado or {}).get("contexto_preparacion") or {}
        if origen == "chat" and contexto:
            # En el chat el borrador puede ser más antiguo que la propuesta ya
            # verificada; la firma guardada al preparar es la fuente de verdad.
            consulta_actual = contexto.get("consulta", "")
            paquete_actual_id = contexto.get("seleccion") or resultado.get("paquete_id")
            fecha_contexto = contexto.get("fecha") or fecha_preparada
        elif origen == "chat":
            borrador = st.session_state.get("chat_borrador") or {}
            paquete_actual = _cargar_paquete(borrador.get("paquete_id")) or {}
            consulta_actual = paquete_actual.get("nombre", "")
            paquete_actual_id = borrador.get("paquete_id") or (resultado or {}).get("paquete_id")
            fecha_contexto = borrador.get("fecha") or fecha_preparada
        else:
            consulta_actual = st.session_state.get("consulta", "")
            paquete_actual_id = (resultado or {}).get("paquete_id")
            fecha_contexto = fecha
        actual = dict(
            origen=origen, sesion_id=sesion, modo_ejecucion="falso" if fake else "groq",
            consulta=consulta_actual, paquete_id=paquete_actual_id,
            fecha_contexto=fecha_contexto,
            destinatario=(resultado or {}).get("destinatario") or (cliente or "").strip() or "sin-nombre",
        )
        if ((st.session_state.get("reserva") or {}).get("reserva") or {}).get("cliente") not in (None, cliente):
            st.session_state.pop("reserva", None)
        if not (resultado and resultado.get("paquete_id")):
            st.warning("Verifica las condiciones antes de registrar una solicitud.")
        else:
            paquete_previa = _cargar_paquete(resultado["paquete_id"]) or {}
            st.markdown(f'**{paquete_previa.get("nombre") or resultado["paquete_id"]}**')
            st.caption(f"Inicio: {fecha_preparada}. La solicitud queda pendiente y no confirma cupos.")
            cliente = st.text_input("Nombre para la solicitud (opcional)", value=cliente)
            if st.session_state.get("reserva_error"):
                st.error(st.session_state["reserva_error"])
            correo = st.text_input(
                "Correo para el aviso (opcional)",
                key="correo_cliente",
                placeholder="nombre@ejemplo.cl",
                help="Si lo dejas en blanco, solo se guarda la solicitud.",
            )
            firma_previa = (
                resultado.get("paquete_id"), fecha_preparada,
                (cliente or "").strip().casefold(),
                (correo or "").strip().casefold(), "falso" if fake else "groq",
                (resultado or {}).get("trace_id", ""),
            )
            previa = st.session_state.get("correo_previsualizado") or {}
            correo_pendiente = bool(correo.strip() and previa.get("firma") != firma_previa)
            if correo_pendiente and st.button("Vista previa del correo", type="primary", use_container_width=True):
                from agent.corresponsal import redactar_correo

                reserva_previa = {
                    "paquete_id": resultado["paquete_id"],
                    "fecha": fecha_preparada,
                    "cliente": "",
                    "guia_asignado": paquete_previa.get("guia_asignado", ""),
                    "region": paquete_previa.get("region", ""),
                }
                llm_previa = ClienteFalso() if fake else ClienteLangChain(usar_modelo_rapido=True)
                borrador_previa = redactar_correo(reserva_previa, llm_previa)
                previa = st.session_state["correo_previsualizado"] = {
                    "firma": firma_previa,
                    "asunto": borrador_previa["asunto"],
                    "cuerpo": borrador_previa["cuerpo"],
                    "destino": (correo or "").strip(),
                }
                st.rerun()
            if correo.strip() and previa.get("firma") == firma_previa:
                st.caption("Asunto: " + previa["asunto"])
                st.caption("Modo determinista: no se enviará correo." if fake else
                           "Al registrar la solicitud se intentará enviar este correo.")
                st.code(previa["cuerpo"], language="text")
            if not correo_pendiente:
                etiqueta = "Registrar y enviar correo" if correo.strip() and not fake else "Registrar solicitud"
                if st.button(etiqueta, type="primary", use_container_width=True):
                    kwargs = actual if resultado.get("contexto_preparacion") else {}
                    _reservar(resultado, fecha_preparada, cliente, correo, fake, **kwargs)
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


@st.dialog("Ayuda para elegir un paseo")
def _dialog_chat(fecha, cliente, sesion, fake):
        from datetime import date

        import re

        from tools.alternativas_chat import (
            buscar_opciones, extraer_fecha, fechas_flexibles, pide_fechas,
        )

        historial = list(st.session_state.get("chat_historial", []))
        revision_actual = st.session_state.get("chat_revision")
        if not historial:
            st.caption(
                "Escriba qué tipo de paseo busca (kayak, trekking, ciclismo o fauna) "
                "y las fechas, si ya las tiene. Si todavía no lo tiene claro, "
                "puedo ayudarle a elegir."
            )
        for quien, texto in historial[-10:]:
            st.markdown(f"**{quien}:** {texto}")
        numero = st.session_state.get("chat_numero", 0)

        def revisar(pid, inicio, nombre, desde_alternativa=False, consentido=False):
            if not _ejecutar(nombre, inicio, cliente, sesion, fake, paquete_id_elegido=pid):
                return
            preparado = st.session_state["resultado"]
            if desde_alternativa and not consentido:
                original_pid = (revision_actual or {}).get("datos", {}).get("paquete_id")
                catalogo = {
                    pid_aux["id"]: pid_aux
                    for pid_aux in (_cargar_paquete(original_pid), _cargar_paquete(pid))
                    if pid_aux
                }
                if _requiere_aceptacion(original_pid, pid, catalogo):
                    st.session_state["chat_alternativa_pendiente"] = {
                        "paquete_id": pid, "fecha": inicio, "nombre": nombre,
                    }
                    st.session_state["chat_numero"] = numero + 1
                    st.rerun()
                    return
            if preparado.get("conflicto") or not preparado.get("paquete_id"):
                st.session_state["chat_revision"] = {
                    "datos": {"paquete_id": pid, "fecha": inicio, "detalle": preparado.get("detalle", "")},
                }
                # Una sustitución sugerida por el motor no es una elección del usuario.
                preparado["paquete_id"] = None
                preparado["texto"] = "Abra el chat para revisar las opciones de este paseo."
                st.session_state.pop("chat_borrador", None)
                st.session_state.pop("chat_alternativa_pendiente", None)
            else:
                st.session_state.pop("chat_revision", None)
                st.session_state.pop("chat_alternativa_pendiente", None)
                st.session_state["chat_borrador"] = {"paquete_id": pid, "fecha": inicio}
                if not desde_alternativa:
                    st.session_state["drawer"] = None
            st.session_state["chat_numero"] = numero + 1
            st.rerun()

        pregunta = st.text_input(
            "Tu mensaje" if not historial else "Pregunta de seguimiento",
            key=f"chat_pregunta_{numero}",
        )
        if st.button("Enviar", type="primary", use_container_width=True) and pregunta.strip():
            datos_fechas = (revision_actual or {}).get("datos") or (st.session_state.get("chat_borrador") or {})
            fecha_dicha = extraer_fecha(pregunta, hoy=date.today())
            pid_dicho = datos_fechas.get("paquete_id")
            if fecha_dicha and pid_dicho:
                if revision_actual:
                    revision_actual["accion"] = "fechas"
                revisar(pid_dicho, fecha_dicha,
                        (_cargar_paquete(pid_dicho) or {}).get("nombre", pid_dicho))
                return
            if fecha_dicha and not pid_dicho:
                respuesta_fecha = "¿Qué paseo quieres preparar para esa fecha?"
                st.session_state["chat_historial"] = (
                    historial + [("Tú", pregunta.strip()), ("Agente", respuesta_fecha)]
                )[-10:]
                st.session_state["chat_numero"] = numero + 1
                st.rerun()
            ultima_respuesta = next((t for q, t in reversed(historial) if q == "Agente"), "")
            repite_fechas = bool(re.search(r"\d{2}/\d{2}/\d{4}", ultima_respuesta)) and bool(
                re.search(r"\b(?:fechas?|cuando|agenda|que dias?)\b", pregunta.lower())
            )
            if repite_fechas:
                st.session_state["chat_historial"] = (
                    historial + [("Tú", pregunta.strip()), (
                        "Agente", "Elige una de esas fechas concretas para preparar el itinerario, "
                        "o dime un mes distinto."
                    )]
                )[-10:]
                st.session_state["chat_numero"] = numero + 1
                st.rerun()
            opciones_fechas = fechas_flexibles(
                pregunta, paquete_id=datos_fechas.get("paquete_id"), hoy=date.today()
            )
            if opciones_fechas or (pide_fechas(pregunta) and datos_fechas.get("paquete_id")):
                if revision_actual:
                    revision_actual["accion"] = "fechas"
                pid_fechas = datos_fechas.get("paquete_id")
                if not opciones_fechas:
                    fecha_referencia = datos_fechas.get("fecha") or fecha or date.today().isoformat()
                    opciones_fechas = buscar_opciones(pid_fechas, fecha_referencia)["fechas"]
                nombre_fechas = ((_cargar_paquete(pid_fechas) or {}).get("nombre", pid_fechas)
                                 if pid_fechas else "el paseo")
                if opciones_fechas:
                    texto_fechas = ", ".join(date.fromisoformat(f).strftime("%d/%m/%Y") for f in opciones_fechas)
                    respuesta_fechas = (
                        f"Para {nombre_fechas}, estas son las fechas concretas que tengo registradas "
                        f"con guía dentro de temporada: {texto_fechas}. Elegir una no confirma cupos ni "
                        "condiciones; al preparar el itinerario se verificarán."
                    )
                else:
                    respuesta_fechas = (
                        "No tengo fechas concretas registradas para ese paseo con guía en agenda "
                        "dentro de la temporada. Puedo buscar un paseo similar."
                    )
                st.session_state["chat_historial"] = (
                    historial + [("Tú", pregunta.strip()), ("Agente", respuesta_fechas)]
                )[-10:]
                st.session_state["chat_numero"] = numero + 1
                st.rerun()
            contexto = historial
            if revision_actual:
                datos = revision_actual["datos"]
                contexto = historial + [("Agente", (
                    f'El planificador no pudo preparar {datos["paquete_id"]} para {datos["fecha"]}. '
                    "El cliente puede elegir una combinación distinta; no confirme disponibilidad."
                ))]
            revision_a_enviar = None
            if revision_actual:
                revision_a_enviar = {
                    **revision_actual["datos"],
                    "accion": revision_actual.get("accion", "general"),
                    "conflicto": True,
                }
            respuesta = _consultar(
                pregunta.strip(), fecha, cliente, sesion, fake,
                historial=contexto, revisacion=revision_a_enviar,
            )
            if respuesta:
                anterior = st.session_state.get("chat_borrador")
                nuevo = respuesta.get("borrador")
                if revision_actual:
                    anterior = {k: revision_actual["datos"][k] for k in ("paquete_id", "fecha")}
                if anterior != nuevo and (any((anterior or {}).values()) or any((nuevo or {}).values())):
                    for clave in ("resultado", "trace", "reserva"):
                        st.session_state.pop(clave, None)
                st.session_state["chat_borrador"] = nuevo
                if not revision_actual or (nuevo and nuevo != anterior):
                    st.session_state.pop("chat_revision", None)
                historial.extend([("Tú", pregunta.strip()), ("Agente", respuesta["texto"])])
                st.session_state["chat_historial"] = historial[-10:]
                st.session_state["chat_numero"] = numero + 1
                st.rerun()
            else:
                for clave in ("chat_borrador", "resultado", "trace", "reserva"):
                    st.session_state.pop(clave, None)
        borrador = st.session_state.get("chat_borrador") or {}
        if not revision_actual and borrador.get("paquete_id") and borrador.get("fecha"):
            paquete = _cargar_paquete(borrador["paquete_id"])
            if paquete:
                st.caption(f'{paquete["nombre"]} · Inicio: {borrador["fecha"]}')
                preparado = st.session_state.get("resultado") or {}
                if preparado.get("solicitud_chat") == borrador:
                    st.success("Itinerario revisado. Puedes ver el detalle antes de registrar una solicitud.")
                    if st.button("Ver itinerario", type="primary", use_container_width=True):
                        st.session_state["drawer"] = None
                        st.rerun()
                else:
                    st.caption("Esta revisión no registra una solicitud ni confirma cupos.")
                    if st.button("Preparar este itinerario", type="primary", use_container_width=True):
                        revisar(borrador["paquete_id"], borrador["fecha"], paquete["nombre"])
        pendiente = st.session_state.get("chat_alternativa_pendiente")
        if pendiente and not revision_actual:
            st.caption(
                f'La alternativa {pendiente["nombre"]} cambia el paseo. '
                "Confirme explícitamente si desea revisarla."
            )
            if st.button("Confirmar cambio", type="primary", use_container_width=True):
                st.session_state.pop("chat_alternativa_pendiente", None)
                revisar(
                    pendiente["paquete_id"], pendiente["fecha"], pendiente["nombre"],
                    desde_alternativa=True, consentido=True,
                )
        if revision_actual:
            datos = revision_actual["datos"]
            pid, inicio = datos["paquete_id"], datos["fecha"]
            paquete = _cargar_paquete(pid) or {}
            nombre = paquete.get("nombre", pid)
            with st.container(border=True):
                st.markdown(f'**No pude preparar {nombre} para el {date.fromisoformat(inicio):%d/%m/%Y}.**')
                detalle = datos["detalle"]
                motivos = [
                    texto for clave, texto in (
                        ("guia no disponible", "El guía no tiene agenda ese día."),
                        ("fuera de temporada", "La fecha está fuera de temporada."),
                        ("sendero cerrado", "Hay un sendero cerrado."),
                        ("sendero sin estado", "No se pudo verificar un sendero."),
                        ("clima", "El clima impidió validar la propuesta."),
                    ) if clave in _sin_tildes(detalle)
                ]
                st.caption(" ".join(motivos) or "La revisión no encontró una propuesta válida para esa combinación.")
                if paquete.get("temporada"):
                    st.caption("Temporada del catálogo: " + ", ".join(paquete["temporada"]) + ".")
                acciones_rev = st.columns(2, gap="small")
                if acciones_rev[0].button("Buscar otra fecha", use_container_width=True):
                    revision_actual["accion"] = "fechas"
                if acciones_rev[1].button("Ver paquetes similares", use_container_width=True):
                    revision_actual["accion"] = "paquetes"
                accion = revision_actual.get("accion")
                if accion:
                    opciones = buscar_opciones(pid, inicio)[accion]
                    if not opciones:
                        st.info("No hay otras fechas registradas para el guía dentro de la temporada."
                                if accion == "fechas" else
                                "No encontré paseos similares con guía en agenda para ese día.")
                    else:
                        st.caption("Temporada y agenda del guía comprobadas. Aún no se confirman cupos ni condiciones.")
                    for opcion in opciones:
                        if accion == "fechas":
                            if st.button(f"Revisar el {date.fromisoformat(opcion):%d/%m/%Y}", key=f"fecha_{opcion}"):
                                revisar(pid, opcion, nombre, desde_alternativa=True)
                        else:
                            st.caption(f'{opcion["region"]} · Nivel {opcion["dificultad"]}')
                            if st.button(f'Revisar {opcion["nombre"]}', key=f'paquete_{opcion["id"]}'):
                                revisar(opcion["id"], inicio, opcion["nombre"], desde_alternativa=True)
        if st.button("Limpiar chat", use_container_width=True):
            st.session_state["chat_historial"] = []
            invalidar_preparacion("chat")
            st.session_state.pop("chat_borrador", None)
            st.session_state.pop("chat_revision", None)
            st.session_state.pop("chat_alternativa_pendiente", None)
            st.session_state["chat_numero"] = numero + 1
            st.rerun()
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


@st.dialog("Pronóstico regional")
def _dialog_tormenta(resultado, fecha, fake):
        paquete = _cargar_paquete((resultado or {}).get("paquete_id")) or {}
        region = st.text_input("Región", value=paquete.get("region", "Los Lagos"))
        fecha_clima = st.text_input("Fecha (ISO)", value=(resultado or {}).get("fecha", fecha))
        if st.button("Consultar clima", type="primary", use_container_width=True):
            proveedor = pronostico_determinista if fake else pronostico_en_cache
            pronostico = proveedor(region, fecha_clima)
            st.caption(describir_pronostico(pronostico))
            st.caption(
                f"Fuente: {pronostico.get('fuente', 'no indicada')} · consultado para {fecha_clima}. "
                "Dato regional y simulado en el modo determinista: no es un pronóstico de toda la travesía "
                "ni una garantía de seguridad."
            )
            estado = estado_climatico(pronostico)
            if estado == "conflicto":
                _, motivo = es_conflicto_climatico(pronostico)
                st.warning(f"El proveedor pronostica una condición adversa: {motivo}.")
            elif estado == "apto":
                st.success("Sin aviso de tormenta en el dato regional consultado.")
            else:
                st.warning(
                    "No hay pronóstico verificable para esa combinación: "
                    f"{pronostico.get('motivo', 'datos incompletos')}. No se puede afirmar que el clima sea seguro."
                )
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


drawer = st.session_state.get("drawer")
if drawer == "lectura":
    _dialog_lectura(consulta_resultado, resultado)
if drawer == "pulso":
    _dialog_pulso(resultado, trace, sesion)
if drawer == "reservar":
    _dialog_reservar(resultado, fecha, cliente, fake, sesion)
if drawer == "chat":
    _dialog_chat(fecha, cliente, sesion, fake)
if drawer == "tormenta":
    _dialog_tormenta(resultado, fecha, fake)

st.markdown(
    '<p class="footer">Demostración académica: el catálogo, los guías y el estado de los senderos son simulados. '
    "El pronóstico es simulado en modo determinista.</p>",
    unsafe_allow_html=True,
)
