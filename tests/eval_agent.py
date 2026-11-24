"""Evals del agente: corre el dataset y reporta la meta de aciertos.

Uso:  python -m tests.eval_agent
"""
import os
import sys
from dataclasses import dataclass
import json
from pathlib import Path

# Evals deterministas con ClienteFalso: sin tracing LangSmith.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from agent.reasoning_loop import AgentePlanificador  # noqa: E402
from agent.llm_client import ClienteFalso, ClienteGroq  # noqa: E402
from agent.trace import Trazador  # noqa: E402

DATASET = RAIZ / "tests" / "eval_dataset.json"
VALIDACION = RAIZ / "tests" / "eval_validacion.json"
RESULTADO = RAIZ / "tests" / "resultado_evals.json"
TRACE_EVALS = RAIZ / "logs" / "trace_evals.jsonl"

CLIMA_BUENO = {
    "disponible": True,
    "temp_max_c": 18.0,
    "temp_min_c": 8.0,
    "precipitacion_mm": 1.0,
    "viento_max_kmh": 15.0,
    "codigo_clima": "parcialmente_nublado",
    "fuente": "stub-clima",
}


def clima_bueno(region, fecha):
    c = dict(CLIMA_BUENO)
    c["region"] = region
    c["fecha"] = fecha
    return c


def clima_adverso_los_lagos(region, fecha):
    c = clima_bueno(region, fecha)
    if region == "Los Lagos":
        c.update(
            temp_max_c=11.0,
            temp_min_c=4.0,
            precipitacion_mm=18.0,
            viento_max_kmh=52.0,
            codigo_clima="lluvia_intensa",
        )
    return c


def clima_desconocido(region, fecha):
    return {
        "disponible": False, "motivo": "sin datos climaticos para la fecha",
        "region": region, "fecha": fecha, "fuente": "stub-clima-desconocido",
    }


@dataclass
class Veredicto:
    id: str
    ok: bool
    fallos: list[str]
    grupo: str = ""
    llm_llamadas: int = 0


def informe_ejecucion(aciertos: int, veredictos: list[Veredicto], omitidos: list[str]) -> dict:
    """Denominador real: los omitidos nunca cuentan como aciertos."""
    ejecutados = len(veredictos)
    return {
        "ejecutados": ejecutados,
        "omitidos": len(omitidos),
        "ids_omitidos": omitidos,
        "aciertos": aciertos,
        "tasa": aciertos / ejecutados if ejecutados else 0.0,
        "denominador": f"{aciertos}/{ejecutados}",
    }


def _registrar_fallo(fallos, campo, esperado, obtenido):
    fallos.append(f"{campo}: esperado={esperado!r} obtenido={obtenido!r}")


def _revisar_caso(caso, respuesta):
    fallos = []
    esp = caso.get("esperado", {})
    if "paquete_id" in esp and respuesta.paquete_id != esp["paquete_id"]:
        _registrar_fallo(fallos, "paquete_id", esp["paquete_id"], respuesta.paquete_id)
    if "conflicto" in esp and respuesta.conflicto != esp["conflicto"]:
        _registrar_fallo(fallos, "conflicto", esp["conflicto"], respuesta.conflicto)
    if "replanificado" in esp and respuesta.replanificado != esp["replanificado"]:
        _registrar_fallo(fallos, "replanificado", esp["replanificado"], respuesta.replanificado)
    if "paquete_original_id" in esp and respuesta.paquete_original_id != esp["paquete_original_id"]:
        _registrar_fallo(fallos, "paquete_original_id", esp["paquete_original_id"], respuesta.paquete_original_id)
    if "detalle_conflicto_contiene" in esp:
        sub = esp["detalle_conflicto_contiene"]
        if sub not in (respuesta.detalle_conflicto or ""):
            _registrar_fallo(fallos, "detalle_conflicto_contiene", sub, respuesta.detalle_conflicto)
    if "detalle_conflicto" in esp and respuesta.detalle_conflicto != esp["detalle_conflicto"]:
        _registrar_fallo(fallos, "detalle_conflicto", esp["detalle_conflicto"], respuesta.detalle_conflicto)
    if "estado_verificacion" in esp and respuesta.estado_verificacion != esp["estado_verificacion"]:
        _registrar_fallo(fallos, "estado_verificacion", esp["estado_verificacion"], respuesta.estado_verificacion)
    for sub in esp.get("citas_contiene", []):
        if sub not in (respuesta.fuentes_citadas or []):
            _registrar_fallo(fallos, "citas_contiene", sub, respuesta.fuentes_citadas)
    return Veredicto(caso["id"], not fallos, fallos, caso.get("grupo", ""))


def _lineas(archivo: Path) -> list[str]:
    if not archivo.exists():
        return []
    return archivo.read_text(encoding="utf-8").splitlines()


def _llm_llamadas(archivo: Path, desde: int) -> int:
    return sum(
        1 for linea in _lineas(archivo)[desde:] if json.loads(linea).get("tipo") == "llm"
    )


def main() -> int:
    validacion = "--validacion" in sys.argv
    ruta = VALIDACION if validacion else DATASET
    dataset = json.loads(ruta.read_text(encoding="utf-8"))
    meta = dataset.get("meta", 0.85)
    trazador = Trazador(TRACE_EVALS)
    proveedores = {
        "bueno": clima_bueno,
        "adverso_los_lagos": clima_adverso_los_lagos,
        "desconocido": clima_desconocido,
    }
    groq = "--groq" in sys.argv
    llm = ClienteGroq() if groq else ClienteFalso()
    modo = "groq con clima simulado (no integracion real)" if groq else "simulado (ClienteFalso + clima stub)"
    print(f"LLM: {llm.modelo} | modo: {modo}")
    print("Repeticion: ClienteFalso mide reproducibilidad; un LLM real mediria consistencia. Una no demuestra la otra.")
    print("Este resultado no es calidad factual de Groq; la revision humana queda en docs/revision_humana_ep3.md.")
    agente = AgentePlanificador(llm=llm, trazador=trazador, proveedor_clima=proveedores["bueno"])

    aciertos = 0
    veredictos = []
    omitidos = []
    for caso in dataset["casos"]:
        if caso.get("solo_groq") and not groq:
            omitidos.append(caso["id"])
            continue
        agente.proveedor_clima = proveedores.get(caso.get("clima", "bueno"), clima_bueno)
        previas = len(_lineas(TRACE_EVALS))
        respuesta = agente.planificar(caso["consulta"], fecha=caso.get("fecha"))
        v = _revisar_caso(caso, respuesta)
        v.llm_llamadas = _llm_llamadas(TRACE_EVALS, previas)
        if "llm_llamadas" in caso.get("esperado", {}):
            esperadas = caso["esperado"]["llm_llamadas"]
            if v.llm_llamadas != esperadas:
                _registrar_fallo(v.fallos, "llm_llamadas", esperadas, v.llm_llamadas)
                v.ok = False
        veredictos.append(v)
        aciertos += 1 if v.ok else 0

    informe = informe_ejecucion(aciertos, veredictos, omitidos)
    print(
        f"Evals: {informe['denominador']} casos OK ({informe['tasa']:.0%}) | meta >= {meta:.0%} | "
        f"Omitidos (solo_groq): {informe['omitidos']}"
    )
    for v in veredictos:
        marca = "OK  " if v.ok else "FALLA"
        print(f"  [{marca}] {v.id} ({v.grupo or 'base'}) llm={v.llm_llamadas}")
        for f in v.fallos:
            print(f"         {f}")
    ERRORES = [{"id": v.id, "fallos": v.fallos} for v in veredictos if not v.ok]
    RESULTADO.write_text(
        json.dumps({
            "modo": modo, "cliente": llm.modelo, "clima": "stub",
            "conjunto": ruta.name, "version": dataset.get("version", "base"),
            "n_ejecutados": informe["ejecutados"], "n_omitidos": informe["omitidos"],
            "ids_omitidos": omitidos, "meta": meta, "tasa": round(informe["tasa"], 4),
            "denominador": informe["denominador"],
            "veredictos": [vars(v) for v in veredictos], "errores": ERRORES,
            "nota": "No es calidad factual de Groq; fidelidad/relevancia quedan pendientes de revision humana.",
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if informe["tasa"] < meta:
        print("Por debajo de la meta; los fallos quedan registrados, sin mover el umbral ni borrar casos.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
