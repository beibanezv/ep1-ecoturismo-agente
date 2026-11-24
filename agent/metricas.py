"""Observabilidad cuantitativa: latencia, errores y memoria pico del agente.

Complementa ``trace.py`` (qué pasó) con cuánto tardó, cuánto falló y cuánto
memoria consumió cada corrida. Sin dependencias nuevas: usa solo stdlib.
"""
from __future__ import annotations

import functools
import json
import math
import statistics
import time
import tracemalloc
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from agent.llm_client import ClienteFalso
from agent.seguridad import sanitizar_detalle

RAIZ = Path(__file__).resolve().parents[1]
ARCHIVO_METRICAS = RAIZ / "logs" / "metricas.jsonl"


def _persistir(medicion: dict, archivo: Path | None) -> None:
    destino = archivo or ARCHIVO_METRICAS
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("a", encoding="utf-8") as f:
        f.write(json.dumps(sanitizar_detalle(medicion), ensure_ascii=False) + "\n")


@contextmanager
def medir(
    operacion: str,
    archivo: Path | None = None,
    modo: str | None = None,
    fase: str | None = None,
) -> Iterator[dict]:
    """Mide una operación y deja el resultado en el dict que entrega al ``with``."""
    iniciado = time.perf_counter()
    empezo_trazado = not tracemalloc.is_tracing()
    if empezo_trazado:
        tracemalloc.start()
    medicion = {
        "operacion": operacion,
        "modo": modo,
        "fase": fase,
        "latencia_ms": 0.0,
        "error": None,
        "memoria_pico_kb": 0.0,
    }
    try:
        yield medicion
    except Exception as exc:
        medicion["error"] = sanitizar_detalle(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        medicion["latencia_ms"] = round((time.perf_counter() - iniciado) * 1000, 2)
        _, pico = tracemalloc.get_traced_memory()
        medicion["memoria_pico_kb"] = round(pico / 1024, 1)
        if empezo_trazado:
            tracemalloc.stop()
        _persistir(medicion, archivo)


def medir_llamada(operacion: str, modo: str | None = None, fase: str | None = None):
    """Decorador: mide cada llamada y la persiste en logs/metricas.jsonl."""

    def decorador(func):
        @functools.wraps(func)
        def envolvente(*args, **kwargs):
            agente = args[0] if args else None
            cliente = getattr(agente, "llm", None)
            etiqueta = modo or (
                "determinista" if isinstance(cliente, ClienteFalso) else "groq"
            )
            with medir(operacion, modo=etiqueta, fase=fase or operacion):
                return func(*args, **kwargs)

        return envolvente

    return decorador


def fases_desde_trace(eventos: list[dict]) -> list[dict]:
    """Duraciones reales de spans. Sin spans no hay N/D disfrazada de medición."""
    return [
        {
            "de": e.get("de"),
            "a": e.get("a", e.get("nombre")),
            "latencia_ms": e["duration_ms"],
        }
        for e in eventos
        if e.get("tipo") == "span" and e.get("duration_ms") is not None
    ]


def _percentil(valores: list[float], fraccion: float) -> float:
    """Percentil por rango más cercano (nearest-rank)."""
    ordenados = sorted(valores)
    indice = min(len(ordenados) - 1, math.ceil(fraccion * len(ordenados)) - 1)
    return ordenados[indice]


def resumen(mediciones: list[dict]) -> dict:
    """Agrega latencia (media/p50/p95/máx), errores, degradaciones y pico Python."""
    if not mediciones:
        return {}
    latencias = [m["latencia_ms"] for m in mediciones]
    p50 = round(statistics.median(latencias), 2)
    p95 = round(_percentil(latencias, 0.95), 2)
    return {
        "n": len(mediciones),
        "latencia_media_ms": round(statistics.mean(latencias), 2),
        "latencia_p50_ms": p50,
        "latencia_p95_ms": p95,
        "p50": p50,
        "p95": p95,
        "latencia_max_ms": max(latencias),
        "tasa_error": round(sum(bool(m.get("error")) for m in mediciones) / len(mediciones), 3),
        "errores_tecnicos": sum(bool(m.get("error")) for m in mediciones),
        "degradaciones": sum(bool(m.get("degradado")) for m in mediciones),
        "tokens_entrada": sum(m.get("tokens_entrada") or 0 for m in mediciones),
        "tokens_salida": sum(m.get("tokens_salida") or 0 for m in mediciones),
        "periodo": {"desde": min(latencias), "hasta": max(latencias)},
        "memoria_pico_kb": max(m.get("memoria_pico_kb", 0) for m in mediciones),
    }


def leer_metricas(archivo: Path | None = None) -> list[dict]:
    """Lee el JSONL de métricas; devuelve [] si aún no existe."""
    return leer_metricas_detallado(archivo)["registros"]


def leer_metricas_detallado(archivo: Path | None = None) -> dict:
    """Lee métricas sin romperse ante líneas corruptas; informa su número."""
    origen = archivo or ARCHIVO_METRICAS
    registros: list[dict] = []
    ignoradas: list[int] = []
    if not origen.exists():
        return {"registros": registros, "ignoradas": ignoradas}
    with origen.open(encoding="utf-8") as f:
        for numero, linea in enumerate(f, 1):
            if not linea.strip():
                continue
            try:
                registro = json.loads(linea)
            except (ValueError, TypeError):
                ignoradas.append(numero)
                continue
            if isinstance(registro, dict):
                registros.append(registro)
            else:
                ignoradas.append(numero)
    return {"registros": registros, "ignoradas": ignoradas}


_CAMPOS_EXPLICITOS = ("modo", "trace_id")


def filtrar_mediciones(
    datos: list[dict],
    *,
    modo: str | None = None,
    operacion: str | None = None,
    trace_id: str | None = None,
    sesion_id: str | None = None,
) -> dict:
    """Separa la corrida pedida de registros legados y de otras operaciones."""
    filtros = {"modo": modo, "operacion": operacion, "trace_id": trace_id, "sesion_id": sesion_id}
    seleccionadas: list[dict] = []
    legado: list[dict] = []
    ignoradas: list[dict] = []
    for registro in datos:
        if any(registro.get(campo) is None for campo in _CAMPOS_EXPLICITOS):
            legado.append(registro)
            continue
        if all(valor is None or registro.get(clave) == valor for clave, valor in filtros.items()):
            seleccionadas.append(registro)
        else:
            ignoradas.append(registro)
    return {"seleccionadas": seleccionadas, "legado": legado, "ignoradas": ignoradas}
