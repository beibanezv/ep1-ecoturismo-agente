import json

from agent.asesor import leer_respuesta


def test_paquete_sin_fecha_no_repite_el_pedido_de_fecha_del_modelo():
    catalogo = {"PAQ-900": {"nombre": "Kayak de prueba", "dias": 3}}
    respuesta = json.dumps({
        "texto": "Indíquenos la fecha de inicio deseada (formato AAAA-MM-DD).",
        "paquete_id": "PAQ-900",
        "fecha": None,
    }, ensure_ascii=False)

    texto, borrador = leer_respuesta(respuesta, catalogo)

    assert borrador["fecha"] is None
    assert "formato AAAA-MM-DD" not in texto
    assert texto.count("AAAA-MM-DD") == 1
    assert "día, mes y año" in texto
