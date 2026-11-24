"""Observabilidad opcional con LangSmith (sin romper tests si no hay key).

Activa con .env:
    LANGSMITH_TRACING=true
    LANGSMITH_API_KEY=lsv2_...
    LANGSMITH_PROJECT=ep1-ecoturismo
"""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")


def init_langsmith() -> bool:
    """Tracing externo opt-in: requiere flag explícito y clave, sin probarla por red."""
    flag = os.getenv("LANGSMITH_TRACING", os.getenv("LANGCHAIN_TRACING_V2", "false"))
    activo = flag.strip().lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))
    os.environ["LANGSMITH_TRACING"] = str(activo).lower()
    os.environ["LANGCHAIN_TRACING_V2"] = str(activo).lower()
    os.environ["LANGCHAIN_PROJECT"] = os.getenv(
        "LANGSMITH_PROJECT", "ep1-ecoturismo"
    )
    return activo


def traceable(nombre: str):
    """Decorador @traceable de LangSmith si está instalado; si no, no-op."""
    try:
        from langsmith import traceable as _traceable

        return _traceable(name=nombre)
    except ImportError:
        def _noop(fn):
            return fn

        return _noop
