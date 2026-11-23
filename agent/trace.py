"""Trazabilidad: cada paso del loop queda registrado en logs/trace.jsonl (requisito 5 del encargo)."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from agent.seguridad import sanitizar_detalle

RAIZ = Path(__file__).resolve().parents[1]
DIR_LOGS = RAIZ / "logs"


class Trazador:
    def __init__(self, archivo: Path | None = None):
        self.archivo = archivo or (DIR_LOGS / "trace.jsonl")
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        self.paso = 0

    def registrar(self, tipo: str, **detalle) -> dict:
        self.paso += 1
        ahora = datetime.now(timezone.utc)
        evento = {
            "paso": self.paso,
            "tipo": tipo,
            "hora_utc": ahora.isoformat(timespec="seconds"),
            "t_ms": time.time_ns() // 1_000_000,
            **sanitizar_detalle(detalle),
        }
        with self.archivo.open("a", encoding="utf-8") as f:
            f.write(json.dumps(evento, ensure_ascii=False) + "\n")
        return evento
