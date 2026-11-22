"""Genera 50 mediciones etiquetadas (modo/fase) sin red para la evidencia EP3.

Uso:  .venv\\Scripts\\python.exe scripts/medir_ep3.py
"""
import csv
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import agent.metricas as metricas  # noqa: E402
from agent.llm_client import ClienteFalso  # noqa: E402
from agent.reasoning_loop import AgentePlanificador  # noqa: E402
from agent.trace import Trazador  # noqa: E402
from tools.weather import pronostico_determinista  # noqa: E402

DESTINO = RAIZ / "logs" / "metricas_ep3.jsonl"
CSV = RAIZ / "docs" / "metricas_ep3.csv"
CASOS = json.loads((RAIZ / "tests" / "eval_dataset.json").read_text(encoding="utf-8"))["casos"]

DESTINO.unlink(missing_ok=True)
metricas.ARCHIVO_METRICAS = DESTINO

agente = AgentePlanificador(
    llm=ClienteFalso(), trazador=Trazador(), proveedor_clima=pronostico_determinista
)
for i in range(50):
    caso = CASOS[i % len(CASOS)]
    agente.planificar(caso["consulta"], fecha=caso["fecha"], sesion_id=f"ep3-{i % 10}")

registros = metricas.leer_metricas(DESTINO)
assert len(registros) == 50, f"esperadas 50 mediciones, hay {len(registros)}"
assert all(r["modo"] == "determinista" and r["fase"] == "planificar" for r in registros)

with CSV.open("w", newline="", encoding="utf-8") as f:
    campos = ["operacion", "modo", "fase", "latencia_ms", "memoria_pico_kb", "error"]
    escritor = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
    escritor.writeheader()
    escritor.writerows(registros)

print(json.dumps(metricas.resumen(registros), ensure_ascii=False, indent=2))
