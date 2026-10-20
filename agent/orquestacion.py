"""Orquestacion EP2 (IE2/IE5/IE6, P0): LangGraph + CrewAI sobre el loop probado.

- LangGraph: grafo `Turno` con dos nodos, `planificar` (todo el ciclo RAG,
  tools, replanificacion, LLM y memoria) y `reservar` (opcional). Reusa
  `AgentePlanificador` (suite 25/25); no hay checkpointer, asi que el estado
  no persiste entre invokes.
- CrewAI: roles Consultor de verificacion + Redactor de itinerarios. LLM Groq
  via LiteLLM, que exige prefijo `groq/` en el modelo. Solo se construye bajo
  demanda (requiere GROQ_API_KEY); los tests cubren su construccion y el
  fallo sin clave, no el kickoff real.
"""
import os
from typing import TypedDict

from dotenv import load_dotenv

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")


class Turno(TypedDict, total=False):
    consulta: str
    fecha: str | None
    sesion_id: str | None
    reservar: bool
    cliente: str
    paquete_id: str | None
    conflicto: bool
    detalle: str
    texto: str
    reserva_ruta: str


def modelo_groq_con_prefijo() -> str:
    modelo = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    return modelo if modelo.startswith("groq/") else f"groq/{modelo}"


def build_grafo(agente=None):
    """Grafo LangGraph: memoria -> planificar -> reservar?. Requiere langgraph."""
    from langgraph.graph import StateGraph, END

    from agent.reasoning_loop import AgentePlanificador

    ag = agente or AgentePlanificador()

    def nodo_planificar(estado: Turno) -> Turno:
        resp = ag.planificar(
            estado.get("consulta", ""),
            fecha=estado.get("fecha"),
            sesion_id=estado.get("sesion_id"),
        )
        return {
            "paquete_id": resp.paquete_id,
            "conflicto": resp.conflicto,
            "detalle": resp.detalle_conflicto,
            "texto": resp.texto,
        }

    def nodo_reservar(estado: Turno) -> Turno:
        if not estado.get("reservar") or not estado.get("paquete_id"):
            return {}
        from tools.reserva import crear_reserva

        out = crear_reserva(
            estado["paquete_id"],
            estado.get("fecha") or "",
            estado.get("cliente") or "sin-nombre",
        )
        return {"reserva_ruta": out["ruta"]}

    def decide_reserva(estado: Turno) -> str:
        if estado.get("reservar") and estado.get("paquete_id"):
            return "reservar"
        return "fin"

    g = StateGraph(Turno)
    g.add_node("planificar", nodo_planificar)
    g.add_node("reservar", nodo_reservar)
    g.set_entry_point("planificar")
    g.add_conditional_edges(
        "planificar", decide_reserva, {"reservar": "reservar", "fin": END}
    )
    g.add_edge("reservar", END)
    return g.compile()


def crear_crew():
    """Crew Consultor+Redactor con tools BaseTool. Requiere GROQ_API_KEY."""
    from crewai import Agent, Crew, Task
    from crewai.tools import BaseTool

    from tools import guia_disponibilidad, trail_status, weather

    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY ausente: el crew necesita LLM real.")
    modelo = modelo_groq_con_prefijo()

    class ToolClima(BaseTool):
        name: str = "pronostico_clima"
        description: str = "Pronostico Open-Meteo para region y fecha ISO."

        def _run(self, region: str, fecha: str) -> str:
            return weather.describir_pronostico(weather.pronostico(region, fecha))

    class ToolSendero(BaseTool):
        name: str = "estado_sendero"
        description: str = "Estado de un sendero por su id."

        def _run(self, senda_id: str) -> str:
            return trail_status.describir_estado(trail_status.estado_sendero(senda_id))

    class ToolGuia(BaseTool):
        name: str = "consultar_guia"
        description: str = "Disponibilidad de un guia por id y fecha ISO."

        def _run(self, guia_id: str, fecha: str) -> str:
            return guia_disponibilidad.describir_disponibilidad(
                guia_disponibilidad.consultar_guia(guia_id, fecha)
            )

    consultor = Agent(
        role="Consultor de verificacion",
        goal="Verificar clima, senderos y guia antes de confirmar un itinerario",
        backstory="Tecnico de la agencia boutique del sur de Chile.",
        llm=modelo,
        tools=[ToolClima(), ToolSendero(), ToolGuia()],
        verbose=False,
    )
    redactor = Agent(
        role="Redactor de itinerarios",
        goal="Redactar el itinerario final citando la fuente de cada decision",
        backstory="Redacta claro, con citas [F#]/[T#], sin inventar datos.",
        llm=modelo,
        verbose=False,
    )
    investigar = Task(
        description="Verifica el pedido: {pedido} para la fecha {fecha}.",
        expected_output="Reporte de verificacion con fuentes.",
        agent=consultor,
    )
    redactar = Task(
        description="Redacta el itinerario final a partir del reporte.",
        expected_output="Itinerario con citas de fuentes.",
        agent=redactor,
    )
    return Crew(agents=[consultor, redactor], tasks=[investigar, redactar])
