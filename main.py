"""CLI de demostracion (D9): pedido del cliente -> itinerario justificado.

Uso:
    python main.py "kayak suave para principiantes en Chiloe" --fecha 2026-12-08
    python main.py "trekking exigente en Torres del Paine" --fecha 2026-12-15 --pasos
    python main.py "kayak en Chiloe" --fecha 2026-12-08 --falso

Con --falso usa ClienteFalso (determinista, sin cuota Groq) para probar el
pipeline completo; por defecto usa ClienteLangChain (ChatGroq via LangChain,
openai/gpt-oss-120b) con tracing LangSmith si hay LANGSMITH_API_KEY en .env.
"""
import argparse
import json
import sys
from pathlib import Path

from agent.llm_client import ClienteFalso, ClienteGroq, ClienteLangChain
from agent.observabilidad import init_langsmith
from agent.orquestacion import ejecutar_turno
from agent.reasoning_loop import AgentePlanificador
from tools.weather import pronostico, pronostico_determinista

RAIZ = Path(__file__).resolve().parent


def mostrar_trace(archivo: str, omitir: int = 0, *, trace_id: str | None = None) -> None:
    if not archivo:
        return
    texto = Path(archivo).read_text(encoding="utf-8").strip()
    lineas = [linea for linea in texto.splitlines() if linea]
    print("\n--- TRAZABILIDAD (trace.jsonl) ---")
    for linea in lineas[omitir:]:
        e = json.loads(linea)
        if trace_id and e.get("trace_id") != trace_id:
            continue
        partes = [f"[{e['paso']:02d}] {e['tipo']}"]
        for clave, valor in e.items():
            if clave in ("paso", "tipo", "hora_utc"):
                continue
            partes.append(f"{clave}={valor}")
        print(" | ".join(partes))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Agente de planificacion de ecoturismo: pedido -> itinerario justificado con citas.",
        epilog='Ejemplo: python main.py "observacion de ballenas en Los Lagos" --fecha 2026-12-05 --pasos',
    )
    parser.add_argument("consulta", help="pedido del cliente (entre comillas)")
    parser.add_argument("--fecha", default=None, help="fecha del viaje en formato ISO (ej: 2026-12-08)")
    parser.add_argument("--pasos", action="store_true", help="mostrar cada paso del loop (trace.jsonl)")
    parser.add_argument("--falso", action="store_true", help="usar ClienteFalso determinista (sin cuota Groq)")
    parser.add_argument("--groq-directo", action="store_true", help="usar ClienteGroq (SDK crudo) en vez de ClienteLangChain")
    parser.add_argument("--sesion", default=None, help="id de sesion para memoria corto/largo plazo (ej: demo1)")
    parser.add_argument("--reservar", action="store_true", help="registrar la reserva del paquete elegido (tool de escritura)")
    parser.add_argument("--cliente", default="sin-nombre", help="nombre del cliente para la reserva")
    args = parser.parse_args()

    # Consola Windows (cp1252) rompia con respuestas LLM con unicode: UTF-8.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    init_langsmith()
    if args.falso:
        llm = ClienteFalso()
    elif args.groq_directo:
        llm = ClienteGroq()
    else:
        llm = ClienteLangChain()
    agente = AgentePlanificador(
        llm=llm,
        proveedor_clima=pronostico_determinista if args.falso else pronostico,
    )

    archivo_trace = RAIZ / "logs" / "trace.jsonl"
    lineas_previas = len(archivo_trace.read_text(encoding="utf-8").strip().split("\n")) if archivo_trace.exists() else 0

    print(f"Consulta: {args.consulta}")
    if args.fecha:
        print(f"Fecha del viaje: {args.fecha}")
    print(f"LLM: {type(llm).__name__}\n")

    try:
        r = ejecutar_turno(agente, args.consulta, fecha=args.fecha, sesion_id=args.sesion, modo="plan")
    except ValueError as e:
        print(f"Error: {e}")
        return 2

    if args.reservar:
        if not r.paquete_id:
            print("Sin paquete elegido: no se registra reserva.")
        else:
            from tools.reserva import crear_reserva, describir_reserva

            try:
                out = crear_reserva(r.paquete_id, args.fecha or "", args.cliente)
                print(describir_reserva(out))
            except ValueError as e:
                print(f"Reserva no registrada: {e}")

    print("--- RESPUESTA ---")
    print(r.texto)
    print()
    if r.paquete_original_id:
        print(f"Paquete original:  {r.paquete_original_id}")
    print(f"Paquete final:     {r.paquete_id or '(ninguno)'}")
    print(f"Replanificado:     {'si' if r.replanificado else 'no'}")
    print(f"Conflictos:        {r.detalle_conflicto}")
    print(f"Fuentes citadas:   {', '.join(r.fuentes_citadas) if r.fuentes_citadas else '(ninguna)'}")
    print(f"Trace:             {r.archivo_trace}")
    print(f"Ruta runtime:      {getattr(r, 'ruta_runtime', '(sin evidencia)')}")

    if args.pasos:
        mostrar_trace(r.archivo_trace, omitir=lineas_previas, trace_id=r.trace_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
