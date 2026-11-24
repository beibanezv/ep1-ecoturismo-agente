"""Modo consulta del agente de ecoturismo: responde sin armar itinerario."""
from agent.llm_client import ClienteFalso
from agent.reasoning_loop import AgentePlanificador
from agent.trace import Trazador


class ClienteContador(ClienteFalso):
    def __init__(self):
        super().__init__()
        self.llamadas = 0

    def completar(self, sistema, usuario, on_chunk=None):
        self.llamadas += 1
        return super().completar(sistema, usuario)


def test_modo_consulta_responde_sin_paquete(tmp_path):
    agente = AgentePlanificador(
        llm=ClienteFalso(), trazador=Trazador(tmp_path / "trace.jsonl")
    )

    r = agente.planificar("que paquetes de kayak tienen", modo="consulta")

    assert r.modo == "consulta"
    assert r.paquete_id is None
    assert r.texto
    assert r.detalle_conflicto != "fuera_de_dominio"
    assert r.fuentes_citadas


def test_modo_consulta_fuera_de_dominio_redacta_con_llm(tmp_path):
    llm = ClienteContador()
    agente = AgentePlanificador(llm=llm, trazador=Trazador(tmp_path / "trace.jsonl"))

    r = agente.planificar("receta de torta de chocolate", modo="consulta")

    assert r.modo == "consulta"
    assert r.paquete_id is None
    assert r.detalle_conflicto == "fuera_de_dominio"
    assert llm.llamadas == 1
