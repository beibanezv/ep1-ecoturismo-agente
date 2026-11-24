"""D11: puerta fuera-de-dominio. Redaccion LLM sin tools ni paquetes reservables."""
import json
from pathlib import Path

from agent.llm_client import ClienteFalso, RespuestaLLM
from agent.prompts import MARCADOR_SIN_COBERTURA, SISTEMA_BASE, SISTEMA_CONSULTA
from agent.reasoning_loop import AgentePlanificador
from agent.trace import Trazador


class ClienteContador(ClienteFalso):
    def __init__(self):
        super().__init__()
        self.llamadas = 0

    def completar(self, sistema, usuario, on_chunk=None):
        self.llamadas += 1
        return super().completar(sistema, usuario)


def test_off_topic_redirige_con_llm_sin_llamar_tools(tmp_path):
    llm = ClienteContador()
    trazador = Trazador(tmp_path / "trace.jsonl")
    agente = AgentePlanificador(llm=llm, trazador=trazador)
    r = agente.planificar("que prefieres perritos o gatitos", fecha="2026-12-24")
    assert r.paquete_id is None
    assert r.replanificado is False
    assert r.detalle_conflicto == "fuera_de_dominio"
    assert "ecoturismo" in r.texto and "kayak" in r.texto
    assert llm.llamadas == 1
    tipos = [json.loads(l)["tipo"] for l in Path(r.archivo_trace).read_text(encoding="utf-8").strip().split("\n")]
    assert "fuera_de_dominio" in tipos
    assert "herramienta" not in tipos
    assert "respuesta_final" not in tipos
    assert "respuesta_alcance" in tipos


def test_off_topic_variado_tambien_redirige(tmp_path):
    for q in ("receta de torta de chocolate", "como cambio la rueda de mi auto"):
        trazador = Trazador(tmp_path / "trace.jsonl")
        agente = AgentePlanificador(llm=ClienteFalso(), trazador=trazador)
        r = agente.planificar(q)
        assert r.paquete_id is None
        assert r.detalle_conflicto == "fuera_de_dominio"


def test_in_domain_pasa_la_puerta(tmp_path):
    # Caso borde valido: debe seguir recomendando PAQ-001 sin redirigir.
    trazador = Trazador(tmp_path / "trace.jsonl")
    agente = AgentePlanificador(llm=ClienteFalso(), trazador=trazador)
    r = agente.planificar("kayak suave para principiantes en Chiloe", fecha="2026-12-08")
    assert r.paquete_id == "PAQ-001"
    assert r.detalle_conflicto != "fuera_de_dominio"


def test_regla_cobertura_geografica_en_prompts():
    # D11 complemento: la puerta cubre lo tematico; la cobertura geografica
    # (sur de Chile) se exige en el prompt de planificacion y de consulta.
    assert "SOLO en el sur de Chile" in SISTEMA_BASE
    assert "SOLO en el sur de Chile" in SISTEMA_CONSULTA
    assert "Vina del Mar" in SISTEMA_BASE and "Vina del Mar" in SISTEMA_CONSULTA


class ClienteQueRechaza(ClienteFalso):
    """Simula al LLM real aplicando la regla 3 ante un destino fuera de cobertura."""

    def completar(self, sistema, usuario, on_chunk=None):
        # Texto con tildes, como respondio Groq: el veto debe comparar normalizado.
        return RespuestaLLM(
            texto=(
                'No tengo información suficiente en la base de conocimiento interna '
                'para ofrecerle un paquete de kayak en Viña del Mar, ya que la zona '
                'está fuera de la cobertura de la agencia.'
            ),
            modelo="cliente-rechaza",
        )


def test_negacion_honesta_veta_el_top1(tmp_path):
    # La consulta pasa la puerta tematica (kayak) pero el LLM rechaza por
    # cobertura: el paquete final debe ser None, no el top-1 del RAG.
    trazador = Trazador(tmp_path / "trace.jsonl")
    agente = AgentePlanificador(llm=ClienteQueRechaza(), trazador=trazador)
    r = agente.planificar("kayak suave para principiantes en Chiloe", fecha="2026-12-08")
    assert r.paquete_id is None
    assert r.replanificado is False
    assert r.detalle_conflicto != "fuera_de_dominio"
    eventos = [json.loads(l) for l in Path(r.archivo_trace).read_text(encoding="utf-8").strip().split("\n")]
    finales = [e for e in eventos if e["tipo"] == "respuesta_final"]
    assert finales and finales[-1]["paquete_id"] is None


class ClienteConMarcador(ClienteFalso):
    """Simula al LLM real: regla 8, respuesta empieza con el marcador."""

    def completar(self, sistema, usuario, on_chunk=None):
        return RespuestaLLM(
            texto=(
                f"{MARCADOR_SIN_COBERTURA} No tenemos paquetes de kayak en Viña del Mar: "
                "la agencia opera solo en el sur de Chile."
            ),
            modelo="cliente-marcador",
        )


def test_marcador_sin_cobertura_veta_y_se_oculta(tmp_path):
    trazador = Trazador(tmp_path / "trace.jsonl")
    agente = AgentePlanificador(llm=ClienteConMarcador(), trazador=trazador)
    r = agente.planificar("kayak suave para principiantes en Chiloe", fecha="2026-12-08")
    assert r.paquete_id is None
    assert MARCADOR_SIN_COBERTURA not in r.texto
    assert "sur de Chile" in r.texto
