"""Genera docs/EP2_ISY0101_Informe.docx + figura de orquestacion (Pillow).

Uso: uv run python scripts/gen_informe_ep2.py
"""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"
FIG = DOCS / "figura2_orquestacion.png"
DOCX = DOCS / "EP2_ISY0101_Informe.docx"


def figura_orquestacion():
    W, H = 1600, 900
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 30)
        small = ImageFont.truetype("arial.ttf", 24)
    except OSError:
        font = ImageFont.load_default()
        small = font

    def box(x, y, w, h, texto, fill=(235, 241, 255), outline=(30, 60, 120)):
        d.rectangle([x, y, x + w, y + h], fill=fill, outline=outline, width=4)
        lines = texto.split("\n")
        th = sum(d.textbbox((0, 0), ln, font=font)[3] for ln in lines)
        cy = y + (h - th) // 2
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=font)
            d.text((x + (w - (bb[2] - bb[0])) // 2, cy), ln, fill="black", font=font)
            cy += bb[3] + 6

    def arrow(x1, y1, x2, y2):
        d.line([x1, y1, x2, y2], fill="black", width=4)
        d.polygon([(x2, y2), (x2 - 18, y2 - 9), (x2 - 18, y2 + 9)], fill="black")

    # Fila superior: flujo LangGraph
    boxes = [
        (40, 60, 270, 130, "Cliente\nconsulta + fecha"),
        (360, 60, 270, 130, "recordar\nmemoria sesion"),
        (680, 60, 270, 130, "planificar\nloop + tools"),
        (1000, 60, 270, 130, "decidir\nreservar?"),
        (1320 - 170, 60, 270, 130, "responder\n+ citas"),
    ]
    boxes[4] = (1290, 60, 270, 130, "responder\n+ citas")
    for x, y, w, h, t in boxes:
        box(x, y, w, h, t)
    for i in range(4):
        x1 = boxes[i][0] + boxes[i][2]
        x2 = boxes[i + 1][0]
        y = boxes[i][1] + boxes[i][3] // 2
        arrow(x1, y, x2, y)

    # Fila inferior: componentes
    box(40, 420, 460, 150, "Memoria\nJSON corto + Chroma largo", fill=(240, 255, 240))
    box(570, 420, 460, 150, "Tools: clima, senderos,\nguia, crear_reserva", fill=(255, 248, 235))
    box(1100, 420, 460, 150, "CrewAI: Investigador\n-> Planificador (Groq)", fill=(245, 240, 255))
    box(40, 660, 1520, 150, "LLM Groq gpt-oss-120b (razonamiento) / 20b (loops) + trace.jsonl + LangSmith opt-in", fill=(245, 245, 245))
    d.text((40, 380), "Componentes (IE1-IE4):", fill="black", font=small)
    d.text((40, 20), "Flujo LangGraph (IE2/IE5):", fill="black", font=small)
    img.save(FIG)
    return FIG


def par(doc, texto, bold=False, size=11, align=None, space_after=6):
    p = doc.add_paragraph()
    r = p.add_run(texto)
    r.bold = bold
    r.font.size = Pt(size)
    r.font.name = "Calibri"
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(0)
    return p


def titulo(doc, texto):
    p = doc.add_heading(texto, level=1)
    for r in p.runs:
        r.font.size = Pt(13)
        r.font.name = "Calibri"
    return p


def tabla(doc, encabezados, filas, size=9):
    t = doc.add_table(rows=1 + len(filas), cols=len(encabezados))
    t.style = "Table Grid"
    for j, h in enumerate(encabezados):
        c = t.cell(0, j)
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(size)
    for i, fila in enumerate(filas, start=1):
        for j, val in enumerate(fila):
            c = t.cell(i, j)
            c.text = ""
            r = c.paragraphs[0].add_run(val)
            r.font.size = Pt(size)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def build():
    figura_orquestacion()
    doc = Document()
    for s in doc.sections:
        s.top_margin = Cm(2)
        s.bottom_margin = Cm(2)
        s.left_margin = Cm(2.2)
        s.right_margin = Cm(2.2)

    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)

    par(doc, "Agente de ecoturismo con memoria, planificacion y orquestacion (EP2)", bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER)
    par(doc, "ISY0101 Ingenieria de Soluciones con IA - Evaluacion Parcial 2 (35%)", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    par(doc, "Integrantes: [Integrante 1] - [Integrante 2] | Docente: [Nombre del docente] | Fecha: octubre 2026", size=11, align=WD_ALIGN_PARAGRAPH.CENTER)
    par(doc, "Repositorio: https://github.com/beibanezv (ep1-ecoturismo-agente, continuacion del caso EP1)", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)

    titulo(doc, "1. Diseno e implementacion del agente (A)")
    par(doc, "El agente resuelve pedidos de una agencia boutique del sur de Chile: propone itinerarios y replanifica ante senderos cerrados, mal clima o guias no disponibles. Integra tres capacidades exigidas: consulta (RAG de 9 paquetes + clima Open-Meteo + estado de senderos + roster de guias), escritura (crear_reserva, que persiste la reserva en data/reservas/) y razonamiento (loop razonamiento-accion con guardrails que nunca inventa disponibilidad ni cifras). La orquestacion combina LangGraph, que lleva el estado (consulta, fecha, sesion, plan, paquete, reserva) en el flujo recordar-planificar-decidir-responder, con CrewAI en dos roles secuenciales (Investigador y Planificador) sobre Groq via LiteLLM. El LLM es gpt-oss-120b para razonamiento final y 20b para loops y herramientas, con ClienteFalso determinista para desarrollo y pruebas sin cuota.")
    tabla(doc, ["Componente", "Tecnologia", "Rol en el flujo"],
          [["Loop + tools", "LangChain / codigo propio", "RAG, verificaciones y citas [F#]/[T#]"],
           ["Orquestacion de estado", "LangGraph", "Grafo recordar-planificar-decidir-responder"],
           ["Roles de agente", "CrewAI (groq/ + LiteLLM)", "Investigador y Planificador secuenciales"],
           ["LLM", "Groq gpt-oss-120b / 20b", "Razonamiento final / loops y dev"],
           ["Embeddings + vector", "MiniLM-L12-v2 + ChromaDB", "RAG local en espanol, costo cero"]])

    titulo(doc, "2. Memoria y recuperacion de contexto (B)")
    par(doc, "La memoria de corto plazo es un buffer JSON por sesion (memoria/sesiones.json, ultimos 20 turnos: consulta, fecha, paquete, conflicto) y la de largo plazo es una coleccion Chroma (memoria) con recuperacion semantica filtrada por sesion. En cada turno el agente inyecta el historial como bloque [M#] y los recuerdos como herramientas citables, y registra el turno en las cuatro ramas de salida (exito, replanificacion, sin alternativa, fuera de dominio). Asi mantiene coherencia en flujos prolongados: en una sesion de demostracion, tras reservar el PAQ-001 (kayak Chiloe), un segundo pedido en la misma sesion recupera el contexto y cita la memoria como fuente.")
    doc.add_picture(str(FIG), width=Cm(15))
    par(doc, "Figura 1. Orquestacion EP2: flujo LangGraph, memoria, tools y crew CrewAI.", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)

    titulo(doc, "3. Planificacion y toma de decisiones (C)")
    par(doc, "El plan es explicito y priorizado: verificar paquete candidato, temporada, senderos, clima, guia y confirmar. Ante conflicto, el replanificador excluye el paquete afectado, reconsulta el RAG y elige el primer viable. Dos ejemplos lo demuestran. (1) Pedido de trekking exigente en Torres del Paine: el paquete inicial presenta sendero cerrado, por lo que el agente replanifica al PAQ-009 citando el estado del sendero y el clima. (2) Conversacion multi-turno: con sesion activa, el segundo pedido reutiliza paquete y fecha del anterior en vez de partir de cero. Si no hay alternativa viable, responde con honestidad (paquete None) en lugar de inventar.")
    tabla(doc, ["Escenario", "Comportamiento observado", "Evidencia"],
          [["Sendero cerrado (E02)", "Replanifica PAQ-002 a PAQ-009 con cita", "tests/eval_agent.py 12/12"],
           ["Sin alternativa (E04)", "Respuesta honesta, sin paquete", "eval_dataset.json"],
           ["Multi-turno con sesion", "Cita memoria [M#] y mantiene contexto", "test_memoria_reserva.py"]])

    titulo(doc, "4. Documentacion y justificacion (D)")
    par(doc, "El repositorio incluye README con diagrama Mermaid de la arquitectura, instrucciones de ejecucion (uv sync, ingesta, CLI con --sesion/--reservar/--cliente, Streamlit y notebook demo) y la bitacora de decisiones D1-D14 en agents.md. Se eligio ChromaDB sobre FAISS por filtrado por metadata, LangGraph para estado determinista multietapa y CrewAI para separar investigacion de planificacion; los embeddings locales evitan costo y exfiltracion de manuales, y el guardrail en codigo (no solo prompt) garantiza que jamas se entregue disponibilidad inventada.")

    titulo(doc, "5. Evidencia, limitaciones y conclusiones")
    par(doc, "Evidencia cuantitativa: pytest 25/25, evals 12/12 (100%, meta 85%), Precision@1 1,00, MRR 1,00 y Faithfulness 1,00 sobre 12 casos. Limitaciones: el estado de senderos es simulado (CONAF no expone API publica), Open-Meteo solo pronostica ~16 dias (fechas lejanas retornan no disponible sin bloquear), y la cuota gratuita Groq es 200k tokens/dia, por lo que el desarrollo usa el modelo rapido y ClienteFalso. Se concluye que el agente cumple el encargo: integra consulta, escritura y razonamiento con frameworks especificos, sostiene tareas prolongadas con memoria dual y adapta su plan ante condiciones cambiantes con trazabilidad completa.")
    tabla(doc, ["Metrica", "Valor", "Fuente"],
          [["Tests", "25/25", "pytest -q"],
           ["Evals", "12/12 (100%)", "tests/eval_agent.py"],
           ["Precision@1 / MRR", "1,00 / 1,00", "tests/metricas_rag.json"],
           ["Faithfulness / Recall", "1,00 / 1,00", "tests/metricas_rag.json"]])

    titulo(doc, "Referencias")
    refs = [
        "Anthropic. (2024). Model Context Protocol. https://modelcontextprotocol.io/",
        "Chroma. (2026). ChromaDB documentation. https://docs.trychroma.com/",
        "CrewAI. (2026). CrewAI documentation. https://docs.crewai.com/",
        "Groq. (2026). Rate limits. https://console.groq.com/docs/rate-limits",
        "LangChain. (2026). LangChain Python documentation. https://python.langchain.com/",
        "LangChain. (2026). LangGraph documentation. https://langchain-ai.github.io/langgraph/",
        "Reimers, N. y Gurevych, I. (2019). Sentence-BERT. https://arxiv.org/abs/1908.10084",
        "Open-Meteo. (2026). Weather forecast API. https://open-meteo.com/",
    ]
    for r in refs:
        p = doc.add_paragraph(style="List Bullet")
        run = p.add_run(r)
        run.font.size = Pt(10)
        run.font.name = "Calibri"

    doc.save(DOCX)
    print("OK:", DOCX, "| fig:", FIG)


if __name__ == "__main__":
    build()
