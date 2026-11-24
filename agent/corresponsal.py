"""Agente Corresponsal de reservas (agente extra de la Mesa de Viaje).

Recibe la reserva registrada + los datos del paquete y redacta el correo de
confirmacion del cliente con el LLM bajo un prompt anti-invento: solo puede
usar los datos entregados. Si el LLM falla o responde mal, cae a la plantilla
determinista `plantilla_correo()` con los mismos datos: el correo nunca sale
con informacion inventada.
"""
import json
import re
from pathlib import Path

from agent.seguridad import sanitizar_salida_correo
from tools.reserva import DIR_PAQUETES

RAIZ = Path(__file__).resolve().parents[1]

SISTEMA = (
    "Eres el Corresponsal de reservas de una agencia boutique de ecoturismo "
    "del sur de Chile. Redactas un correo profesional de confirmación de reserva.\n"
    "Reglas:\n"
    "1. Usa SOLO los datos del JSON entregado. Prohibido inventar o estimar "
    "precios, fechas, nombres, telefonos o condiciones que no esten ahí.\n"
    "2. Si un dato no viene, no lo menciones.\n"
    "3. Formato exacto de respuesta: la primera linea empieza con "
    "'ASUNTO: ' y el resto del texto es el cuerpo del correo. Sin markdown, "
    "sin firmas inventadas, tono cordial, profesional y español neutro de usted.\n"
    "4. El cuerpo empieza exactamente con 'Hola,' seguido de una línea en blanco. "
    "No incluya ni deduzca el nombre del destinatario en el asunto o el cuerpo.\n"
    "5. Separe párrafos con líneas en blanco. Organice el contenido en Resumen "
    "de la reserva e Itinerario, con una línea por dato y una por día. "
    "Conserve el código del paquete y la fecha ISO. No prometa contactos, "
    "servicios, descuentos, pagos ni políticas no informadas. "
    "Cierre con una invitación a responder consultas y la firma 'Equipo Mesa de Viaje'."
)


def _cargar_paquete(paquete_id: str) -> dict:
    archivos = sorted(DIR_PAQUETES.glob(f"{paquete_id}-*.json"))
    if not archivos:
        return {}
    try:
        return json.loads(archivos[0].read_text(encoding="utf-8"))
    except Exception:
        return {}


def _guia_detalle(guia_id: str) -> str:
    if not guia_id:
        return "por confirmar"
    try:
        guias = json.loads(
            (DIR_PAQUETES.parent / "guias_roster.json").read_text(encoding="utf-8")
        ).get("guias", [])
        guia = next((g for g in guias if g.get("id") == guia_id), None)
        if guia and guia.get("nombre"):
            return f'{guia["nombre"]} ({guia_id})'
    except Exception:
        pass
    return guia_id


def plantilla_correo(reserva: dict) -> dict:
    """Cuerpo determinista con los datos de la reserva y el paquete."""
    paquete = _cargar_paquete(reserva.get("paquete_id", ""))
    precio = paquete.get("precio_clp")
    precio_txt = (
        "$" + f"{int(precio):,}".replace(",", ".") + " CLP"
        if isinstance(precio, (int, float))
        else "no informado"
    )
    lineas_itinerario = [
        f"Día {d.get('dia')}: {d.get('actividad')} — {d.get('lugar')}"
        for d in paquete.get("itinerario", [])
    ]
    asunto = (
        f"Solicitud de reserva registrada · {paquete.get('nombre', reserva.get('paquete_id', ''))} · "
        f"{reserva.get('fecha', '')}"
    )
    cuerpo = (
        "Hola,\n\n"
        "Su solicitud de reserva quedó registrada. Los cupos y la asignación "
        "de guía se confirman con la agencia; esto no es una reserva definitiva "
        "ni implica pago. A continuación encontrará los detalles del viaje.\n\n"
        "Resumen de la solicitud\n"
        f"Paquete: {paquete.get('nombre', reserva.get('paquete_id'))} "
        f"({reserva.get('paquete_id', '')})\n"
        f"Región: {paquete.get('region', reserva.get('region', 'no informada'))}\n"
        f"Fecha de inicio: {reserva.get('fecha', '')}\n"
        f"Guía previsto en el catálogo (sin asignación): "
        f"{_guia_detalle(str(paquete.get('guia_asignado') or reserva.get('guia_en_agenda') or ''))}\n"
        f"Valor del paquete: {precio_txt}\n"
    )
    if lineas_itinerario:
        cuerpo += "\nItinerario:\n" + "\n".join(lineas_itinerario) + "\n"
    cuerpo += (
        "\nSi tiene consultas sobre esta reserva, puede responder a este correo.\n\n"
        "Equipo Mesa de Viaje\nEcoturismo en el sur de Chile"
    )
    return {"asunto": asunto, "cuerpo": cuerpo}


def redactar_correo(reserva: dict, llm) -> dict:
    """Redacta con el LLM y valida contra la plantilla; si falla, plantilla."""
    paquete = _cargar_paquete(reserva.get("paquete_id", ""))
    datos = {"reserva": {k: v for k, v in reserva.items() if k != "cliente"}, "paquete": paquete}
    try:
        texto = llm.completar(SISTEMA, json.dumps(datos, ensure_ascii=False)).texto
    except Exception:
        return plantilla_correo(reserva)
    texto = texto.strip()
    if "ASUNTO:" not in texto or len(texto) < 40:
        return plantilla_correo(reserva)
    # El asunto puede venir en cualquier linea: nunca IndexError tras la reserva.
    antes, despues = texto.split("ASUNTO:", 1)
    asunto = despues.split("\n", 1)[0].strip()
    resto = despues.split("\n", 1)[1] if "\n" in despues else ""
    cuerpo = (antes + "\n" + resto).strip()
    asunto, cuerpo = sanitizar_salida_correo(asunto, cuerpo)
    if not asunto or len(cuerpo) < 20 or not cuerpo.startswith("Hola,\n\n"):
        return plantilla_correo(reserva)
    # Anti-invento: datos esenciales en el cuerpo; ningun otro paquete, fecha o
    # precio en asunto ni cuerpo.
    esenciales = [
        str(reserva.get("fecha", "")),
        str(reserva.get("paquete_id", "")),
    ]
    esenciales = [p for p in esenciales if p and p != "None"]
    todo = f"{asunto}\n{cuerpo}"
    cliente = str(reserva.get("cliente") or "").strip()
    if cliente and re.search(rf"(?<!\w){re.escape(cliente)}(?!\w)", todo, re.IGNORECASE):
        return plantilla_correo(reserva)
    mencionados = re.findall(r"PAQ-\d+", todo)
    fechas = set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", todo))
    if (
        any(p not in cuerpo for p in esenciales)
        or any(m != reserva.get("paquete_id") for m in mencionados)
        or (fechas and fechas != {str(reserva.get("fecha", ""))})
    ):
        return plantilla_correo(reserva)
    precio = paquete.get("precio_clp")
    if isinstance(precio, (int, float)):
        importes = set(re.findall(r"\$\s?([\d.,]+)", todo))
        esperado = f"{int(precio):,}".replace(",", ".")
        if importes and importes != {esperado}:
            return plantilla_correo(reserva)
    return {"asunto": asunto, "cuerpo": cuerpo}
