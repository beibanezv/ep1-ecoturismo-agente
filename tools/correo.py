"""Envio real de la confirmacion de reserva por SMTP (Gmail).

Es la pata de salida del corresponsal: toma asunto/cuerpo ya redactados y
los manda con smtplib (stdlib). Nunca inventa: valida el destino y si falta
configuracion reporta el motivo sin lanzar, para no romper la demo.
"""
import os
import re
import smtplib
from email.message import EmailMessage
from html import escape
from pathlib import Path

from agent.seguridad import sanitizar_salida_correo
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def configurado() -> bool:
    return bool(os.getenv("SMTP_USER") and os.getenv("SMTP_PASS"))


def enviar_correo(destino: str, asunto: str, cuerpo: str) -> dict:
    """Envia el correo. Retorna {'ok': bool, 'detalle': str}; no lanza."""
    destino = (destino or "").strip()
    if len(destino) > 254 or not RE_EMAIL.match(destino):
        return {"ok": False, "detalle": "correo destino invalido"}
    usuario = os.getenv("SMTP_USER", "")
    clave = os.getenv("SMTP_PASS", "")
    if not (usuario and clave):
        return {"ok": False, "detalle": "falta SMTP_USER/SMTP_PASS en .env"}
    host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    try:
        puerto = int(os.getenv("SMTP_PORT", "465"))
    except ValueError:
        # Configuracion invalida: avisa sin lanzar tras la reserva.
        return {"ok": False, "detalle": "SMTP_PORT no es numerico"}
    asunto, cuerpo = sanitizar_salida_correo(asunto, cuerpo)
    mensaje = EmailMessage()
    mensaje["From"] = usuario
    mensaje["To"] = destino
    mensaje["Subject"] = asunto
    mensaje.set_content(cuerpo)
    parrafos = "".join(
        '<p style="margin:0 0 20px;line-height:1.65">' + escape(parrafo).replace("\n", "<br>") + "</p>"
        for parrafo in cuerpo.split("\n\n") if parrafo.strip()
    )
    mensaje.add_alternative(
        '<!doctype html><html lang="es"><head><meta charset="utf-8"></head>'
        '<body style="margin:0;background:#f5f3ed;color:#20382d;font-family:Arial,sans-serif">'
        '<main style="max-width:600px;margin:24px auto;padding:32px;background:#ffffff">'
        '<h1 style="font-size:22px;line-height:1.35;margin:0 0 28px">'
        + escape(asunto) + '</h1>' + parrafos + '</main></body></html>',
        subtype="html",
    )
    try:
        with smtplib.SMTP_SSL(host, puerto, timeout=20) as smtp:
            smtp.login(usuario, clave)
            smtp.send_message(mensaje)
    except Exception as exc:
        return {"ok": False, "detalle": f"SMTP fallo: {exc}"}
    return {"ok": True, "detalle": f"enviado a {destino}"}
