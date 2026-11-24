import os

import pytest

from agent.observabilidad import init_langsmith


@pytest.mark.parametrize(
    "flag,key,esperado",
    [(None, "clave-prueba", False), ("false", "clave-prueba", False),
     ("true", "", False), ("true", "clave-prueba", True)],
)
def test_tracing_exige_opt_in_y_clave(monkeypatch, flag, key, esperado):
    for nombre in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGSMITH_API_KEY",
                   "LANGCHAIN_API_KEY"):
        monkeypatch.delenv(nombre, raising=False)
    if flag is not None:
        monkeypatch.setenv("LANGSMITH_TRACING", flag)
    monkeypatch.setenv("LANGSMITH_API_KEY", key)
    assert init_langsmith() is esperado
    assert os.environ["LANGCHAIN_TRACING_V2"] == str(esperado).lower()
    assert os.environ["LANGSMITH_TRACING"] == str(esperado).lower()


def test_false_desactiva_tambien_flag_legacy_previamente_activo(monkeypatch):
    monkeypatch.setenv("LANGSMITH_API_KEY", "clave-prueba")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    assert init_langsmith() is False
    assert os.environ["LANGCHAIN_TRACING_V2"] == "false"
