"""Genera el informe EP2 (DOCX) y las dos figuras del documento.

Uso: uv run python scripts/gen_informe_ep2.py
"""
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"
FIG1 = DOCS / "figura-1-arquitectura.png"
FIG2 = DOCS / "figura-2-adaptacion.png"
DOCX = DOCS / "EP2_ISY0101_Informe.docx"

AZUL = (31, 56, 100)
AZUL_CLARO = (234, 240, 250)
VERDE = (46, 107, 58)
VERDE_CLARO = (226, 240, 217)
ROJO = (166, 27, 27)
ROJO_CLARO = (251, 228, 228)
AMBAR = (127, 96, 0)
AMBAR_CLARO = (255, 242, 204)
GRIS = (89, 89, 89)
GRIS_CLARO = (242, 242, 242)

TITULO = "Agente de itinerarios de ecoturismo con memoria, planificación y orquestación"
SUBTITULO = "ISY0101 Ingeniería de Soluciones con IA · Evaluación Parcial 2 (35%)"
META = ("Benjamín Ibáñez  ·  Sección: 001D  ·  Docente: Giocrisrai Godoy Bonillo  ·  "
        "19 de octubre de 2026")
REPO = "Repositorio: https://github.com/beibanezv/ep1-ecoturismo-agente"

RESUMEN = (
    "El proyecto implementa un agente que recomienda itinerarios de ecoturismo en el sur "
    "de Chile y los replanifica cuando cambian las condiciones. Combina recuperación "
    "semántica sobre nueve paquetes, verificación de clima, senderos y guías, una tool de "
    "escritura de reservas y memoria de corto y largo plazo. La orquestación usa LangGraph; "
    "CrewAI queda como módulo opt-in sin kickoff. El razonamiento de seguridad es "
    "determinista y el LLM solo redacta la respuesta con citas. La suite pasa 26/26 "
    "pruebas; los actos se ejecutaron con Groq real y la evaluación 12/12."
)

SECCIONES = [
    {
        "titulo": "1. Contexto y problema",
        "bloques": [
            ("p", "Una agencia boutique del sur de Chile recibe pedidos con fecha, actividad y "
                  "nivel de experiencia. El agente debe proponer un paquete y verificar cuatro "
                  "condiciones que pueden invalidarlo: temporada, estado del sendero, clima y "
                  "agenda del guía. Si hay conflicto, no basta con informarlo: debe buscar una "
                  "alternativa viable y explicar el cambio; si no existe, debe responder con "
                  "honestidad y no inventar disponibilidad."),
            ("p", "El alcance usa nueve paquetes (PAQ-001 a PAQ-009), cinco guías (GUI-001 a "
                  "GUI-005) y catorce senderos. El estado de senderos es un dataset simulado "
                  "porque CONAF no publica una API; el clima se consulta a Open-Meteo. La "
                  "entrega se apoya en el caso EP1 y lo extiende con memoria, escritura y "
                  "frameworks de orquestación."),
        ],
    },
    {
        "titulo": "2. Arquitectura y componentes",
        "bloques": [
            ("p", "La Figura 1 muestra el flujo. La entrada es un pedido con consulta, fecha y "
                  "sesión. LangGraph coordina dos nodos: planificar y, si se solicita y hay "
                  "paquete, reservar; la memoria y la respuesta viven dentro de "
                  "AgentePlanificador, que ejecuta el loop probado desde EP1. Esta decisión "
                  "evita duplicar la lógica y mantiene el grafo pequeño y verificable. CrewAI "
                  "define dos roles secuenciales, Consultor de verificación y Redactor de "
                  "itinerarios, sobre Groq vía LiteLLM; el crew se construye bajo demanda, "
                  "requiere GROQ_API_KEY y no se ejecuta en la suite."),
            ("p", "El principio de diseño es separar decisión de redacción: el código "
                  "determinista recupera, consulta tools y decide; el LLM narra el resultado "
                  "con citas [F#] para fragmentos y [T#] para tools. Así una alucinación no "
                  "puede declarar un sendero abierto ni un guía disponible."),
            ("figura", "figura-1-arquitectura.png",
             "Figura 1. Arquitectura EP2: grafo LangGraph, loop determinista, tools, memoria, "
             "LLM y trazabilidad. CrewAI es una capa opcional."),
            ("tabla", {
                "caption": "Tabla 1. Componentes, elección tecnológica y justificación.",
                "headers": ["Componente", "Elección", "Por qué"],
                "widths": [1.35, 1.85, 3.7],
                "rows": [
                    ["LLM", "Groq gpt-oss-120b / 20b",
                     "Cuota gratuita y modelo del curso; ClienteFalso para pruebas sin red."],
                    ["Embeddings + vector", "MiniLM-L12-v2 + ChromaDB",
                     "Español, ejecución local, costo cero y filtros por metadata."],
                    ["Orquestación", "LangGraph",
                     "Estado y reserva opcional sin duplicar el loop; grafo testeable."],
                    ["Roles", "CrewAI (opt-in)",
                     "Separa consulta y redacción; sin kickoff en la suite."],
                    ["Tools", "Python + requests",
                     "Datos verificables y citables: clima, senderos, guías y reserva."],
                    ["Memoria", "JSON + Chroma",
                     "Buffer de 20 turnos y recuperación semántica por sesión."],
                    ["Trazabilidad", "JSONL + LangSmith",
                     "Cada paso, descarte y fuente queda registrado para auditar."],
                ],
            }),
        ],
    },
    {
        "titulo": "3. Tools y razonamiento",
        "bloques": [
            ("p", "Las tools de consulta son búsqueda RAG de paquetes, pronóstico Open-Meteo, "
                  "estado de senderos y disponibilidad de guías. La tool de escritura "
                  "crear_reserva valida que el paquete exista y que la fecha sea ISO antes de "
                  "escribir un JSON en data/reservas/. La memoria se comporta como una tool "
                  "citable: los recuerdos recuperados se inyectan como [T#]."),
            ("p", "El loop aplica una puerta de dominio: si el mejor fragmento supera distancia "
                  "0,55, el LLM redacta una redirección sin tools ni paquete reservable; "
                  "ante fallo o respuesta vacía se usa un texto de respaldo. Para cada paquete "
                  "candidato verifica temporada, senderos (un sendero desconocido cuenta como "
                  "conflicto), clima y guía. El Replanificador reconsulta con k=8, excluye el "
                  "paquete conflictado y evalúa los candidatos con los mismos criterios duros; "
                  "el primero viable gana. El destino y el motivo quedan en "
                  "logs/trace.jsonl; si falla, también los descartes."),
            ("tabla", {
                "caption": "Tabla 2. Tools, tipo de operación y guardrail.",
                "headers": ["Tool", "Tipo", "Guardrail"],
                "widths": [1.75, 0.95, 4.2],
                "rows": [
                    ["Recuperador.buscar", "Consulta",
                     "Puerta de dominio 0,55; citas [F#] sobre 24 fragmentos."],
                    ["pronostico", "Consulta",
                     "Open-Meteo; sin dato no es conflicto; umbrales de lluvia, viento y frío."],
                    ["estado_sendero", "Consulta",
                     "trail_status.json simulado; estado desconocido = no viable."],
                    ["consultar_guia", "Consulta",
                     "guias_roster.json; nunca inventa disponibilidad."],
                    ["crear_reserva", "Escritura",
                     "Valida PAQ existente y fecha ISO; escribe en data/reservas/."],
                    ["MemoriaAgente", "Lectura/escritura",
                     "Filtro por sesión; sin sesión no guarda; sesiones aisladas."],
                ],
            }),
        ],
    },
    {
        "titulo": "4. Memoria y recuperación semántica",
        "bloques": [
            ("p", "La memoria de corto plazo es un buffer JSON por sesión "
                  "(memoria/sesiones.json) que conserva los últimos 20 turnos con consulta, "
                  "fecha, paquete, conflicto y detalle. La de largo plazo es una colección "
                  "Chroma llamada memoria; cada turno se indexa y se recupera por similitud "
                  "semántica con filtro sesion_id. En el prompt se inyectan el historial [M#] "
                  "y los recuerdos como fuentes citables. En la demostración, el primer turno "
                  "reserva PAQ-001 en Chiloé; el segundo, formulado de otra manera, recupera el "
                  "contexto y cita memoria:demo-ep2. Sin --sesion no se guarda nada y las "
                  "sesiones quedan aisladas."),
        ],
    },
    {
        "titulo": "5. Planificación priorizada y adaptación",
        "bloques": [
            ("p", "El plan explícito y priorizado es: (1) recuperar el paquete candidato; "
                  "(2) verificar temporada; (3) verificar senderos; (4) verificar clima; "
                  "(5) verificar guía; (6) confirmar o replanificar. El orden no es arbitrario: "
                  "primero se descartan fallas de seguridad o logística baratas de verificar, y "
                  "solo después se gasta el LLM en redactar."),
            ("p", "La Figura 2 contrasta dos desenlaces. En el primero, un pedido de "
                  "avistamiento de ballenas en Corcovado para el 9 de enero de 2027 recupera "
                  "PAQ-005, pero GUI-005 no tiene agenda; el replanificador evalúa PAQ-003 "
                  "(pingüinos y aves marinas, misma región) y lo elige porque su guía sí está "
                  "disponible y la temporada y los senderos son viables. En el segundo, un "
                  "trekking en Torres del Paine para el 4 de diciembre de 2026 recupera PAQ-002, "
                  "cuyo sendero senda-base-torres está cerrado; ningún candidato del top-8 queda viable y "
                  "el agente responde con paquete_id=None en lugar de forzar una opción."),
            ("tabla", {
                "caption": "Tabla 3. Casos de adaptación y evidencia.",
                "headers": ["Caso", "Conflicto", "Decisión", "Evidencia"],
                "widths": [0.75, 2.0, 2.1, 2.05],
                "rows": [
                    ["E01", "Ninguno", "PAQ-001", "Eval 12/12"],
                    ["E06", "Guía GUI-005 sin agenda", "PAQ-005 → PAQ-003", "Eval + evidencia-acto2"],
                    ["E07", "Fuera de temporada", "PAQ-005 → PAQ-003", "tests/eval_dataset.json"],
                    ["E10", "senda-base-torres cerrada", "Sin alternativa en top-8 (None)", "tests/eval_dataset.json"],
                ],
            }),
            ("figura", "figura-2-adaptacion.png",
             "Figura 2. Adaptación observable: replanificación viable (PAQ-005 → PAQ-003) y "
             "respuesta honesta cuando no hay alternativa."),
        ],
    },
    {
        "titulo": "6. Evidencia y evaluación",
        "bloques": [
            ("p", "La suite tiene 26 pruebas: RAG y replanificación (EP1), memoria y reserva "
                  "(EP2), orquestación LangGraph y construcción del crew CrewAI (EP2). "
                  "Todas pasan en ~70 s. Los 12 "
                  "casos de evaluación cubren sin conflicto, replanificación por sendero, "
                  "clima, guía y temporada, casos sin alternativa y verificación de citas: "
                  "12/12 (100 %, meta 85 %). Las métricas RAG dan Precision@1 1,00 y MRR 1,00 "
                  "por construcción (el top-1 inicial encabeza la lista); el recall de contexto "
                  "es 1,00 y la precisión de contexto 0,28 porque la unión top-k incluye "
                  "distractores. Se reporta sin ocultarlo."),
            ("p", "La evidencia reproducible está en docs/evidencia-acto1.txt (PAQ-001), "
                  "docs/evidencia-acto2.txt (PAQ-005 → PAQ-003), "
                  "docs/evidencia-memoria-reserva.txt (dos turnos y reserva), ejecutadas con "
                  "Groq real; la traza local logs/trace.jsonl no se versiona. La Tabla 4 mapea cada indicador de la pauta con su "
                  "evidencia."),
            ("tabla", {
                "caption": "Tabla 4. Mapeo de los indicadores IE1-IE10 con la evidencia.",
                "headers": ["IE", "Evidencia"],
                "widths": [0.55, 6.35],
                "rows": [
                    ["IE1", "Tools de consulta, escritura y razonamiento en tools/ + pruebas."],
                    ["IE2", "agent/orquestacion.py (LangGraph; CrewAI opt-in) + test_orquestacion.py."],
                    ["IE3", "agent/memoria.py: buffer de 20 turnos + test_memoria_reserva.py."],
                    ["IE4", "Colección Chroma memoria + recuperar() + demo multi-turno."],
                    ["IE5", "Plan ordenado en reasoning_loop.py + Replanificador."],
                    ["IE6", "Casos E06/E07/E10 + docs/evidencia-*.txt + trace."],
                    ["IE7", "README con Mermaid + este informe + repositorio público."],
                    ["IE8", "Tabla 1 + decisiones D1-D14 en agents.md."],
                    ["IE9", "Este informe (DOCX/PDF) + Figuras 1-2 + Tablas 1-4."],
                    ["IE10", "Métricas, citas [F#]/[T#], referencias APA 7."],
                ],
            }),
        ],
    },
    {
        "titulo": "7. Limitaciones y conclusiones",
        "bloques": [
            ("p", "Limitaciones: el estado de senderos es simulado (CONAF no expone API); "
                  "Open-Meteo solo cubre ~16 días, por lo que fechas lejanas quedan sin dato "
                  "climático y no se tratan como conflicto; la cuota gratuita de Groq es 200k "
                  "tokens/día; los actos usan Groq real y ClienteFalso queda para pruebas "
                  "deterministas; el crew CrewAI requiere key y no se ejecutó en la suite "
                  "(solo se prueba su construcción y la exigencia de key). La alternativa se elige por viabilidad y ranking "
                  "semántico, no por una regla de misma actividad/región; cuando no hay opción "
                  "viable, el agente lo dice."),
            ("p", "Conclusión: el agente cumple el encargo EP2. Integra tools de consulta, "
                  "escritura y razonamiento; usa LangGraph y LangChain; CrewAI queda opt-in "
                  "sin kickoff; mantiene memoria de corto y largo plazo con recuperación "
                  "semántica; planifica con un orden explícito; se adapta con evidencia "
                  "trazable; y documenta decisiones, pruebas y límites. El repositorio y este "
                  "informe quedan listos para evaluación."),
        ],
    },
]

REFERENCIAS = [
    "Chroma. (2026). Chroma documentation. https://docs.trychroma.com/",
    "CrewAI. (2026). CrewAI documentation. https://docs.crewai.com/",
    "Groq. (2026). GroqCloud documentation. https://console.groq.com/docs",
    "LangChain. (2026). LangGraph documentation. https://langchain-ai.github.io/langgraph/",
    "LangChain. (2026). LangChain Python documentation. https://python.langchain.com/",
    "Open-Meteo. (2026). Weather forecast API. https://open-meteo.com/",
    "Python Software Foundation. (2026). Python 3.13 documentation. https://docs.python.org/3.13/",
    "Reimers, N. y Gurevych, I. (2019). Sentence-BERT: Sentence embeddings using Siamese "
    "BERT-networks. https://arxiv.org/abs/1908.10084",
]


def _fuente(size, bold=False):
    nombre = "segoeuib.ttf" if bold else "segoeui.ttf"
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{nombre}", size)
    except OSError:
        return ImageFont.load_default()


def _texto_centrado(draw, caja, lineas, font, fill="black", gap=8):
    x0, y0, x1, y1 = caja
    alturas = []
    for ln in lineas:
        bb = draw.textbbox((0, 0), ln, font=font)
        alturas.append(bb[3] - bb[1])
    total = sum(alturas) + gap * (len(lineas) - 1)
    y = y0 + ((y1 - y0) - total) // 2
    for ln, h in zip(lineas, alturas):
        bb = draw.textbbox((0, 0), ln, font=font)
        w = bb[2] - bb[0]
        draw.text((x0 + ((x1 - x0) - w) // 2, y - bb[1]), ln, fill=fill, font=font)
        y += h + gap


def _caja(draw, xy, texto, fill=AZUL_CLARO, outline=AZUL, font=None, width=4):
    draw.rounded_rectangle(xy, radius=18, fill=fill, outline=outline, width=width)
    _texto_centrado(draw, xy, texto.split("\n"), font or _fuente(30))


def _flecha(draw, x1, y1, x2, y2, color=AZUL, width=5):
    draw.line([x1, y1, x2, y2], fill=color, width=width)
    if abs(x2 - x1) >= abs(y2 - y1):
        signo = 1 if x2 >= x1 else -1
        draw.polygon([(x2, y2), (x2 - 20 * signo, y2 - 10), (x2 - 20 * signo, y2 + 10)], fill=color)
    else:
        signo = 1 if y2 >= y1 else -1
        draw.polygon([(x2, y2), (x2 - 10, y2 - 20 * signo), (x2 + 10, y2 - 20 * signo)], fill=color)


def figura_arquitectura():
    W, H = 1800, 1000
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f = _fuente(30)
    fb = _fuente(32, bold=True)
    fs = _fuente(24)

    d.text((40, 22), "Flujo LangGraph (2 nodos)", fill=AZUL, font=fb)
    _caja(d, (40, 75, 330, 205), "Cliente\npedido + fecha\n+ sesión", font=f)
    _caja(d, (390, 75, 900, 205), "LangGraph\nplanificar  →  reservar (opt-in)", font=f)
    _caja(d, (960, 75, 1300, 205), "Respuesta\nitinerario + citas", fill=VERDE_CLARO, outline=VERDE, font=f)
    _caja(d, (1360, 75, 1760, 205), "crear_reserva\nescribe data/reservas/", fill=AMBAR_CLARO, outline=AMBAR, font=f)
    _flecha(d, 330, 140, 390, 140)
    _flecha(d, 900, 140, 960, 140)
    d.line([700, 205, 700, 245, 1560, 245, 1560, 205], fill=AMBAR, width=4)
    _flecha(d, 1560, 245, 1560, 205, color=AMBAR)
    d.text((1120, 215), "solo si --reservar y hay paquete", fill=AMBAR, font=fs)

    d.text((40, 260), "Dentro del nodo planificar: AgentePlanificador", fill=AZUL, font=fb)
    d.rounded_rectangle((40, 305, 1760, 655), radius=24, outline=AZUL, width=4)
    _caja(d, (80, 350, 420, 610), "RAG Chroma\n9 paquetes\n24 fragmentos\n\ncitas [F#]", font=f)
    _caja(d, (470, 350, 870, 610), "Tools de consulta\n\nclima Open-Meteo\nsenderos (JSON)\nguías (roster)\n\ncitas [T#]", font=f)
    _caja(d, (920, 350, 1270, 610), "Replanificador\n\nk=8\ncriterios duros\nprimera opción\nviable", font=f)
    _caja(d, (1320, 350, 1720, 610), "LLM Groq\n(gpt-oss-120b / 20b)\n\nnarra, no decide\nrespuesta con citas", fill=VERDE_CLARO, outline=VERDE, font=f)
    _flecha(d, 420, 480, 470, 480)
    _flecha(d, 870, 480, 920, 480)
    _flecha(d, 1270, 480, 1320, 480)

    _caja(d, (80, 720, 500, 930), "Memoria\n\ncorto plazo: 20 turnos\nlargo plazo: Chroma\nfiltro por sesión", fill=AMBAR_CLARO, outline=AMBAR, font=f)
    _caja(d, (560, 720, 980, 930), "Trazabilidad\n\ncada tool, descarte\ny decisión\nlogs/trace.jsonl", fill=GRIS_CLARO, outline=GRIS, font=f)
    _caja(d, (1040, 720, 1420, 930), "CrewAI (opcional)\n\nConsultor de\nverificación →\nRedactor", fill=(245, 240, 255), outline=(91, 61, 145), font=f)
    _caja(d, (1480, 720, 1720, 930), "Guardrails\n\ndominio 0,55\nsin inventar\ndatos", fill=ROJO_CLARO, outline=ROJO, font=f)
    _flecha(d, 250, 610, 250, 720, color=AMBAR)
    _flecha(d, 650, 610, 650, 720, color=GRIS)
    _flecha(d, 1180, 610, 1180, 720, color=(91, 61, 145))

    d.text((40, 960), "El código determinista decide; el LLM solo redacta. La reserva es el único efecto de escritura.",
           fill=GRIS, font=fs)
    img.save(FIG1)
    return FIG1


def figura_adaptacion():
    W, H = 1800, 760
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f = _fuente(27)
    fb = _fuente(30, bold=True)
    fs = _fuente(23)

    def lane(y, titulo, pasos):
        d.text((40, y - 55), titulo, fill=AZUL, font=fb)
        x = 40
        for i, (texto, fill, outline) in enumerate(pasos):
            ancho = 300
            _caja(d, (x, y, x + ancho, y + 150), texto, fill=fill, outline=outline, font=f)
            if i < len(pasos) - 1:
                _flecha(d, x + ancho, y + 75, x + ancho + 45, y + 75, color=outline)
            x += ancho + 45

    lane(90, "Caso E06 · ballenas en Corcovado · 2027-01-09",
         [("Pedido\nballenas + guía\nbiólogo", AZUL_CLARO, AZUL),
          ("RAG\nPAQ-005\nCorcovado", AZUL_CLARO, AZUL),
          ("Conflicto\nGUI-005 sin\nagenda", ROJO_CLARO, ROJO),
          ("Replanificador\ntemporada,\nsenderos, guía", AMBAR_CLARO, AMBAR),
          ("PAQ-003\npingüinos, misma\nregión · viable", VERDE_CLARO, VERDE)])

    lane(430, "Caso E10 · trekking en Torres del Paine · 2026-12-04",
         [("Pedido\ntrekking\nexigente", AZUL_CLARO, AZUL),
          ("RAG\nPAQ-002\nTorres del Paine", AZUL_CLARO, AZUL),
          ("Conflicto\nsenda-base-torres\ncerrada", ROJO_CLARO, ROJO),
          ("Replanificador\nsin candidato\nviable", AMBAR_CLARO, AMBAR),
          ("Respuesta honesta\npaquete_id = None\nno inventa", GRIS_CLARO, GRIS)])

    d.text((40, 690), "La decisión se registra en el trace; el texto final explica el cambio y cita la fuente.",
           fill=GRIS, font=fs)
    img.save(FIG2)
    return FIG2


def _sombreado(celda, color_hex):
    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    tcPr.append(shd)


def _borde_inferior(parrafo, color="1F3864", size=8):
    pPr = parrafo._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    pPr.append(pbdr)


def _campo(parrafo, instruccion):
    # Campo complejo con valor inicial: Word lo actualiza al abrir/imprimir.
    run = parrafo.add_run()
    run.font.size = Pt(7.5)
    run.font.name = "Segoe UI"
    run.font.color.rgb = RGBColor(*GRIS)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruccion} "
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for nodo in (begin, instr, sep, txt, end):
        run._r.append(nodo)


def _par(doc, texto, size=9.4, bold=False, italic=False, color=None, align=None,
         space_after=3, space_before=0, line=1.0):
    p = doc.add_paragraph()
    r = p.add_run(texto)
    r.bold = bold
    r.italic = italic
    r.font.size = Pt(size)
    r.font.name = "Segoe UI"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Segoe UI")
    if color:
        r.font.color.rgb = RGBColor(*color)
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing = line
    return p


def _titulo(doc, texto):
    p = _par(doc, texto, size=11.5, bold=True, color=AZUL, space_before=7, space_after=2)
    _borde_inferior(p)
    return p


def _tabla(doc, spec):
    headers, rows, widths = spec["headers"], spec["rows"], spec["widths"]
    if spec.get("caption"):
        _par(doc, spec["caption"], size=8.0, italic=True, color=GRIS, space_after=2)
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for j, w in enumerate(widths):
        for cell in t.columns[j].cells:
            cell.width = Inches(w)
    for j, h in enumerate(headers):
        c = t.cell(0, j)
        c.text = ""
        p = c.paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(7.6)
        r.font.name = "Segoe UI"
        r.font.color.rgb = RGBColor(255, 255, 255)
        p.paragraph_format.space_after = Pt(0)
        _sombreado(c, "1F3864")
    for i, fila in enumerate(rows, start=1):
        for j, val in enumerate(fila):
            c = t.cell(i, j)
            c.text = ""
            p = c.paragraphs[0]
            r = p.add_run(val)
            r.font.size = Pt(7.6)
            r.font.name = "Segoe UI"
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            if i % 2 == 0:
                _sombreado(c, "EEF2F8")
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return t


def _figura(doc, nombre, caption):
    ruta = DOCS / nombre
    doc.add_picture(str(ruta), width=Inches(6.9))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    _par(doc, caption, size=8.0, italic=True, color=GRIS,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)


def build_docx():
    figura_arquitectura()
    figura_adaptacion()
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.top_margin = Inches(0.65)
    sec.bottom_margin = Inches(0.65)
    sec.left_margin = Inches(0.75)
    sec.right_margin = Inches(0.75)

    st = doc.styles["Normal"]
    st.font.name = "Segoe UI"
    st.font.size = Pt(9.4)
    st.paragraph_format.space_after = Pt(3)
    st.paragraph_format.line_spacing = 1.0

    _par(doc, TITULO, size=16.5, bold=True, color=AZUL,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _par(doc, SUBTITULO, size=10.2, color=GRIS,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=1)
    _par(doc, META, size=8.6, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=1)
    _par(doc, REPO, size=8.6, color=AZUL, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=5)

    _par(doc, "Resumen", size=9.2, bold=True, color=AZUL, space_before=2, space_after=1)
    _par(doc, RESUMEN, size=9.0, italic=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=2)

    for seccion in SECCIONES:
        _titulo(doc, seccion["titulo"])
        for bloque in seccion["bloques"]:
            tipo = bloque[0]
            if tipo == "p":
                _par(doc, bloque[1], align=WD_ALIGN_PARAGRAPH.JUSTIFY)
            elif tipo == "figura":
                _figura(doc, bloque[1], bloque[2])
            elif tipo == "tabla":
                _tabla(doc, bloque[1])

    _titulo(doc, "Referencias")
    for ref in REFERENCIAS:
        p = doc.add_paragraph()
        r = p.add_run(ref)
        r.font.size = Pt(8.2)
        r.font.name = "Segoe UI"
        pf = p.paragraph_format
        pf.left_indent = Inches(0.25)
        pf.first_line_indent = Inches(-0.25)
        pf.space_after = Pt(1.5)
        pf.line_spacing = 1.0

    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = footer.add_run("ISY0101 · EP2 · Agente de ecoturismo · Página ")
    r.font.size = Pt(7.5)
    r.font.name = "Segoe UI"
    r.font.color.rgb = RGBColor(*GRIS)
    _campo(footer, "PAGE")
    r2 = footer.add_run(" de ")
    r2.font.size = Pt(7.5)
    r2.font.name = "Segoe UI"
    r2.font.color.rgb = RGBColor(*GRIS)
    _campo(footer, "NUMPAGES")

    doc.save(DOCX)
    print("OK:", DOCX)
    print("OK:", FIG1)
    print("OK:", FIG2)


if __name__ == "__main__":
    build_docx()
