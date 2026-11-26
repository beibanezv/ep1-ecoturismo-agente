"""Contrato del chat: el LLM interpreta; el código valida y decide el cierre."""
import json
import re
from datetime import date

from agent.seguridad import RE_INYECCION, sanear_no_confiable


def validar_revision(datos: dict, catalogo: dict) -> dict:
    """Convierte el resultado verificado del planificador en contexto acotado."""
    if not isinstance(datos, dict):
        raise ValueError("Revisión inválida")
    accion = datos.get("accion")
    if accion not in {"general", "fechas", "paquetes"}:
        accion = "general"
    revision = {
        "accion": accion,
        "conflicto": bool(datos.get("conflicto")),
        "replanificado": bool(datos.get("replanificado")),
    }
    pid = datos.get("paquete_id")
    if isinstance(pid, str) and pid in catalogo:
        revision["paquete"] = f'{catalogo[pid]["nombre"]} ({pid})'
    fecha = datos.get("fecha")
    if isinstance(fecha, str):
        try:
            if date.fromisoformat(fecha).isoformat() == fecha:
                revision["fecha"] = fecha
        except ValueError:
            pass
    alternativo = datos.get("paquete_alternativo")
    if isinstance(alternativo, str) and alternativo in catalogo:
        revision["paquete_alternativo"] = f'{catalogo[alternativo]["nombre"]} ({alternativo})'
    for clave, maximo in (("detalle", 600), ("texto", 600)):
        valor = datos.get(clave)
        if isinstance(valor, str) and valor.strip():
            valor = RE_INYECCION.sub("[ETIQUETA_BLOQUEADA]", valor.strip())
            valor = re.sub(r"</?[A-Za-z_][^>]*>", "[ETIQUETA_BLOQUEADA]", valor)
            revision[clave] = sanear_no_confiable(valor)[:maximo]
    return revision


def validar_borrador(datos: dict, catalogo: dict) -> dict:
    if not isinstance(datos, dict):
        raise ValueError("Borrador inválido")
    pid, fecha = datos.get("paquete_id"), datos.get("fecha")
    if pid is not None and (not isinstance(pid, str) or pid not in catalogo):
        raise ValueError("Paquete fuera del catálogo")
    if fecha is not None:
        if not isinstance(fecha, str) or date.fromisoformat(fecha).isoformat() != fecha:
            raise ValueError("Fecha inválida; indique día, mes y año")
    return {"paquete_id": pid, "fecha": fecha}


def leer_respuesta(texto: str, catalogo: dict) -> tuple[str, dict]:
    limpio = texto.strip()
    if limpio.startswith("```") and limpio.endswith("```"):
        limpio = limpio.split("\n", 1)[1].rsplit("```", 1)[0]
    datos = json.loads(limpio)
    if not isinstance(datos, dict) or not {"texto", "paquete_id", "fecha"} <= datos.keys():
        raise ValueError("Respuesta del asesor incompleta")
    if not isinstance(datos["texto"], str) or not datos["texto"].strip():
        raise ValueError("Respuesta del asesor vacía")
    borrador = validar_borrador(datos, catalogo)
    texto = datos["texto"].strip()
    if borrador["paquete_id"]:
        paquete = catalogo[borrador["paquete_id"]]
        # Conserva información útil sin volver a abrir una entrevista opcional.
        informacion = re.sub(r"¿[^?]*\?|(?:^|(?<=[.!?\n]))[^.!?\n]*\?", "", texto).strip()
        informacion = " ".join(
            frase for frase in re.split(r"(?<=[.!?])\s+|\n+", informacion)
            if not re.search(
                r"\b(?:disponib\w*|cupos?|plazas?|temporada|confirm\w*|agenda)\b"
                r"|\b(?:ind[ií]qu\w*|digan\w*|inform\w*)\b[^.!?\n]*\bfecha\b",
                frase, re.IGNORECASE,
            )
        )
        if borrador["fecha"]:
            fecha = date.fromisoformat(borrador["fecha"]).strftime("%d/%m/%Y")
            texto = (
                f'Ya tenemos lo necesario: **{paquete["nombre"]}**, '
                f'{paquete["dias"]} días, desde el **{fecha}**. '
                "Pulse **Preparar este itinerario** para revisar las condiciones "
                "y ver la propuesta. No se ha verificado la disponibilidad ni realizado una reserva."
            )
        else:
            texto = (
                f'Ha elegido **{paquete["nombre"]}**. '
                "Indique día, mes y año (también acepto AAAA-MM-DD)."
            )
        if informacion:
            texto = informacion + "\n\n" + texto
    return texto, borrador
