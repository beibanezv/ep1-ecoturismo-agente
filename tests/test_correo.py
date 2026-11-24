"""Tests del Corresponsal y del envio SMTP (sin red, sin cuota)."""
import os

from agent.corresponsal import plantilla_correo, redactar_correo
from tools.correo import enviar_correo

RESERVA = {
    "paquete_id": "PAQ-001",
    "paquete_nombre": "Kayak suave en Chiloe",
    "fecha": "2026-12-08",
    "cliente": "Ana",
    "guia_asignado": "GUI-001",
    "region": "Los Lagos",
}


class _StubLLM:
    def __init__(self, texto):
        self.texto = texto

    def completar(self, sistema, usuario, on_chunk=None):
        from agent.llm_client import RespuestaLLM

        return RespuestaLLM(texto=self.texto, modelo="stub")


def test_plantilla_tiene_los_datos_clave():
    salida = plantilla_correo(RESERVA)
    assert "PAQ-001" in salida["cuerpo"]
    assert "2026-12-08" in salida["cuerpo"]
    assert "Ana" not in salida["cuerpo"]
    assert "GUI-001" in salida["cuerpo"]
    assert "Camila Oyarzo" in salida["cuerpo"]
    assert "Kayak" in salida["cuerpo"]
    assert salida["asunto"].startswith("Solicitud de reserva registrada")


def test_plantilla_no_promete_cupo_ni_guia_asignado():
    cuerpo = plantilla_correo(RESERVA)["cuerpo"].lower()
    assert "solicitud" in cuerpo
    assert "guía asignado" not in cuerpo
    assert "sin asignación" in cuerpo
    assert "cupos" in cuerpo


def test_llm_bien_formado_se_acepta():
    texto = (
        "ASUNTO: Reserva confirmada\n\n"
        "Hola,\n\nSu reserva PAQ-001 Kayak suave en Chiloe para el 2026-12-08 "
        "quedó registrada.\n\nItinerario:\nDía 1: Kayak.\n\nMesa de Viaje"
    )
    salida = redactar_correo(RESERVA, _StubLLM(texto))
    assert salida["asunto"] == "Reserva confirmada"
    assert "2026-12-08" in salida["cuerpo"]


def test_llm_con_datos_inventados_cae_a_plantilla():
    texto = (
        "ASUNTO: Reserva PAQ-009\n\n"
        "Hola Ana, tu reserva PAQ-009 para el 2026-12-08 esta confirmada "
        "con descuento de 50%."
    )
    salida = redactar_correo(RESERVA, _StubLLM(texto))
    assert salida == plantilla_correo(RESERVA)


def test_llm_sin_formato_cae_a_plantilla():
    salida = redactar_correo(RESERVA, _StubLLM("una respuesta cualquiera sin formato"))
    assert salida == plantilla_correo(RESERVA)


def test_envio_rechaza_destino_invalido_sin_red():
    antes = {k: os.environ.get(k) for k in ("SMTP_USER", "SMTP_PASS")}
    os.environ["SMTP_USER"] = "<EMAIL>"
    os.environ["SMTP_PASS"] = "clave-falsa"
    try:
        salida = enviar_correo("no-es-un-correo", "asunto", "cuerpo")
    finally:
        for k, v in antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    assert salida["ok"] is False
    assert "invalido" in salida["detalle"]


def test_envio_sin_configuracion_reporta_motivo():
    antes = {k: os.environ.pop(k) for k in ("SMTP_USER", "SMTP_PASS") if k in os.environ}
    try:
        salida = enviar_correo("ana@ejemplo.cl", "asunto", "cuerpo")
    finally:
        os.environ.update(antes)
    assert salida["ok"] is False
    assert "SMTP_USER/SMTP_PASS" in salida["detalle"]


def test_asunto_en_segunda_linea_no_lanza():
    texto = (
        "Hola,\n\nSu reserva PAQ-001 es el 2026-12-08.\n"
        "ASUNTO: Reserva confirmada"
    )
    salida = redactar_correo(RESERVA, _StubLLM(texto))
    assert salida["asunto"] == "Reserva confirmada"
    assert salida["cuerpo"].startswith("Hola,")


def test_llm_con_fecha_inventada_cae_a_plantilla():
    texto = (
        "ASUNTO: Reserva confirmada\n\nHola Ana, tu reserva PAQ-001 "
        "es el 2026-12-08 y tambien el 2027-03-01."
    )
    assert redactar_correo(RESERVA, _StubLLM(texto)) == plantilla_correo(RESERVA)


def test_smtp_port_invalido_reporta_sin_lanzar(monkeypatch):
    monkeypatch.setenv("SMTP_USER", "ana@ejemplo.cl")
    monkeypatch.setenv("SMTP_PASS", "clave-falsa")
    monkeypatch.setenv("SMTP_PORT", "no-numero")
    salida = enviar_correo("ana@ejemplo.cl", "asunto", "cuerpo")
    assert salida["ok"] is False
    assert "SMTP_PORT" in salida["detalle"]


def test_corresponsal_no_recibe_el_nombre_y_no_lo_exige():
    class Cliente:
        def completar(self, sistema, usuario, on_chunk=None):
            from agent.llm_client import RespuestaLLM
            assert '"cliente"' not in usuario and "Ana" not in usuario
            return RespuestaLLM(
                texto="ASUNTO: Confirmación de reserva\n\nHola,\n\nSu reserva PAQ-001 "
                "para el 2026-12-08 quedó registrada.\n\nMesa de Viaje",
                modelo="prueba",
            )
    salida = redactar_correo(RESERVA, Cliente())
    assert salida["asunto"] == "Confirmación de reserva"
    assert "\n\n" in salida["cuerpo"]


def test_correo_personalizado_inesperado_usa_respaldo_sin_nombre():
    salida = redactar_correo(RESERVA, _StubLLM(
        "ASUNTO: Su reserva\n\nHola Ana,\n\nSu reserva PAQ-001 para el 2026-12-08 quedó registrada."
    ))
    assert salida == plantilla_correo(RESERVA)
    assert "Ana" not in salida["cuerpo"]


def test_envio_multipart_preserva_parrafos_y_escapa_html(monkeypatch):
    recibidos = []
    class SMTP:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def login(self, *args):
            pass
        def send_message(self, mensaje):
            recibidos.append(mensaje)
    monkeypatch.setenv("SMTP_USER", "agencia@ejemplo.cl")
    monkeypatch.setenv("SMTP_PASS", "prueba")
    monkeypatch.setenv("SMTP_PORT", "465")
    monkeypatch.setattr("tools.correo.smtplib.SMTP_SSL", SMTP)
    salida = enviar_correo("viajero@ejemplo.cl", "Reserva <b>confirmada</b>\r\nBcc: otro@ejemplo.cl",
                           "Hola,\n\nSu reserva quedó registrada.\nDía 1: Lago & bosque.\n\nMesa de Viaje")
    assert salida["ok"]
    mensaje = recibidos[0]
    assert mensaje.get_content_type() == "multipart/alternative"
    assert "\n\nSu reserva" in mensaje.get_body(preferencelist=("plain",)).get_content()
    html = mensaje.get_body(preferencelist=("html",)).get_content()
    assert "Lago &amp; bosque" in html and "<br" in html
    assert "\n" not in str(mensaje["Subject"]) and mensaje["Bcc"] is None
