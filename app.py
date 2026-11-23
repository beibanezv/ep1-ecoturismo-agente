"""Mesa de Viaje: interfaz Streamlit del agente de itinerarios (EP2).

La UI usa el mismo `AgentePlanificador` que el nodo `planificar` del grafo:
RAG, tools, replanificación, memoria y traza. Por defecto habla con Groq;
el interruptor "Modo determinista" usa `ClienteFalso` y queda rotulado.
"""
import html
import json
import os
import unicodedata
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent
load_dotenv(RAIZ / ".env")

from agent.llm_client import ClienteFalso, ClienteLangChain
from agent.metricas import fases_desde_trace, leer_metricas, resumen
from agent.observabilidad import init_langsmith
from agent.reasoning_loop import AgentePlanificador
from agent.seguridad import Limitador, verificar_corpus
from agent.trace import Trazador
from tools.weather import (
    describir_pronostico,
    es_conflicto_climatico,
    pronostico_determinista,
    pronostico_en_cache,
)

init_langsmith()

CHECKSUM_CORPUS = (RAIZ / "data/internal/.checksum_paquetes").read_text().strip()
if not verificar_corpus(RAIZ / "data/internal/paquetes", CHECKSUM_CORPUS):
    st.error("Corpus modificado: la demo se detiene por integridad (OWASP LLM04).")
    st.stop()
LIMITADOR = Limitador()

st.set_page_config(
    page_title="Mesa de Viaje · Itinerarios",
    layout="wide",
    initial_sidebar_state="expanded",
)

CASO_BALLENAS = {
    "consulta": "observacion de ballenas en el corcovado con guia biologo",
    "fecha": "2027-01-09",
    "cliente": "Ana",
    "sesion": "demo-ep2",
}
CASO_KAYAK = {
    "consulta": "kayak suave para principiantes en Chiloe",
    "fecha": "2026-12-08",
    "cliente": "Ana",
    "sesion": "demo-ep2",
}
CASO_ALERCE = {
    "consulta": "trekking en el parque Alerce Andino cerca de Puerto Montt",
    "fecha": "2026-11-03",
    "cliente": "Ana",
    "sesion": "demo-ep2",
}
CASO_TORRES = {
    "consulta": "trekking exigente en Torres del Paine, quiero hacer la base torres",
    "fecha": "2026-11-05",
    "cliente": "Ana",
    "sesion": "demo-ep2",
}
CASO_VINA = {
    "consulta": "kayak viña del mar diciembre",
    "fecha": "2026-12-15",
    "cliente": "Ana",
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


def _clp(valor) -> str:
    try:
        return "$" + f"{int(valor):,}".replace(",", ".")
    except Exception:
        return "—"


# Coordenadas de los lugares del catalogo (clave en minusculas sin tildes,
# se compara por substring contra el campo "lugar" de cada dia).
# Orden importa: las claves mas especificas van antes.
_COORDENADAS = [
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


def _leer_trace(ruta: str | Path, desde: int = 0) -> list[dict]:
    try:
        lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
    except Exception:
        return []
    eventos = []
    for linea in lineas[desde:]:
        try:
            eventos.append(json.loads(linea))
        except Exception:
            continue
    return eventos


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
    else:
        conflicto_html = (
            '<div class="ok-line"><span class="dot ok"></span>'
            "Sin conflictos en las fuentes consultadas para esta fecha.</div>"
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
    mediciones = leer_metricas()
    actual = mediciones[-1] if mediciones else {}
    historico = resumen(mediciones)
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
    cuerpo = (
        f'<div class="kv"><span>Latencia total</span><b class="mono">{actual.get("latencia_ms", 0):.0f} ms</b></div>'
        f'<div class="kv"><span>Memoria pico</span><b class="mono">{actual.get("memoria_pico_kb", 0):.0f} KB</b></div>'
        f'<div class="kv"><span>Error</span><b class="mono">{_e(actual.get("error") or "ninguno")}</b></div>'
        f'<div class="kv"><span>p50 / p95 ({historico.get("n", 0)} corridas)</span>'
        f'<b class="mono">{historico.get("latencia_p50_ms", 0):.0f} / {historico.get("latencia_p95_ms", 0):.0f} ms</b></div>'
        f'<div class="kv"><span>Tasa de error</span><b class="mono">{historico.get("tasa_error", 0) * 100:.0f}%</b></div>'
        '<div class="sec-label">DURACIÓN POR FASE</div>'
        + ('<div class="trace">' + filas + "</div>" if filas else '<p class="minor">Sin fases registradas.</p>')
    )
    return _panel("Observabilidad", "latencia · errores · memoria", cuerpo)


def _header_html(resultado: dict | None, fake: bool) -> str:
    estado = "PROPUESTA LISTA" if resultado else "SIN PREPARAR"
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
        '<div class="intro"><p class="intro-copy">Un pedido entra como conversación; '
        "sale como un itinerario verificable, con la memoria de la sesión y una reserva "
        "trazable.</p>"
        f'<div class="intro-meta"><span>RAG · {len(list((RAIZ / "data" / "internal" / "paquetes").glob("*.json")))} paquetes</span>'
        "<span>tools · clima / sendero / guía</span>"
        "<span>memoria · corto + largo plazo</span></div></div>"
    )


def _ejecutar(consulta: str, fecha: str, cliente: str, sesion: str, fake: bool) -> None:
    if not consulta.strip():
        st.error("Escribe un pedido antes de preparar el itinerario.")
        return
    if not LIMITADOR.permitir(f"{sesion or 'anon'}:planificar"):
        st.error("Limite de solicitudes alcanzado. Espera un minuto (OWASP LLM10).")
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
    )
    live = st.empty()
    estado = []
    try:
        with st.spinner("Recuperando paquetes, verificando senderos, clima y guía..."):
            respuesta = agente.planificar(
                consulta.strip(),
                fecha=fecha.strip() or None,
                sesion_id=sesion.strip() or None,
                on_chunk=lambda t: (estado.append(t), live.markdown("".join(estado) + "▌")),
            )
    except ValueError as exc:
        st.error(f"Revisa la fecha: {exc}")
        return
    except Exception as exc:
        st.error(f"No se pudo preparar el itinerario: {exc}")
        return
    live.empty()

    st.session_state["resultado"] = {
        "paquete_id": respuesta.paquete_id,
        "original_id": respuesta.paquete_original_id,
        "texto": respuesta.texto,
        "conflicto": respuesta.conflicto,
        "detalle": respuesta.detalle_conflicto,
        "fuentes": respuesta.fuentes_citadas,
        "replanificado": respuesta.replanificado,
        "modelo": "ClienteFalso (sin Groq)" if fake else getattr(llm, "modelo", type(llm).__name__),
        "trace": respuesta.archivo_trace,
        "modo": respuesta.modo,
    }
    st.session_state["trace"] = _leer_trace(respuesta.archivo_trace, previas)
    st.session_state["reserva"] = None
    st.session_state.pop("consulta_resultado", None)
    st.rerun()


def _consultar(consulta: str, fecha: str, cliente: str, sesion: str, fake: bool) -> None:
    if not consulta.strip():
        st.error("Escribe una consulta antes de preguntar.")
        return
    if not LIMITADOR.permitir(f"{sesion or 'anon'}:consultar"):
        st.error("Limite de solicitudes alcanzado. Espera un minuto (OWASP LLM10).")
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
    )
    live = st.empty()
    estado = []
    try:
        with st.spinner("Consultando paquetes, memoria y fuentes internas..."):
            respuesta = agente.planificar(
                consulta.strip(),
                fecha=fecha.strip() or None,
                sesion_id=sesion.strip() or None,
                modo="consulta",
                on_chunk=lambda t: (estado.append(t), live.markdown("".join(estado) + "▌")),
            )
    except ValueError as exc:
        st.error(f"Revisa la fecha: {exc}")
        return
    except Exception as exc:
        st.error(f"No se pudo responder la consulta: {exc}")
        return
    live.empty()

    st.session_state["consulta_resultado"] = {
        "texto": respuesta.texto,
        "fuera_de_dominio": respuesta.detalle_conflicto == "fuera_de_dominio",
        "fuentes": respuesta.fuentes_citadas,
        "modelo": "ClienteFalso (sin Groq)" if fake else getattr(llm, "modelo", type(llm).__name__),
        "trace": _leer_trace(respuesta.archivo_trace, previas),
    }
    st.rerun()


def _voucher_texto(resultado: dict | None, reserva: dict) -> str:
    r = reserva["reserva"]
    paquete = _cargar_paquete(r.get("paquete_id")) or {}
    guia = GUIAS.get(paquete.get("guia_asignado"), {})
    lineas = [
        "MESA DE VIAJE · VOUCHER DE RESERVA",
        f"Código: {Path(reserva['ruta']).stem}",
        f"Paquete: {r.get('paquete_id', '—')}",
        f"Nombre: {r.get('paquete_nombre', '—')}",
        f"Cliente: {r.get('cliente', '—')}",
        f"Fecha: {r.get('fecha', '—')}",
        f"Región: {paquete.get('region', '—')}",
        f"Guía: {guia.get('nombre', paquete.get('guia_asignado', '—'))}",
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


def _reservar(resultado: dict | None, fecha: str, cliente: str, correo: str, fake: bool) -> None:
    # Guard #2 (bug 1 del subagente): bloquea doble clic mientras SMTP+JSON corren
    if st.session_state.get("reservando"):
        return
    st.session_state["reservando"] = True
    if not resultado or not resultado.get("paquete_id"):
        st.error("No hay un paquete final para reservar.")
        return
    if not fecha.strip():
        st.error("La reserva necesita una fecha ISO (YYYY-MM-DD).")
        return
    from tools.correo import enviar_correo
    from tools.reserva import crear_reserva

    from agent.corresponsal import redactar_correo

    try:
        salida = crear_reserva(resultado["paquete_id"], fecha.strip(), cliente.strip() or "sin-nombre")
    except ValueError as exc:
        st.error(f"Reserva no registrada: {exc}")
        return
    salida["correo"] = None
    if correo.strip():
        llm = ClienteFalso() if fake else ClienteLangChain(usar_modelo_rapido=True)
        borrador = redactar_correo(salida["reserva"], llm)
        salida["correo"] = (
            {"ok": False, "detalle": "modo determinista: correo no enviado (sin red)"}
            if fake
            else enviar_correo(correo.strip(), borrador["asunto"], borrador["cuerpo"])
        )
    st.session_state["reserva"] = salida
    st.session_state["reservando"] = False
    st.rerun()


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
[data-testid="stToolbar"], [data-testid="stAppDeployButton"], [data-testid="stDecoration"] { display: none !important; }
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
.intro { display: flex; align-items: flex-end; justify-content: space-between; gap: 1.2rem; padding: 1rem 0 1.1rem; border-bottom: 1px solid var(--line); margin-bottom: 0.9rem; }
.intro-copy { max-width: 68ch; margin: 0; color: var(--ink); font-size: 0.94rem; line-height: 1.55; }
.intro-meta { display: flex; flex-wrap: wrap; gap: 0.35rem; justify-content: flex-end; }
.intro-meta span { padding: 0.18rem 0.4rem; border: 1px solid var(--line); color: var(--muted); font: 0.6rem/1.4 var(--mono); white-space: nowrap; }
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
  .intro { align-items: flex-start; flex-direction: column; }
  .intro-meta { justify-content: flex-start; }
  .package-head { grid-template-columns: 1fr; }
  .pkg-price { text-align: left; }
  .trace-row { grid-template-columns: 1.7rem 5.8rem minmax(0, 1fr); }
}
@media (max-width: 560px) {
  .intro-meta span { white-space: normal; }
  .package-head h2 { font-size: 1.3rem; }
  .route-line { align-items: flex-start; }
}

/* Lote 1: el detalle técnico vive en el sidebar y el trabajo ocurre en un panel lateral. */
section[data-testid="stSidebar"] { background: #EDE8DE; border-right: 1px solid #D8D0C2; }
section[data-testid="stSidebar"] .side-brand { font-family: Fraunces, Georgia, serif; font-size: 1.45rem; color: var(--ink); margin: 0 0 .2rem; }
section[data-testid="stSidebar"] .side-note { font-size: .78rem; color: #5C5348; margin: 0 0 1.2rem; }
.stage-empty { border: 1px solid #D8D0C2; padding: 3rem 2rem; background: #FBF9F4; }
.stage-empty h1 { font-family: Fraunces, Georgia, serif; font-size: clamp(1.8rem, 4vw, 2.9rem); font-weight: 500; line-height: 1.08; color: var(--ink); margin: 0 0 .8rem; }
.stage-empty p { color: #4E463D; max-width: 52ch; line-height: 1.55; }
.drawer-actions { margin: .7rem 0 1.4rem; }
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

header_slot = st.empty()

resultado = st.session_state.get("resultado")
consulta_resultado = st.session_state.get("consulta_resultado")
trace = st.session_state.get("trace", [])
reserva = st.session_state.get("reserva")
drawer = st.session_state.get("drawer")

CASOS_UI = [
    ("ballenas", "Ballenas · Corcovado", CASO_BALLENAS, "Observación de fauna en Los Lagos."),
    ("kayak", "Kayak · Chiloé", CASO_KAYAK, "Kayak suave para principiantes."),
    ("alerce", "Alerce · Pto. Montt", CASO_ALERCE, "Sendero en precaución y clima real si la fecha está en rango."),
    ("torres", "Torres · Base Torres", CASO_TORRES, "Sendero cerrado: el agente replanifica y muestra el diff."),
    ("vina", "Viña · Rechazo", CASO_VINA, "Fuera de cobertura: veto del top-1 del RAG."),
]

with st.sidebar:
    st.markdown('<p class="side-brand">Mesa de Viaje</p>', unsafe_allow_html=True)
    st.markdown('<p class="side-note">Agencia boutique · sur de Chile</p>', unsafe_allow_html=True)
    st.markdown("**Casos de demostración**")
    for clave_caso, etiqueta, caso, ayuda in CASOS_UI:
        if st.button(etiqueta, key=f"caso_{clave_caso}", help=ayuda, use_container_width=True):
            st.session_state.update(caso)
            for clave_limpia in ("resultado", "trace", "reserva", "consulta_resultado"):
                st.session_state.pop(clave_limpia, None)
            st.rerun()
    st.divider()
    fecha = st.text_input("Fecha del viaje (ISO)", key="fecha")
    cliente = st.text_input("Cliente", key="cliente")
    sesion = st.text_input("Sesión", key="sesion")
    fake = st.toggle(
        "Modo determinista",
        value=True,
        key="fake",
        help="Por defecto, sin red ni cuota. Activa Groq solo en la demo controlada.",
    )
    with st.expander("Detalle técnico"):
        st.caption("RAG · 16 paquetes · ChromaDB · LangGraph")
        st.caption("Clima Open-Meteo real cuando la fecha está en rango.")
        st.caption(f"Backend: {'determinista' if fake else 'Groq · gpt-oss-120b'}")

header_slot.markdown(_header_html(resultado, fake), unsafe_allow_html=True)

acciones = st.columns([1.35, 1, 1, 1], gap="small")
if acciones[0].button("Preparar itinerario", type="primary", use_container_width=True):
    st.session_state["drawer"] = "planificar"
    st.rerun()
if acciones[1].button("Lectura", use_container_width=True):
    st.session_state["drawer"] = "lectura"
    st.rerun()
if acciones[2].button("Pulso", use_container_width=True):
    st.session_state["drawer"] = "pulso"
    st.rerun()
if acciones[3].button(
    "Reservar",
    use_container_width=True,
    disabled=not (resultado and resultado.get("paquete_id")),
):
    st.session_state["drawer"] = "reservar"
    st.rerun()

acciones_extra = st.columns([1, 1], gap="small")
if acciones_extra[0].button("Chat", use_container_width=True):
    st.session_state["drawer"] = "chat"
    st.rerun()
if acciones_extra[1].button("Tormenta?", use_container_width=True):
    st.session_state["drawer"] = "tormenta"
    st.rerun()

if resultado and resultado.get("paquete_id"):
    st.markdown(_paquete_html(resultado), unsafe_allow_html=True)
    puntos = _puntos_paquete(resultado["paquete_id"])
    if puntos:
        with st.expander("Ubicaciones del itinerario"):
            st.map(pd.DataFrame([{"lat": p["lat"], "lon": p["lon"]} for p in puntos]))
            st.caption(" · ".join(f'D{p["dia"]}: {p["lugar"]}' for p in puntos))
    if reserva:
        r = reserva["reserva"]
        st.markdown(
            '<div class="ok-line"><span class="dot ok"></span>'
            f'Reserva registrada: <b class="mono">{_e(r.get("paquete_id"))}</b> · '
            f'{_e(r.get("fecha"))} · {_e(r.get("cliente"))}</div>',
            unsafe_allow_html=True,
        )
        st.caption(f"Archivo: {Path(reserva['ruta']).name}")
        correo_salida = reserva.get("correo")
        if correo_salida:
            if correo_salida.get("ok"):
                st.success(f"Confirmación enviada · {correo_salida['detalle']}")
            else:
                st.warning(f"Reserva registrada, pero el correo no partió: {correo_salida['detalle']}")
        voucher = _voucher_texto(resultado, reserva)
        paquete_reserva = _cargar_paquete(r.get("paquete_id")) or {}
        guia_reserva = GUIAS.get(paquete_reserva.get("guia_asignado"), {})
        st.markdown(
            '<div class="voucher">'
            '<div class="voucher-head"><span>VOUCHER DE RESERVA</span>'
            f'<code>{_e(Path(reserva["ruta"]).stem)}</code></div>'
            f'<h3>{_e(r.get("paquete_nombre") or r.get("paquete_id"))}</h3>'
            f'<p><b>{_e(r.get("cliente"))}</b> · {_e(r.get("fecha"))} · '
            f'{_e(paquete_reserva.get("region") or r.get("region"))}</p>'
            f'<p>Guía {_e(guia_reserva.get("nombre") or paquete_reserva.get("guia_asignado") or "—")} · '
            f'{_e(_clp(paquete_reserva.get("precio_clp")))}</p></div>',
            unsafe_allow_html=True,
        )
        st.download_button(
            "Descargar voucher (.txt)",
            data=voucher,
            file_name=f"voucher-{Path(reserva['ruta']).stem}.txt",
            mime="text/plain",
        )
else:
    st.markdown(
        '<div class="stage-empty"><h1>Una ruta que se puede defender.</h1>'
        "<p>Elegí un caso a la izquierda y prepará un itinerario. Cada recomendación llega con "
        "sus fuentes, el conflicto que la motivó y la alternativa validada.</p></div>",
        unsafe_allow_html=True,
    )

@st.dialog("Planificar")
def _dialog_planificar(fecha, cliente, sesion, fake):
        consulta = st.text_area(
            "Pedido del cliente",
            value=st.session_state.get("consulta", ""),
            height=120,
        )
        if st.button("Preparar itinerario", type="primary", use_container_width=True):
            st.session_state["drawer"] = None
            _ejecutar(consulta, fecha, cliente, sesion, fake)
        if st.button(
            "Consultar",
            use_container_width=True,
            help="Responde una duda con RAG y memoria. No arma itinerario ni reserva.",
        ):
            st.session_state["drawer"] = None
            _consultar(consulta, fecha, cliente, sesion, fake)
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()

@st.dialog("Lectura del agente")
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
        else:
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


@st.dialog("Pulso")
def _dialog_pulso(resultado, trace, sesion):
        st.markdown(_dashboard_html(resultado, trace), unsafe_allow_html=True)
        st.markdown(_memoria_html(sesion), unsafe_allow_html=True)
        st.markdown(_trace_html(resultado, trace), unsafe_allow_html=True)
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


@st.dialog("Reservar")
def _dialog_reservar(resultado, fecha, cliente, fake):
        if not (resultado and resultado.get("paquete_id")):
            st.warning("Prepará un itinerario antes de registrar una reserva.")
        else:
            st.caption(
                f'{resultado["paquete_id"]} · {fecha} · {cliente}'
            )
            st.text_input(
                "Correo del cliente",
                key="correo_cliente",
                placeholder="<EMAIL>",
                help="Si lo completás, el Corresponsal redacta la confirmación.",
            )
            if st.button("Registrar reserva", type="primary", use_container_width=True):
                st.session_state["drawer"] = None
                _reservar(resultado, fecha, cliente, st.session_state.get("correo_cliente", ""), fake)
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


@st.dialog("Chat")
def _dialog_chat(fecha, cliente, sesion, fake):
        historial = st.session_state.get("chat_historial", [])
        for quien, texto in historial[-6:]:
            st.markdown(f"**{quien}:** {texto}")
        pregunta = st.text_input("Pregunta de seguimiento")
        if st.button("Enviar", type="primary", use_container_width=True) and pregunta.strip():
            historial.append(("Tú", pregunta.strip()))
            st.session_state["chat_historial"] = historial[-10:]
            _consultar(pregunta.strip(), fecha, cliente, sesion, fake)
        if st.button("Limpiar chat", use_container_width=True):
            st.session_state["chat_historial"] = []
            st.rerun()
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


@st.dialog("Simulador de tormenta")
def _dialog_tormenta(resultado, fecha, fake):
        paquete = _cargar_paquete((resultado or {}).get("paquete_id")) or {}
        region = st.text_input("Región", value=paquete.get("region", "Los Lagos"))
        fecha_clima = st.text_input("Fecha (ISO)", value=fecha)
        if st.button("Consultar clima", type="primary", use_container_width=True):
            proveedor = pronostico_determinista if fake else pronostico_en_cache
            pronostico = proveedor(region, fecha_clima)
            st.caption(describir_pronostico(pronostico))
            conflicto, motivo = es_conflicto_climatico(pronostico)
            if conflicto:
                st.warning(f"El proveedor pronostica una condición adversa: {motivo}.")
            else:
                st.success(f"Sin aviso de tormenta según el proveedor: {motivo}.")
        if st.button("Cerrar", use_container_width=True):
            st.session_state["drawer"] = None
            st.rerun()


if drawer == "planificar":
    _dialog_planificar(fecha, cliente, sesion, fake)
if drawer == "lectura":
    _dialog_lectura(consulta_resultado, resultado)
if drawer == "pulso":
    _dialog_pulso(resultado, trace, sesion)
if drawer == "reservar":
    _dialog_reservar(resultado, fecha, cliente, fake)
if drawer == "chat":
    _dialog_chat(fecha, cliente, sesion, fake)
if drawer == "tormenta":
    _dialog_tormenta(resultado, fecha, fake)

st.markdown(
    '<p class="footer">Paquetes, guías y estado de senderos simulados con fines académicos; '
    "clima Open-Meteo real cuando la fecha está en rango. La memoria de largo plazo vive en Chroma. "
    "Uso de IA declarado en el informe.</p>",
    unsafe_allow_html=True,
)
