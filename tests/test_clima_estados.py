"""T04: clima desconocido no es seguridad, caché con caducidad y verificación explícita."""
import ast
from pathlib import Path

from agent.llm_client import ClienteFalso
from agent.reasoning_loop import AgentePlanificador
from agent.trace import Trazador
from tools import weather
from tools.weather import estado_climatico, pronostico_en_cache

RAIZ = Path(__file__).resolve().parents[1]
APTO = {
    "disponible": True, "region": "Los Lagos", "fecha": "2026-12-08",
    "temp_max_c": 18.0, "temp_min_c": 8.0, "precipitacion_mm": 0.0,
    "viento_max_kmh": 12.0, "fuente": "stub-clima",
}


def test_respuesta_incompleta_y_timeout_son_desconocidos(monkeypatch):
    def incompleta(*args, **kwargs):
        class _Resp:
            def raise_for_status(self):
                pass

            def json(self):
                return {"daily": {"time": ["2026-12-08"], "temperature_2m_max": [18.0]}}

        return _Resp()

    p = weather.pronostico("Los Lagos", "2026-12-08", obtener=incompleta)
    assert p["disponible"] is False
    assert estado_climatico(p) == "desconocido"
    assert "incompleta" in p["motivo"]

    def timeout(*args, **kwargs):
        raise TimeoutError("tiempo de espera agotado")

    assert estado_climatico(weather.pronostico("Los Lagos", "2026-12-08", obtener=timeout)) == "desconocido"
    assert estado_climatico(weather.pronostico("Región inventada", "2026-12-08")) == "desconocido"


def test_estado_climatico_separa_apto_conflicto_desconocido():
    assert estado_climatico(APTO) == "apto"
    frio = {**APTO, "temp_min_c": -4.0, "precipitacion_mm": 25.0}
    assert estado_climatico(frio) == "conflicto"
    assert estado_climatico({"disponible": False, "motivo": "sin datos"}) == "desconocido"
    assert estado_climatico({**APTO, "precipitacion_mm": None}) == "desconocido"


def test_cache_exito_se_reutiliza_hasta_599_s_y_se_renueva_en_600(monkeypatch):
    llamadas = []

    def obtener(region, fecha):
        llamadas.append((region, fecha))
        return dict(APTO)

    monkeypatch.setattr(weather, "_CACHE_PRONOSTICO", {})
    pronostico_en_cache("Los Lagos", "2026-12-08", ahora=1000, obtener=obtener)
    pronostico_en_cache("Los Lagos", "2026-12-08", ahora=1599, obtener=obtener)
    assert len(llamadas) == 1
    pronostico_en_cache("Los Lagos", "2026-12-08", ahora=1600, obtener=obtener)
    assert len(llamadas) == 2


def test_cache_error_se_reintenta_a_los_30_s(monkeypatch):
    llamadas = []

    def obtener(region, fecha):
        llamadas.append(1)
        return {"disponible": False, "region": region, "fecha": fecha,
                "motivo": "timeout", "fuente": "open-meteo.com"}

    monkeypatch.setattr(weather, "_CACHE_PRONOSTICO", {})
    pronostico_en_cache("Aysén", "2026-12-08", ahora=100, obtener=obtener)
    pronostico_en_cache("Aysén", "2026-12-08", ahora=129, obtener=obtener)
    assert len(llamadas) == 1
    pronostico_en_cache("Aysén", "2026-12-08", ahora=130, obtener=obtener)
    assert len(llamadas) == 2


def test_cache_por_region_fecha_y_copia_no_contamina_la_siguiente_lectura(monkeypatch):
    llamadas = []

    def obtener(region, fecha):
        llamadas.append((region, fecha))
        return dict(APTO, region=region, fecha=fecha)

    monkeypatch.setattr(weather, "_CACHE_PRONOSTICO", {})
    primero = pronostico_en_cache("Los Lagos", "2026-12-08", ahora=1, obtener=obtener)
    primero["precipitacion_mm"] = 999.0
    segundo = pronostico_en_cache("Los Lagos", "2026-12-08", ahora=2, obtener=obtener)
    assert segundo["precipitacion_mm"] == 0.0
    pronostico_en_cache("Los Lagos", "2026-12-09", ahora=3, obtener=obtener)
    pronostico_en_cache("Aysén", "2026-12-08", ahora=4, obtener=obtener)
    assert len(llamadas) == 3


def _planificar_con_clima(tmp_path, proveedor):
    agente = AgentePlanificador(
        llm=ClienteFalso(), trazador=Trazador(tmp_path / "trace.jsonl"),
        proveedor_clima=proveedor,
    )
    return agente.planificar("kayak suave para principiantes en Chiloe", fecha="2026-12-08")


def test_clima_desconocido_deja_verificacion_pendiente(tmp_path):
    def sin_datos(region, fecha):
        return {"disponible": False, "region": region, "fecha": fecha,
                "motivo": "sin datos climaticos", "fuente": "open-meteo.com"}

    resultado = _planificar_con_clima(tmp_path, sin_datos)
    assert resultado.estado_verificacion == "pendiente"


def test_clima_apto_queda_verificado(tmp_path):
    resultado = _planificar_con_clima(tmp_path, lambda region, fecha: dict(APTO))
    assert resultado.estado_verificacion == "verificado"


def test_clima_adverso_queda_con_conflicto(tmp_path):
    def adverso(region, fecha):
        return dict(APTO, temp_min_c=-4.0, precipitacion_mm=25.0)

    resultado = _planificar_con_clima(tmp_path, adverso)
    assert resultado.estado_verificacion == "con_conflicto"


def test_panel_no_afirma_sin_conflictos_cuando_verificacion_pendiente():
    codigo = (RAIZ / "app.py").read_text(encoding="utf-8")
    arbol = ast.parse(codigo)
    cuerpo = next(
        ast.get_source_segment(codigo, n) or ""
        for n in arbol.body
        if isinstance(n, ast.FunctionDef) and n.name == "_paquete_html"
    )
    marca = cuerpo.find('resultado.get("estado_verificacion"')
    verde = cuerpo.find("Sin conflictos en las fuentes")
    assert marca >= 0 and verde > marca >= 0, "El panel afirma seguridad sin mirar la verificación"


def test_simulador_no_muestra_verde_cuando_no_hay_datos():
    codigo = (RAIZ / "app.py").read_text(encoding="utf-8")
    arbol = ast.parse(codigo)
    cuerpo = next(
        ast.get_source_segment(codigo, n) or ""
        for n in arbol.body
        if isinstance(n, ast.FunctionDef) and n.name == "_dialog_tormenta"
    )
    assert "estado_climatico(" in cuerpo, "El simulador deduce seguridad de disponible=False"
    marca = cuerpo.find('"apto"')
    verde = cuerpo.find("st.success")
    assert marca >= 0 and verde > marca >= 0, "El mensaje verde no está detrás del estado apto"
