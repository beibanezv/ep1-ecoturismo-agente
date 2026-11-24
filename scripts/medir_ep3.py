"""Mide un lote controlado de peticiones para la evidencia EP3.

Uso:  .venv\\Scripts\\python.exe scripts/medir_ep3.py
Cada corrida crea docs/evidencia/ep3-<run_id>/ y solo agrega a logs/metricas_ep3.jsonl.
"""
import csv
import inspect
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import agent.metricas as metricas  # noqa: E402
from agent.llm_client import ClienteFalso  # noqa: E402
from agent.reasoning_loop import AgentePlanificador  # noqa: E402
from agent.trace import Trazador  # noqa: E402
from tools.weather import pronostico_determinista  # noqa: E402

DESTINO = RAIZ / "logs" / "metricas_ep3.jsonl"
CAMPOS = [
    "run_id", "caso_id", "repeticion", "fase", "operacion", "modo",
    "latencia_ms", "memoria_pico_kb", "error", "trace_id", "archivo_trace",
]


def _version() -> str:
    try:
        salida = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ,
            capture_output=True, text=True, check=True,
        )
        return salida.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "sin-git"


def _fases_de(respuestas: list, ids: set[str]) -> list[dict]:
    eventos = []
    for respuesta in respuestas:
        ruta = getattr(respuesta, "archivo_trace", "") or ""
        if not ruta:
            continue
        archivo = Path(ruta)
        if not archivo.is_file():
            continue
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            try:
                evento = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if evento.get("trace_id") in ids:
                eventos.append(evento)
    return metricas.fases_desde_trace(eventos)


def medir_lote(
    casos: list[dict], total: int, planificar, destino: Path, raiz: Path,
    run_id: str, *, fase_warmup: int = 1,
) -> dict:
    """Ejecuta `total` peticiones; la primera es warm-up y el resto es la muestra."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    directorio = Path(run_id)
    (raiz / directorio).mkdir(parents=True, exist_ok=True)
    registros, respuestas, detalle = [], [], []
    for i in range(total):
        caso = casos[i % len(casos)]
        fase = "warmup" if i < fase_warmup else "caliente"
        with metricas.medir(
            "planificar", archivo=destino, modo="determinista", fase=fase
        ) as medicion:
            respuesta = planificar(
                caso["consulta"], fecha=caso.get("fecha"), sesion_id=f"ep3-{i % 10}"
            )
        respuestas.append(respuesta)
        detalle.append({
            "caso_id": caso.get("id", f"caso-{i % len(casos)}"),
            "repeticion": i // len(casos) + 1,
            "fase": fase,
            "trace_id": getattr(respuesta, "trace_id", ""),
            "archivo_trace": str(getattr(respuesta, "archivo_trace", "") or ""),
            **dict(medicion),
        })
    with (raiz / directorio / "mediciones.csv").open("w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS, extrasaction="ignore")
        escritor.writeheader()
        for fila in detalle:
            escritor.writerow({"run_id": run_id, **fila})
    calientes = [f for f in detalle if f["fase"] == "caliente"]
    resumen = metricas.resumen([{k: v for k, v in f.items() if k not in {"caso_id", "repeticion"}} for f in calientes])
    fases = _fases_de(respuestas, {f["trace_id"] for f in calientes})
    por_etapa: dict[str, float] = {}
    for fase in fases:
        de = fase["de"] if fase["de"] not in (None, "None") else "raíz"
        clave = f'{de} → {fase["a"]}'
        por_etapa[clave] = por_etapa.get(clave, 0.0) + float(fase["latencia_ms"])
    etapa = max(por_etapa.items(), key=lambda par: par[1]) if por_etapa else None
    salida = {
        "run_id": run_id,
        "directorio": str(directorio).replace("\\", "/"),
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "version_codigo": _version() if raiz == RAIZ / "docs" / "evidencia" else "sin-git",
        "maquina": platform.platform(),
        "modo": "determinista",
        "cliente": "ClienteFalso",
        "clima": "pronostico_determinista",
        "dataset": "tests/eval_dataset.json",
        "n_solicitadas": total,
        "n_warmup": sum(f["fase"] == "warmup" for f in detalle),
        "n_medidas": len(calientes),
        "trace_id_ultimo": detalle[-1]["trace_id"] if detalle else "",
        "resumen": resumen,
        "por_etapa_ms": por_etapa,
        "etapa_mas_costosa": {"etapa": etapa[0], "latencia_total_ms": etapa[1]} if etapa else None,
        "linea_base_comparable": False,
    }
    ruta_calidad = RAIZ / "tests" / "resultado_validacion.json"
    if ruta_calidad.exists() and raiz == RAIZ / "docs" / "evidencia":
        calidad = json.loads(ruta_calidad.read_text(encoding="utf-8"))
        salida["calidad_lote_distinto"] = {
            "archivo": "tests/resultado_validacion.json",
            "conjunto": calidad.get("conjunto"),
            "n_ejecutados": calidad.get("n_ejecutados"),
            "tasa": calidad.get("tasa"),
            "nota": calidad.get("nota"),
        }
    (raiz / directorio / "lote.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return salida


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    run_id = f"ep3-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    casos = json.loads((RAIZ / "tests" / "eval_dataset.json").read_text(encoding="utf-8"))["casos"]
    agente = AgentePlanificador(
        llm=ClienteFalso(), trazador=Trazador(), proveedor_clima=pronostico_determinista
    )
    metricas.ARCHIVO_METRICAS = DESTINO
    salida = medir_lote(
        casos=casos, total=30, planificar=lambda *a, **k: inspect.unwrap(agente.planificar)(agente, *a, **k),
        destino=DESTINO, raiz=RAIZ / "docs" / "evidencia", run_id=run_id,
    )
    try:
        from app import _dashboard_html

        html = _dashboard_html(
            {
                "modo_ejecucion": "falso",
                "trace_id": salida["trace_id_ultimo"],
                "thread_id": "lote-ep3",
                "modelo": "ClienteFalso",
                "paquete_id": "",
            },
            [],
        )
        (RAIZ / "docs" / "evidencia" / salida["directorio"] / "dashboard.html").write_text(
            f'<h1>Lote {run_id} · captura del panel con filtros, n, unidades y lote</h1>'
            f'<p>Modo: determinista · ClienteFalso · clima stub · 30 peticiones (1 warm-up, '
            f'29 medidas). Esta captura es HTML del panel real en modo determinista; '
            f'no es una corrida Streamlit con Groq.</p>' + html,
            encoding="utf-8",
        )
    except Exception as exc:  # la captura es evidencia; su fallo no invalida la medición
        salida["dashboard"] = f"no disponible: {type(exc).__name__}"
    print(json.dumps(salida, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
