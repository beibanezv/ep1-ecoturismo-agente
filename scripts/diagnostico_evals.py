"""Diagnostica los evals con Groq real: muestra decision y respuesta del LLM."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from agent.llm_client import ClienteGroq  # noqa: E402
from agent.reasoning_loop import AgentePlanificador  # noqa: E402
from agent.trace import Trazador  # noqa: E402

from tests.eval_agent import clima_adverso_los_lagos, clima_bueno  # noqa: E402

casos = json.loads((RAIZ / "tests" / "eval_dataset.json").read_text(encoding="utf-8"))["casos"]
proveedores = {"bueno": clima_bueno, "adverso_los_lagos": clima_adverso_los_lagos}
agente = AgentePlanificador(llm=ClienteGroq(), trazador=Trazador(), proveedor_clima=clima_bueno)

for caso in casos:
    agente.proveedor_clima = proveedores.get(caso.get("clima", "bueno"), clima_bueno)
    r = agente.planificar(caso["consulta"], fecha=caso.get("fecha"))
    print(f"\n{caso['id']} | {caso['consulta']} | {caso.get('fecha')}")
    print(f"  esperado : {caso['esperado']}")
    print(f"  obtenido : paquete={r.paquete_id} original={r.paquete_original_id} "
          f"conflicto={r.conflicto} replan={r.replanificado} detalle={r.detalle_conflicto!r}")
    print(f"  texto    : {(r.texto or '')[:260]!r}")
