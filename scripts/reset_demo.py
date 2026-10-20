"""Deja el repo en estado limpio para repetir la demo de memoria y reserva.

Borra sesiones, reservas y trazas; limpia la coleccion `memoria` de Chroma.
No toca el corpus ni la coleccion `conocimiento`.
"""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _borrar(patron: str) -> int:
    n = 0
    for p in RAIZ.glob(patron):
        if p.is_file():
            p.unlink()
            n += 1
    return n


def _limpiar_chroma() -> None:
    try:
        import chromadb

        cliente = chromadb.PersistentClient(path=str(RAIZ / "chroma_db"))
        cliente.delete_collection("memoria")
    except Exception:
        pass


def main() -> None:
    sesiones = _borrar("memoria/sesiones.json")
    reservas = _borrar("data/reservas/*.json")
    trazas = _borrar("logs/trace.jsonl")
    _limpiar_chroma()
    print(f"Reset: {sesiones} sesiones, {reservas} reservas, {trazas} trazas; memoria Chroma limpia.")


if __name__ == "__main__":
    main()
