"""Tool de escritura (IE1, P0): registra la reserva del itinerario elegido.

Es la pata "escritura" que faltaba: hasta ahora todo eran tools de
consulta (clima, senderos, guia). Escribe un JSON en `data/reservas/`
y nunca inventa: valida paquete y fecha ISO antes de escribir.
"""
import hashlib
import json
from pathlib import Path

from agent.seguridad import validar_fecha, validar_paquete_id

RAIZ = Path(__file__).resolve().parents[1]
DIR_PAQUETES = RAIZ / "data" / "internal" / "paquetes"
DIR_RESERVAS = RAIZ / "data" / "reservas"
NOMBRE_FUENTE = "reservas.json (escritura)"


def _validar_fecha(fecha_iso: str) -> str:
    return validar_fecha(fecha_iso)


def _validar_cliente(cliente: str) -> str:
    """Frontera de escritura: rechaza nombres vacíos, largos o con controles."""
    cliente = (cliente or "").strip()
    if not cliente or len(cliente) > 80 or any(ord(c) < 32 or ord(c) == 127 for c in cliente):
        raise ValueError("cliente vacío, con controles o de más de 80 caracteres")
    return cliente


def crear_reserva(
    paquete_id: str, fecha_iso: str, cliente: str = "sin-nombre"
) -> dict:
    """Registra una solicitud pendiente; nunca afirma cupo ni reserva definitiva."""
    validar_paquete_id(paquete_id)
    _validar_fecha(fecha_iso)
    cliente = _validar_cliente(cliente)
    archivos = sorted(DIR_PAQUETES.glob(f"{paquete_id}-*.json"))
    if not archivos:
        raise ValueError(f"paquete inexistente: {paquete_id}")
    paquete = json.loads(archivos[0].read_text(encoding="utf-8"))
    normalizado = " ".join(cliente.casefold().split())
    clave = hashlib.sha256(
        f"{paquete_id}|{fecha_iso}|{normalizado}".encode("utf-8")
    ).hexdigest()[:16]
    DIR_RESERVAS.mkdir(parents=True, exist_ok=True)
    ruta = DIR_RESERVAS / f"{paquete_id}_{fecha_iso}_{clave}.json"
    if ruta.exists():
        anterior = json.loads(ruta.read_text(encoding="utf-8"))
        if (
            anterior.get("paquete_id") != paquete_id
            or anterior.get("fecha") != fecha_iso
            or " ".join(str(anterior.get("cliente") or "").casefold().split()) != normalizado
        ):
            # La clave es del triple; si el archivo dice otro triple, no se toca.
            raise ValueError("la clave corresponde a otro cliente; no se sobrescribe")
        return {"ruta": str(ruta), "reserva": anterior, "duplicado": True}
    reserva = {
        "paquete_id": paquete_id,
        "paquete_nombre": paquete.get("nombre"),
        "fecha": fecha_iso,
        "cliente": cliente,
        "guia_en_agenda": paquete.get("guia_asignado"),
        "region": paquete.get("region"),
        "estado": "solicitud_pendiente",
        "fuente": NOMBRE_FUENTE,
    }
    ruta.write_text(json.dumps(reserva, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ruta": str(ruta), "reserva": reserva, "duplicado": False}


def describir_reserva(resultado: dict) -> str:
    r = resultado["reserva"]
    return (
        "Solicitud pendiente registrada (no confirma cupos ni guía asignado): "
        f"{r['paquete_id']} ({r['paquete_nombre']}) "
        f"el {r['fecha']} para {r['cliente']} ({NOMBRE_FUENTE})."
    )
