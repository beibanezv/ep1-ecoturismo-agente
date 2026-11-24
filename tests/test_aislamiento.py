"""T00: la suite offline no escribe en el proyecto ni usa red real."""
from __future__ import annotations

from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
RUTAS_REALES = (
    RAIZ / "logs" / "metricas.jsonl",
    RAIZ / "logs" / "trace.jsonl",
    RAIZ / "memoria" / "sesiones.json",
    RAIZ / "data" / "reservas",
)


def _huella(ruta: Path):
    """Tamano/mtime o cantidad de archivos; nunca lee contenido privado."""
    if not ruta.exists():
        return None
    if ruta.is_dir():
        return (len(list(ruta.iterdir())),)
    estado = ruta.stat()
    return (estado.st_size, estado.st_mtime_ns)


def test_unitarios_no_escriben_en_rutas_del_proyecto(tmp_path, monkeypatch):
    from agent.memoria import MemoriaAgente
    from agent.metricas import medir
    from agent.trace import Trazador
    from tools.reserva import crear_reserva

    # La memoria vectorial se prueba aparte (integracion): aqui solo importa
    # que el buffer JSON, metricas, traza y reservas caigan en tmp_path.
    monkeypatch.setattr(MemoriaAgente, "_coleccion", lambda self: None)
    antes = [_huella(r) for r in RUTAS_REALES]

    memoria = MemoriaAgente()
    memoria.registrar_turno(
        "T_AISLAMIENTO", "pedido sintetico", "2027-01-15", "PAQ-001", False, False
    )
    with medir("prueba_aislamiento"):
        pass
    Trazador().registrar("prueba_aislamiento", dato="sintetico")
    crear_reserva("PAQ-001", "2027-01-15", "aislamiento_test")

    assert [_huella(r) for r in RUTAS_REALES] == antes
    assert (tmp_path / "metricas.jsonl").exists()
    assert (tmp_path / "logs" / "trace.jsonl").exists()
    assert (tmp_path / "sesiones.json").exists()
    assert (tmp_path / "reservas").exists()


def test_trazador_acepta_ruta_como_texto(tmp_path):
    """app.py pasa resultado['trace'] como str al reservar; debe normalizarse."""
    from agent.trace import Trazador

    ruta = str(tmp_path / "traza" / "reserva.jsonl")
    trazador = Trazador(ruta)
    trazador.registrar("reserva", paquete_id="PAQ-001")

    assert trazador.archivo == Path(ruta)
    assert Path(ruta).exists()


def test_red_y_smtp_bloqueados_en_suite_offline():
    from conftest import LlamadaDeRedNoPermitida
    import requests
    from tools import correo

    with pytest.raises(LlamadaDeRedNoPermitida, match="offline"):
        requests.get("https://ejemplo.invalido")
    with pytest.raises(LlamadaDeRedNoPermitida, match="offline"):
        correo.smtplib.SMTP_SSL("smtp.ejemplo.invalido", 465)
