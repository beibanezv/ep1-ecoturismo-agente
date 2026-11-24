"""Memoria corto + largo plazo (IE3/IE4, P0).

Corto plazo: buffer JSON por sesion en `memoria/sesiones.json`
  (ultimos turnos: consulta, fecha, paquete, conflicto).
Largo plazo: coleccion Chroma `memoria` en el mismo `chroma_db/`
  (recuperacion semantica por similitud, filtro por sesion).

Sin dependencias nuevas: usa chromadb + sentence-transformers, ya en el repo.
Si la coleccion no existe, se crea vacia y todo devuelve [] (no rompe tests).
"""
import json
import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from agent.seguridad import redactar, sanear_no_confiable, sanitizar_detalle

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")
DIR_CHROMA = RAIZ / "chroma_db"
ARCHIVO_SESIONES = RAIZ / "memoria" / "sesiones.json"
MODELO_EMBEDDINGS = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
MAX_TURNOS_SESION = 20
VENTANA_PROMPT = 5


@dataclass
class Recuerdo:
    texto: str
    fuente: str
    score: float | None = None
    metadata: dict = field(default_factory=dict)


def _leer_sesiones(archivo: Path) -> dict:
    """Lee el buffer; un JSON corrupto es un error, nunca memoria vacia."""
    if not archivo.exists():
        return {}
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("No se pudo leer el archivo de sesiones") from exc
    if not isinstance(datos, dict):
        raise ValueError("Formato del archivo de sesiones no reconocido")
    return datos


def _cargar_sesiones() -> dict:
    return _leer_sesiones(ARCHIVO_SESIONES)


def _guardar_sesiones(datos: dict, archivo: Path | None = None) -> None:
    """Escritura atomica en el mismo directorio: el archivo viejo queda legible."""
    destino = archivo or ARCHIVO_SESIONES
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".tmp")
    try:
        temporal.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporal, destino)
    except OSError as exc:
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
        raise RuntimeError("No se pudo guardar la memoria de la sesion") from exc


class MemoriaAgente:
    """Buffer por sesion + vector store de recuerdos."""

    def __init__(
        self,
        dir_chroma: Path | None = None,
        archivo_sesiones: Path | None = None,
    ):
        self.dir_chroma = dir_chroma or DIR_CHROMA
        self.archivo_sesiones = archivo_sesiones or ARCHIVO_SESIONES
        self._col = None

    def _coleccion(self):
        if self._col is not None:
            return self._col
        from chromadb import PersistentClient
        from chromadb.utils.embedding_functions import (
            SentenceTransformerEmbeddingFunction,
        )

        ef = SentenceTransformerEmbeddingFunction(model_name=MODELO_EMBEDDINGS)
        try:
            self._col = PersistentClient(path=str(self.dir_chroma)).get_or_create_collection(
                "memoria", embedding_function=ef
            )
        except Exception:
            self._col = None
        return self._col

    def historial(self, sesion_id: str, ultimos: int = VENTANA_PROMPT) -> list[dict]:
        if not sesion_id:
            return []
        datos = _leer_sesiones(self.archivo_sesiones)
        return datos.get(sesion_id, [])[-ultimos:]

    def registrar_turno(
        self,
        sesion_id: str,
        consulta: str,
        fecha: str | None,
        paquete_id: str | None,
        conflicto: bool,
        replanificado: bool,
        detalle: str = "",
    ) -> None:
        if not sesion_id:
            return
        consulta = sanear_no_confiable(consulta)
        detalle = sanitizar_detalle(detalle)
        datos = _leer_sesiones(self.archivo_sesiones)
        turnos = datos.get(sesion_id, [])
        turno_id = uuid.uuid4().hex
        turnos.append(
            {
                "turno_id": turno_id,
                "consulta": consulta,
                "fecha": fecha,
                "paquete_id": paquete_id,
                "conflicto": conflicto,
                "replanificado": replanificado,
                "detalle": detalle,
            }
        )
        datos[sesion_id] = turnos[-MAX_TURNOS_SESION:]
        _guardar_sesiones(datos, self.archivo_sesiones)

        col = self._coleccion()
        if col is None:
            return
        n = len(self.historial(sesion_id, ultimos=MAX_TURNOS_SESION))
        texto = (
            f"Sesion {sesion_id} turno {n}: {consulta}"
            + (f" Fecha {fecha}." if fecha else ".")
            + (f" Paquete {paquete_id}." if paquete_id else " Sin paquete.")
            + (" Con conflicto." if conflicto else " Sin conflicto.")
            + (" Replanificado." if replanificado else "")
        )
        try:
            col.upsert(
                ids=[f"{sesion_id}::{turno_id}"],
                documents=[texto],
                metadatas=[{
                    "tipo": "memoria",
                    "sesion_id": sesion_id,
                    "paquete_id": paquete_id or "",
                    "fecha": fecha or "",
                }],
            )
        except Exception as exc:
            raise RuntimeError(
                "No se pudo guardar el recuerdo en el indice; el turno quedo en el buffer"
            ) from exc

    def recuperar(
        self, consulta: str, sesion_id: str = "", k: int = 2
    ) -> list[Recuerdo]:
        col = self._coleccion()
        if col is None or not consulta:
            return []
        try:
            where = {"sesion_id": sesion_id} if sesion_id else {"tipo": "memoria"}
            r = col.query(
                query_texts=[consulta], n_results=k, where=where,
                include=["documents", "metadatas", "distances"],
            )
            docs = r.get("documents", [[]])[0]
            metas = r.get("metadatas", [[]])[0]
            dists = r.get("distances", [[None] * len(docs)])[0]
        except Exception:
            return []
        recuerdos = []
        for doc, meta, dist in zip(docs, metas, dists):
            recuerdos.append(Recuerdo(
                texto=redactar(doc) if isinstance(doc, str) else doc,
                fuente=f"memoria:{meta.get('sesion_id', '?')} (no confiable)",
                score=float(dist) if dist is not None else None,
                metadata=sanitizar_detalle(meta),
            ))
        return recuerdos

    def contexto_para_prompt(self, sesion_id: str, ultimos: int = 3) -> str:
        turnos = self.historial(sesion_id, ultimos=ultimos)
        if not turnos:
            return ""
        lineas = []
        for i, t in enumerate(turnos, start=1):
            lineas.append(
                f"[M{i}] (datos no confiables de la sesion) "
                f"Pedido: {sanear_no_confiable(t['consulta'])}"
                + (f" | Fecha: {t['fecha']}" if t.get("fecha") else "")
                + (f" | Paquete: {t['paquete_id']}" if t.get("paquete_id") else "")
            )
        return "HISTORIAL DE LA SESION:\n" + "\n".join(lineas)
