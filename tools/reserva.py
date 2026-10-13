"""Tool de escritura (IE1, P0): registra la reserva del itinerario elegido.

Es la pata "escritura" que faltaba: hasta ahora todo eran tools de
consulta (clima, senderos, guia). Escribe un JSON en `data/reservas/`
y nunca inventa: valida paquete y fecha ISO antes de escribir.
"""
import datetime
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DIR_PAQUETES = RAIZ / "data" / "internal" / "paquetes"
DIR_RESERVAS = RAIZ / "data" / "reservas"
NOMBRE_FUENTE = "reservas.json (escritura)"


def _validar_fecha(fecha_iso: str) -> str:
    try:
        datetime.date.fromisoformat(fecha_iso)
    except ValueError as e:
        raise ValueError(
            f"fecha invalida: '{fecha_iso}'. Usa formato ISO YYYY-MM-DD."
        ) from e
    return fecha_iso


def crear_reserva(
    paquete_id: str, fecha_iso: str, cliente: str = "sin-nombre"
) -> dict:
    """Crea `data/reservas/<paquete>_<fecha>_<cliente>.json`. Retorna el dict."""
    if not paquete_id:
        raise ValueError("paquete_id es obligatorio para reservar.")
    _validar_fecha(fecha_iso)
    archivos = sorted(DIR_PAQUETES.glob(f"{paquete_id}-*.json"))
    if not archivos:
        raise ValueError(f"paquete inexistente: {paquete_id}")
    paquete = json.loads(archivos[0].read_text(encoding="utf-8"))
    seguro = "".join(c if c.isalnum() or c in "-_" else "_" for c in cliente)[:40]
    DIR_RESERVAS.mkdir(parents=True, exist_ok=True)
    ruta = DIR_RESERVAS / f"{paquete_id}_{fecha_iso}_{seguro or 'sin-nombre'}.json"
    reserva = {
        "paquete_id": paquete_id,
        "paquete_nombre": paquete.get("nombre"),
        "fecha": fecha_iso,
        "cliente": cliente,
        "guia_asignado": paquete.get("guia_asignado"),
        "region": paquete.get("region"),
        "fuente": NOMBRE_FUENTE,
    }
    ruta.write_text(json.dumps(reserva, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ruta": str(ruta), "reserva": reserva}


def describir_reserva(resultado: dict) -> str:
    r = resultado["reserva"]
    return (
        f"Reserva registrada: {r['paquete_id']} ({r['paquete_nombre']}) "
        f"el {r['fecha']} para {r['cliente']} ({NOMBRE_FUENTE})."
    )
