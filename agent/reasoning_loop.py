"""Loop razonamiento-accion (D8): recuperar -> verificar senderos/guia/clima ->
replanificar si hay conflicto -> responder.

Fase 4: ante conflicto, el Replanificador busca una alternativa viable
(senderos, guia, clima, temporada); si la encuentra, responde recomendando
el cambio con SISTEMA_REPLAN; si no, responde con honestidad informativa.
Cada paso queda registrado via Trazador en logs/trace.jsonl.
"""
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from agent.llm_client import ClienteGroq, ClienteLLM
from agent.metricas import medir_llamada
from agent.memoria import MemoriaAgente
from agent.observabilidad import traceable
from agent.prompts import (
    FRASE_SIN_DATOS,
    MARCADOR_SIN_COBERTURA,
    SISTEMA_BASE,
    SISTEMA_CONSULTA,
    SISTEMA_REPLAN,
    armar_usuario,
)
from agent.retriever import Fragmento, Recuperador
from agent.trace import Trazador
from tools.guia_disponibilidad import NOMBRE_FUENTE as FUENTE_GUIAS
from tools.guia_disponibilidad import consultar_guia, describir_disponibilidad
from tools.replanner import Replanificador, mes_de_fecha
from tools.trail_status import NOMBRE_FUENTE as FUENTE_SENDEROS
from tools.trail_status import describir_estado, estado_sendero
from tools.weather import NOMBRE_FUENTE as FUENTE_CLIMA
from tools.weather import describir_pronostico, es_conflicto_climatico, pronostico

RAIZ = Path(__file__).resolve().parents[1]
DIR_PAQUETES = RAIZ / "data" / "internal" / "paquetes"
REGEX_CITAS = re.compile(r"\[([FT][^\]]{0,40})\]")
REGEX_MARCADOR = re.compile(r"\[SIN_COBERTURA\]\s*[:\-–—]?\s*")


def _sin_tildes(texto: str) -> str:
    """Normaliza para comparar la frase de negacion del LLM sin tildes ni mayusculas."""
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c)
    ).lower()


def _rechazo_del_texto(texto: str, paquete_id: str | None) -> bool:
    """Distinguye un veto real de la regla 3 de una cita del paquete ya validado."""
    if MARCADOR_SIN_COBERTURA in texto:
        return True
    if _sin_tildes(FRASE_SIN_DATOS) in _sin_tildes(texto):
        if paquete_id and re.search(r"PAQ\D{0,3}" + re.escape(paquete_id[-3:]), texto):
            return False
        return True
    return False


def _region_de_consulta(texto: str) -> str | None:
    normalizado = _sin_tildes(texto)
    for alias, region in ALIAS_REGION.items():
        if _sin_tildes(alias) in normalizado:
            return region
    return None


def _filtro_paquetes(region: str | None) -> dict:
    if region:
        return {"$and": [{"tipo": "paquete"}, {"region": region}]}
    return {"tipo": "paquete"}


# Puerta fuera-de-dominio (D11): si ni el mejor fragmento se parece a la
# consulta, no se queman tools ni LLM; se redirige al ambito de la agencia.
# Calibrado 2026-09-11: 12 consultas validas con top-1 <= 0.38, 6 fuera de
# dominio con top-1 >= 0.72. Umbral 0.55 deja margen amplio a ambos lados.
UMBRAL_FUERA_DE_DOMINIO = 0.55

ALIAS_REGION = {
    "corcovado": "Los Lagos",
    "chiloe": "Los Lagos",
    "punihuil": "Los Lagos",
    "puerto montt": "Los Lagos",
    "los lagos": "Los Lagos",
    "torres del paine": "Magallanes",
    "magallanes": "Magallanes",
    "paine": "Magallanes",
    "pucon": "Araucanía",
    "araucania": "Araucanía",
    "conguillio": "Araucanía",
    "aysen": "Aysén",
}

TEXTO_FUERA_DE_DOMINIO = (
    "Solo puedo ayudar con itinerarios de ecoturismo en el sur de Chile "
    "(kayak, trekking, ciclismo, fauna). No puedo responder consultas fuera de "
    "ese alcance. Prueba con: '¿Que paquetes hay para kayak?', "
    "'¿Que incluye PAQ-003?', '¿Tienen alternativa si el sendero esta cerrado?'."
)


@dataclass
class PlanRespuesta:
    texto: str
    paquete_id: str | None
    conflicto: bool
    detalle_conflicto: str
    fuentes_citadas: list[str] = field(default_factory=list)
    archivo_trace: str = ""
    replanificado: bool = False
    paquete_original_id: str | None = None
    modo: str = "plan"


class AgentePlanificador:
    def __init__(
        self,
        llm: ClienteLLM | None = None,
        trazador: Trazador | None = None,
        proveedor_clima=pronostico,
        k: int = 5,
        memoria: MemoriaAgente | None = None,
    ):
        self.llm = llm or ClienteGroq()
        self.trazador = trazador or Trazador()
        self.proveedor_clima = proveedor_clima
        self.recuperador = Recuperador()
        self.k = k
        self.memoria = memoria or MemoriaAgente()

    def _cargar_paquete(self, paquete_id: str) -> dict | None:
        archivos = sorted(DIR_PAQUETES.glob(f"{paquete_id}-*.json"))
        if not archivos:
            return None
        return json.loads(archivos[0].read_text(encoding="utf-8"))

    def _verificar_guia(self, paquete: dict, fecha: str, herramientas: list, conflictos: list) -> None:
        r = consultar_guia(paquete["guia_asignado"], fecha)
        self.trazador.registrar(
            "herramienta", herramienta="consultar_guia",
            entrada=paquete["guia_asignado"], salida=r["disponible"],
        )
        herramientas.append((FUENTE_GUIAS, describir_disponibilidad(r)))
        if not r["disponible"]:
            conflictos.append(f"guia no disponible: {r.get('motivo')}")

    def _extraer_fuentes(self, respuesta: str, fragmentos: list[Fragmento], herramientas: list) -> list[str]:
        fuentes: list[str] = []
        # Groq a veces inserta caracteres de ancho cero o corchetes CJK.
        limpia = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", respuesta)
        limpia = limpia.replace("【", "[").replace("】", "]")
        for bloque in REGEX_CITAS.findall(limpia):
            for letra, numero in re.findall(r"([FT])\s*(\d+)", bloque):
                n = int(numero)
                if letra == "F" and 1 <= n <= len(fragmentos):
                    fuente = fragmentos[n - 1].fuente
                elif letra == "T" and 1 <= n <= len(herramientas):
                    fuente = herramientas[n - 1][0]
                else:
                    continue
                if fuente not in fuentes:
                    fuentes.append(fuente)
        return fuentes

    def _responder(self, sistema: str, consulta: str, fecha: str | None, fragmentos: list[Fragmento], herramientas: list, detalle: str, paquete_id: str | None, paquete_original_id: str | None, replanificado: bool, modo: str = "plan", tarea: str | None = None, on_chunk=None) -> PlanRespuesta:
        pedido = consulta + (f" Fecha del viaje: {fecha}." if fecha else "")
        usuario = armar_usuario(pedido, fragmentos, herramientas or None, tarea=tarea)
        respuesta = self.llm.completar(sistema, usuario, on_chunk=on_chunk)
        rechazo = _rechazo_del_texto(respuesta.texto, paquete_id)
        texto = REGEX_MARCADOR.sub("", respuesta.texto).strip()
        detalle_respuesta = detalle
        if rechazo:
            # El LLM nego el pedido (regla 3/8): ningun paquete es reservable,
            # tampoco en las ramas de replan y consulta, que fijaban el id antes
            # de leer la respuesta. Sin esto la UI habilita "Registrar reserva"
            # sobre un paquete que el propio agente acaba de rechazar.
            paquete_id = None
            if not detalle or detalle == "sin conflictos":
                detalle_respuesta = "rechazo_del_llm"
        fuentes = self._extraer_fuentes(texto, fragmentos, herramientas)
        conflicto = bool(detalle_respuesta and detalle_respuesta != "sin conflictos")
        self.trazador.registrar(
            "respuesta_final",
            paquete_id=paquete_id,
            replanificado=replanificado,
            conflicto=conflicto,
            detalle_conflicto=detalle_respuesta,
            fuentes_citadas=fuentes,
            modelo=respuesta.modelo,
        )
        return PlanRespuesta(
            texto=texto,
            paquete_id=paquete_id,
            conflicto=conflicto,
            detalle_conflicto=detalle_respuesta,
            fuentes_citadas=fuentes,
            archivo_trace=str(self.trazador.archivo),
            replanificado=replanificado,
            paquete_original_id=paquete_original_id,
            modo=modo,
        )

    @medir_llamada("planificar")
    @traceable("planificar")
    def planificar(
        self,
        consulta: str,
        fecha: str | None = None,
        sesion_id: str | None = None,
        modo: str = "plan",
        on_chunk=None,
    ) -> PlanRespuesta:
        if modo not in ("plan", "consulta"):
            raise ValueError(f"modo desconocido: {modo!r}. Usa 'plan' o 'consulta'.")
        self.trazador.registrar("consulta", texto=consulta, fecha=fecha, sesion_id=sesion_id)
        if fecha:
            mes_de_fecha(fecha)  # valida formato ISO; lanza ValueError si no lo es

        # Memoria IE3/IE4: historial corto + recuerdos semanticos de la sesion.
        bloque_memoria = ""
        recuerdos = []
        if sesion_id:
            bloque_memoria = self.memoria.contexto_para_prompt(sesion_id)
            recuerdos = self.memoria.recuperar(consulta, sesion_id)
            self.trazador.registrar(
                "memoria",
                sesion_id=sesion_id,
                turnos_previos=len(self.memoria.historial(sesion_id, ultimos=20)),
                recuerdos=len(recuerdos),
            )

        # Follow-ups ("algo similar pero mas barato") necesitan el paquete
        # anterior en la query, no solo en el prompt despues de recuperar.
        consulta_rag = consulta
        if sesion_id:
            ultimo = self.memoria.historial(sesion_id, ultimos=1)
            if ultimo and ultimo[0].get("paquete_id"):
                consulta_rag = f"{consulta} {ultimo[0]['paquete_id']}"
        region = _region_de_consulta(consulta_rag)
        fragmentos = self.recuperador.buscar(consulta_rag, k=self.k, filtro=_filtro_paquetes(region))
        self.trazador.registrar(
            "recuperacion",
            paquete_ids=[f.fuente for f in fragmentos],
            n_fragmentos=len(fragmentos),
        )

        # Puerta fuera-de-dominio (D11): si nada pertinente a la vista, redirigir.
        mejor = fragmentos[0].score if fragmentos else None
        if mejor is None or mejor > UMBRAL_FUERA_DE_DOMINIO:
            self.trazador.registrar(
                "fuera_de_dominio", consulta=consulta, score_top1=mejor
            )
            if sesion_id:
                self.memoria.registrar_turno(
                    sesion_id, consulta, fecha, None, False, False,
                    "fuera_de_dominio",
                )
            return PlanRespuesta(
                texto=TEXTO_FUERA_DE_DOMINIO,
                paquete_id=None,
                conflicto=False,
                detalle_conflicto="fuera_de_dominio",
                archivo_trace=str(self.trazador.archivo),
                modo=modo,
            )

        consulta_mem = consulta + ("\n" + bloque_memoria if bloque_memoria else "")
        if modo == "consulta":
            herramientas = [(r.fuente, r.texto) for r in recuerdos]
            respuesta = self._responder(
                SISTEMA_CONSULTA,
                consulta_mem,
                fecha,
                fragmentos,
                herramientas,
                "sin conflictos",
                None,
                None,
                False,
                modo="consulta",
                tarea=(
                    "responder la pregunta usando solo el contexto recuperado, sin "
                    "proponer ni reservar un paquete. Cita cada afirmacion con [F#]. "
                    "Si la pregunta menciona una fecha, comparla con la temporada del "
                    "paquete y declara de forma explicita si cae dentro o fuera de ella; "
                    "nunca menciones meses que la persona no consulto."
                ),
                on_chunk=on_chunk,
            )
            if sesion_id:
                self.memoria.registrar_turno(
                    sesion_id,
                    consulta,
                    fecha,
                    respuesta.paquete_id,
                    respuesta.conflicto,
                    respuesta.replanificado,
                    "consulta",
                )
            return respuesta

        herramientas: list[tuple[str, str]] = [
            (r.fuente, r.texto) for r in recuerdos
        ]
        conflictos: list[str] = []
        paquete = None
        paquete_id = fragmentos[0].fuente if fragmentos else None
        if paquete_id:
            paquete = self._cargar_paquete(paquete_id)
        if paquete is None:
            # Chroma desactualizado: no se ofrece ni se puede reservar un ID
            # cuyo JSON ya no existe.
            conflictos.append(f"paquete inexistente en el corpus: {paquete_id}")
            paquete_id = None

        consulta_mem = consulta + ("\n" + bloque_memoria if bloque_memoria else "")

        if paquete:
            senderos = sorted({d["sendero"] for d in paquete["itinerario"] if d.get("sendero")})
            for sid in senderos:
                est = estado_sendero(sid)
                if est is None:
                    # Sin estado conocido no se puede validar la seguridad del plan.
                    self.trazador.registrar(
                        "herramienta", herramienta="estado_sendero", entrada=sid, salida="desconocido"
                    )
                    herramientas.append((FUENTE_SENDEROS, f"Senda {sid}: estado desconocido."))
                    conflictos.append(f"sendero sin estado conocido: {sid}")
                    continue
                self.trazador.registrar(
                    "herramienta", herramienta="estado_sendero", entrada=sid, salida=est["estado"]
                )
                herramientas.append((FUENTE_SENDEROS, describir_estado(est)))
                if est["estado"] == "cerrado":
                    conflictos.append(f"sendero cerrado: {sid} ({est['motivo']})")

        if paquete and fecha:
            mes = mes_de_fecha(fecha)
            if mes not in paquete["temporada"]:
                conflictos.append(f"fuera de temporada: {mes} no esta en {', '.join(paquete['temporada'])}")

            clima = self.proveedor_clima(paquete["region"], fecha)
            self.trazador.registrar(
                "herramienta",
                herramienta="pronostico_clima",
                entrada={"region": paquete["region"], "fecha": fecha},
                salida="disponible" if clima.get("disponible") else f"no disponible: {clima.get('motivo')}",
            )
            herramientas.append((clima.get("fuente") or FUENTE_CLIMA, describir_pronostico(clima)))
            hay_conflicto, motivo = es_conflicto_climatico(clima)
            if hay_conflicto:
                conflictos.append(f"clima adverso en {paquete['region']}: {motivo}")
            if not clima.get("disponible") and "sin coordenadas" in (clima.get("motivo") or "").lower():
                # Region nueva sin COORDENADAS_REGION: no fingir que se valido.
                conflictos.append(f"clima no validado: {clima['motivo']}")

            self._verificar_guia(paquete, fecha, herramientas, conflictos)

        detalle = "sin conflictos" if not conflictos else " | ".join(conflictos)

        if conflictos and paquete_id:
            replan = Replanificador(
                recuperador=self.recuperador,
                trazador=self.trazador,
                proveedor_clima=self.proveedor_clima,
                cargar_paquete=self._cargar_paquete,
            )
            resultado = replan.buscar_alternativa(
                consulta=consulta_rag,
                fecha=fecha,
                paquete_conflictado_id=paquete_id,
                motivo_conflicto=detalle,
                fragmentos_previos=fragmentos,
            )
            if resultado.viable:
                ctx_fragmentos = [resultado.fragmento]
                final = resultado.paquete
                ctx_herramientas = [
                    (
                        "replanificacion",
                        "REPLANIFICACION AUTOMATICA: "
                        f"paquete original {paquete_id} descartado por {detalle}; "
                        f"paquete final validado {final['id']} ({final.get('nombre', '')}). "
                        "Presenta el paquete final como recomendacion.",
                    )
                ] + [(r.fuente, r.texto) for r in recuerdos] + resultado.herramientas
                self.trazador.registrar(
                    "seleccion_final",
                    paquete_id=resultado.paquete["id"],
                    conflictos_resueltos=detalle,
                )
                resp = self._responder(
                    sistema=SISTEMA_BASE + SISTEMA_REPLAN,
                    consulta=consulta_mem,
                    fecha=fecha,
                    fragmentos=ctx_fragmentos,
                    herramientas=ctx_herramientas,
                    detalle=detalle,
                    paquete_id=resultado.paquete["id"],
                    paquete_original_id=paquete_id,
                    replanificado=True,
                    on_chunk=on_chunk,
                )
                if sesion_id:
                    self.memoria.registrar_turno(
                        sesion_id, consulta, fecha, resp.paquete_id,
                        resp.conflicto, True, detalle,
                    )
                return resp
            self.trazador.registrar(
                "seleccion_final",
                paquete_id=None,
                conflicto_irresoluble=detalle,
            )
            resp = self._responder(
                sistema=SISTEMA_BASE,
                consulta=consulta_mem,
                fecha=fecha,
                fragmentos=[f for f in fragmentos if f.fuente == paquete_id] or fragmentos[:1],
                herramientas=herramientas,
                detalle=detalle,
                paquete_id=None,
                paquete_original_id=paquete_id,
                replanificado=False,
                on_chunk=on_chunk,
            )
            if sesion_id:
                self.memoria.registrar_turno(
                    sesion_id, consulta, fecha, None,
                    True, False, detalle,
                )
            return resp

        pedido_herramientas = herramientas
        usuario = consulta_mem
        pedido = usuario + (f" Fecha del viaje: {fecha}." if fecha else "")
        usr = armar_usuario(pedido, fragmentos, pedido_herramientas or None)
        respuesta = self.llm.completar(SISTEMA_BASE, usr, on_chunk=on_chunk)
        if _rechazo_del_texto(respuesta.texto, paquete_id):
            # Regla 3/8: el agente no encontro paquete cubierto para el pedido
            # (p. ej. destino fuera de cobertura); veta el top-1 del RAG.
            # El marcador es literal; la frase se compara sin tildes porque
            # Groq la parafrasea o responde "información", no "informacion".
            paquete_id = None
            if not conflictos:
                detalle = "rechazo_del_llm"
            texto_final = REGEX_MARCADOR.sub("", respuesta.texto).strip()
        else:
            texto_final = respuesta.texto
        fuentes = self._extraer_fuentes(texto_final, fragmentos, herramientas)
        conflicto_final = bool(conflictos) or detalle == "rechazo_del_llm"
        self.trazador.registrar(
            "respuesta_final",
            paquete_id=paquete_id,
            replanificado=False,
            conflicto=conflicto_final,
            detalle_conflicto=detalle,
            fuentes_citadas=fuentes,
            modelo=respuesta.modelo,
        )
        if sesion_id:
            self.memoria.registrar_turno(
                sesion_id, consulta, fecha, paquete_id,
                conflicto_final, False, detalle,
            )
        return PlanRespuesta(
            texto=texto_final,
            paquete_id=paquete_id,
            conflicto=conflicto_final,
            detalle_conflicto=detalle,
            fuentes_citadas=fuentes,
            archivo_trace=str(self.trazador.archivo),
            replanificado=False,
        )
