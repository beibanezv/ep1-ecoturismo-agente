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

from tools.reserva import DIR_PAQUETES

RAIZ = Path(__file__).resolve().parents[1]

SISTEMA = (
    "Eres el Corresponsal de reservas de una agencia boutique de ecoturismo "
    "del sur de Chile. Redactas el correo de confirmacion para el cliente.\n"
    "Reglas:\n"
    "1. Usa SOLO los datos del JSON entregado. Prohibido inventar o estimar "
    "precios, fechas, nombres, telefonos o condiciones que no esten ahí.\n"
    "2. Si un dato no viene, no lo menciones.\n"
    "3. Formato exacto de respuesta: la primera linea empieza con "
    "'ASUNTO: ' y el resto del texto es el cuerpo del correo. Sin markdown, "
    "sin firmas inventadas, tono cordial y conciso en espanol."
)


def _cargar_paquete(paquete_id: str) -> dict:
    archivos = sorted(DIR_PAQUETES.glob(f"{paquete_id}-*.json"))
    if not archivos:
        return {}
    try:
        return json.loads(archivos[0].read_text(encoding="utf-8"))
    except Exception:
        return {}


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
        f"  Dia {d.get('dia')}: {d.get('actividad')} — {d.get('lugar')}"
        for d in paquete.get("itinerario", [])
    ]
    asunto = (
        f"Confirmacion de reserva {reserva.get('paquete_id', '')} · "
        f"{reserva.get('fecha', '')}"
    )
    cuerpo = (
        f"Hola {reserva.get('cliente', 'cliente')},\n\n"
        "Tu reserva quedo registrada. Estos son los datos de tu viaje:\n\n"
        f"Paquete: {paquete.get('nombre', reserva.get('paquete_id'))} "
        f"({reserva.get('paquete_id', '')})\n"
        f"Region: {paquete.get('region', reserva.get('region', 'no informada'))}\n"
        f"Fecha de inicio: {reserva.get('fecha', '')}\n"
        f"Guia asignado: {paquete.get('guia_asignado', reserva.get('guia_asignado', 'por confirmar'))}\n"
        f"Valor del paquete: {precio_txt}\n"
    )
    if lineas_itinerario:
        cuerpo += "\nItinerario:\n" + "\n".join(lineas_itinerario) + "\n"
    cuerpo += (
        "\nSi necesitas cambiar o cancelar, responde este correo.\n\n"
        "Mesa de Viaje · Agencia boutique del sur de Chile"
    )
    return {"asunto": asunto, "cuerpo": cuerpo}


def redactar_correo(reserva: dict, llm) -> dict:
    """Redacta con el LLM y valida contra la plantilla; si falla, plantilla."""
    paquete = _cargar_paquete(reserva.get("paquete_id", ""))
    datos = {"reserva": reserva, "paquete": paquete}
    try:
        texto = llm.completar(SISTEMA, json.dumps(datos, ensure_ascii=False)).texto
    except Exception:
        return plantilla_correo(reserva)
    if "ASUNTO:" not in texto or len(texto.strip()) < 40:
        return plantilla_correo(reserva)
    asunto, _, cuerpo = texto.partition("\n")
    asunto = asunto.split("ASUNTO:", 1)[1].strip()
    cuerpo = cuerpo.strip()
    # Anti-invento: los datos esenciales deben estar y no se admite ningun
    # paquete distinto al reservado.
    esenciales = [
        str(reserva.get("cliente", "")),
        str(reserva.get("fecha", "")),
        str(reserva.get("paquete_id", "")),
    ]
    esenciales = [p for p in esenciales if p and p != "None"]
    mencionados = re.findall(r"PAQ-\d+", cuerpo)
    if any(p not in cuerpo for p in esenciales) or any(
        m != reserva.get("paquete_id") for m in mencionados
    ):
        return plantilla_correo(reserva)
    return {"asunto": asunto, "cuerpo": cuerpo}
