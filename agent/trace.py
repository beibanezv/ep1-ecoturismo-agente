"""Trazabilidad: cada paso del loop queda registrado en logs/trace.jsonl (requisito 5 del encargo)."""
import json
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from agent.seguridad import sanitizar_detalle

RAIZ = Path(__file__).resolve().parents[1]
DIR_LOGS = RAIZ / "logs"
ESQUEMA = "traza.v1"


class Trazador:
    def __init__(
        self,
        archivo: Path | None = None,
        *,
        reloj=None,
        trace_id: str | None = None,
        thread_id: str | None = None,
        operacion: str | None = None,
        modo: str | None = None,
    ):
        self.archivo = Path(archivo) if archivo else (DIR_LOGS / "trace.jsonl")
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        self._reloj = reloj or time.perf_counter
        self.esquema = ESQUEMA
        self.paso = 0
        self.trace_id = trace_id
        self.thread_id = thread_id
        self.operacion = operacion
        self.modo = modo
        self._pila_spans: list[str] = []

    def nueva_peticion(
        self, *, trace_id: str | None = None, thread_id: str | None = None,
        operacion: str | None = None, modo: str | None = None,
    ) -> str:
        """Empieza una petición: nuevo trace_id, thread_id estable si se reutiliza."""
        self.trace_id = trace_id or uuid.uuid4().hex
        self.thread_id = thread_id or self.thread_id or uuid.uuid4().hex
        self.operacion = operacion
        self.modo = modo
        self.paso = 0
        self._pila_spans = []
        return self.trace_id

    def _comunes(self) -> dict:
        claves = ("esquema", "trace_id", "thread_id", "operacion", "modo")
        return {k: getattr(self, k) for k in claves if getattr(self, k) is not None}

    def registrar(self, tipo: str, **detalle) -> dict:
        self.paso += 1
        ahora = datetime.now(timezone.utc)
        evento = {
            "paso": self.paso,
            "tipo": tipo,
            "hora_utc": ahora.isoformat(timespec="seconds"),
            "t_ms": time.time_ns() // 1_000_000,
            **self._comunes(),
            **sanitizar_detalle(detalle),
        }
        with self.archivo.open("a", encoding="utf-8") as f:
            f.write(json.dumps(evento, ensure_ascii=False) + "\n")
        return evento

    @contextmanager
    def span(self, nombre: str, **detalle) -> Iterator[dict]:
        """Mide una etapa con reloj inyectable; resultado y error se saneen."""
        span_id = uuid.uuid4().hex
        padre = self._pila_spans[-1] if self._pila_spans else None
        iniciado = self._reloj()
        evento: dict = {}
        self._pila_spans.append(span_id)
        try:
            yield evento
        except Exception as exc:
            evento["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            evento.update({
                "paso": self.paso + 1,
                "tipo": "span",
                "nombre": nombre,
                "span_id": span_id,
                "parent_span_id": padre,
                "duration_ms": round((self._reloj() - iniciado) * 1000, 2),
                "hora_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                **self._comunes(),
                **sanitizar_detalle(detalle),
                **sanitizar_detalle(evento),
            })
            self.paso += 1
            self._pila_spans.pop()
            with self.archivo.open("a", encoding="utf-8") as f:
                f.write(json.dumps(evento, ensure_ascii=False) + "\n")
