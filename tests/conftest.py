"""Aislamiento de la suite offline (T00).

Los tests unitarios no deben escribir en `logs/`, `memoria/` ni
`data/reservas/`, ni tocar Groq/SMTP/Open-Meteo. Las integraciones
autorizadas se marcan con `@pytest.mark.integracion` y salen de estas
restricciones.
"""
import os
import socket
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]

# Los tests usan ClienteFalso: tracing LangSmith desactivado para que la suite
# sea rapida, offline y no contamine el proyecto de observabilidad.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
# Los embeddings ya estan cacheados: HF no debe consultar el hub en la suite
# offline (las integraciones autorizadas pueden sobreescribir este flag).
os.environ["HF_HUB_OFFLINE"] = "1"

sys.path.insert(0, str(RAIZ))


class LlamadaDeRedNoPermitida(RuntimeError):
    """Un test unitario intento una salida real a red/SMTP."""

    def __init__(self, destino: str):
        super().__init__(
            f"Llamada no permitida en la suite offline: {destino}. "
            "Marca el test con @pytest.mark.integracion si es una prueba autorizada."
        )


def _bloquear(destino: str):
    def _falla(*args, **kwargs):
        raise LlamadaDeRedNoPermitida(destino)

    return _falla


class _ColeccionMemoriaRAM:
    """Doble minimo: evita construir el modelo de embeddings en tests unitarios."""

    def __init__(self):
        self.datos: dict = {}

    def upsert(self, ids, documents, metadatas):
        for id_, doc, meta in zip(ids, documents, metadatas):
            self.datos[id_] = (doc, meta)

    def query(self, query_texts, n_results, where, include):
        return {"documents": [[]], "metadatas": [[]], "distances": [[]]}


@pytest.fixture(autouse=True)
def aislar_suite_offline(tmp_path, monkeypatch, request):
    """Redirige escrituras a tmp_path y bloquea red salvo en integraciones."""
    if "integracion" in request.keywords:
        yield
        return

    from agent import metricas, memoria, trace
    from tools import correo, reserva
    import requests

    # Los modulos leen el global al llamar: parchear ahi, no en la definicion.
    monkeypatch.setattr(metricas, "ARCHIVO_METRICAS", tmp_path / "metricas.jsonl")
    monkeypatch.setattr(trace, "DIR_LOGS", tmp_path / "logs")
    monkeypatch.setattr(memoria, "ARCHIVO_SESIONES", tmp_path / "sesiones.json")
    monkeypatch.setattr(memoria, "DIR_CHROMA", tmp_path / "chroma")
    monkeypatch.setattr(reserva, "DIR_RESERVAS", tmp_path / "reservas")

    def _coleccion_ram(self):
        if not hasattr(self, "_col_ram"):
            self._col_ram = _ColeccionMemoriaRAM()
        return self._col_ram

    monkeypatch.setattr(memoria.MemoriaAgente, "_coleccion", _coleccion_ram)

    # Red: socket es el ultimo recurso; requests/SMTP/Groq fallan antes con
    # un mensaje entendible. Los clientes lazy importan dentro del metodo.
    monkeypatch.setattr(socket.socket, "connect", _bloquear("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", _bloquear("socket.connect_ex"))
    monkeypatch.setattr(requests, "get", _bloquear("requests.get"))
    monkeypatch.setattr(requests, "post", _bloquear("requests.post"))
    monkeypatch.setattr(correo.smtplib, "SMTP_SSL", _bloquear("SMTP_SSL"))
    try:
        import groq

        monkeypatch.setattr(groq, "Groq", _bloquear("groq.Groq"), raising=False)
    except ImportError:
        pass
    try:
        import langchain_groq

        monkeypatch.setattr(
            langchain_groq, "ChatGroq", _bloquear("ChatGroq"), raising=False
        )
    except ImportError:
        pass

    yield
