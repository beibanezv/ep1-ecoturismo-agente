# Agente de Itinerarios — Ecoturismo Sur de Chile

**ISY0101 · Ingeniería de Soluciones con IA · Evaluación Parcial 2 (35%)**

Agente que arma itinerarios de ecoturismo personalizados (sur de Chile) y
los **replanifica automáticamente** cuando algo invalida el plan: sendero
cerrado, mal clima, guía no disponible o fecha fuera de temporada. Novedad
EP2: **memoria por sesión** (corto + largo plazo), **tool de escritura**
(reserva) y **orquestación con LangGraph + CrewAI**. Si ninguna alternativa
sirve, lo dice honestamente sin forzar un paquete.

## Cómo funciona

1. Busca el paquete que mejor calza con lo pedido (búsqueda semántica sobre
   base local ChromaDB) y recupera recuerdos de la sesión (memoria largo plazo).
2. Verifica el estado de los senderos, el clima (Open-Meteo, sin API key) y la
   disponibilidad del guía, siguiendo un plan explícito priorizado.
3. Si hay conflicto, busca otro paquete viable y explica el cambio.
4. Opcional: registra la reserva elegida (`data/reservas/`, tool de escritura).
5. Responde con el itinerario final y las citas de cada fuente.
6. Guarda el turno en la memoria de la sesión y todo queda registrado en
   `logs/trace.jsonl` para trazabilidad.

Si la consulta no tiene relación con turismo, el programa lo indica y no arma
itinerario (puerta fuera-de-dominio por distancia Chroma).

## Arquitectura (EP2)

```mermaid
graph TB
    U[Cliente<br/>consulta + fecha] --> G[LangGraph<br/>planificar → reservar?]
    G --> LOOP[AgentePlanificador<br/>RAG + tools + guardrails]
    LOOP --> MEM[(Memoria<br/>JSON corto plazo<br/>+ Chroma largo plazo)]
    LOOP --> RAG[(ChromaDB<br/>9 paquetes + guías)]
    LOOP --> CLI[Tool clima<br/>Open-Meteo real]
    LOOP --> SEN[Tool senderos<br/>trail_status]
    LOOP --> GUI[Tool guía<br/>roster interno]
    LOOP --> RES[Tool escritura<br/>crear_reserva]
    LOOP --> LLM[Groq<br/>120b final / 20b dev]
    G -.opt-in.-> CREW[CrewAI<br/>Consultor de verificación → Redactor de itinerarios]
    G --> RESP[Itinerario + citas<br/>+ reserva opcional]
    LOOP -.trace.-> LOG[logs/trace.jsonl]
    LOOP -.opt-in.-> LS[LangSmith]
```

Roles: el grafo LangGraph tiene dos nodos, `planificar` (todo el ciclo RAG →
tools → replanificación → LLM → memoria) y `reservar` (solo si se pidió reserva
y hay paquete). La memoria y el replanificador viven dentro de
`AgentePlanificador`. El crew CrewAI (Consultor de verificación → Redactor de
itinerarios) es opt-in, requiere `GROQ_API_KEY` y no se ejecuta en la suite
determinista. Decisiones D11–D14 en `agents.md §2` y `§8`.

## Datos

- `data/internal/paquetes/`: 9 paquetes (región, actividad, dificultad,
  temporada, guía, itinerario con senderos).
- `data/internal/guias_roster.json`: 5 guías con fechas de disponibilidad.
- `data/external/trail_status.json`: estado de 14 senderos (dato simulado,
  a modo de fuente externa).
- `memoria/sesiones.json`: buffer de corto plazo por sesión (se crea solo).
- `data/reservas/`: reservas registradas con el tool de escritura.

## Cómo ejecutarlo

Requisitos: Python 3.13, [uv](https://docs.astral.sh/uv/) y una API key
gratuita de [Groq](https://console.groq.com).

```bash
uv sync
cp .env.example .env   # pegar la GROQ_API_KEY dentro del .env

# 1. Cargar los datos a la base local
uv run python -m ingestion.ingest

# 2. Pedir un itinerario (usa el modelo de Groq)
uv run python main.py "kayak suave para principiantes en Chiloe" \
    --fecha 2026-12-08

# 3. Modo demo (respuestas fijas, sin gastar API)
uv run python main.py "trekking exigente en Torres del Paine" \
    --fecha 2026-12-15 --falso

# 4. Conversación con memoria (el 2do turno cita memoria:demo1 como fuente)
uv run python main.py "kayak suave para principiantes en Chiloe" \
    --fecha 2026-12-08 --sesion demo1 --falso
uv run python main.py "kayak tranquilo en Chiloe para principiantes" \
    --fecha 2026-12-08 --sesion demo1 --falso
# ^ en "Fuentes citadas" aparece memoria:demo1 (recuerdo semántico del turno 1)

# 5. Registrar la reserva del paquete elegido (tool de escritura)
uv run python main.py "kayak tranquilo en Chiloe para principiantes" \
    --fecha 2026-12-08 --sesion demo1 --reservar --cliente "Ana" --falso
# ^ "Reserva registrada: PAQ-001 (...) el 2026-12-08 para Ana" en data/reservas/

# 6. Orquestación LangGraph (programático)
uv run python -c "
from agent.llm_client import ClienteFalso
from agent.orquestacion import build_grafo
from agent.reasoning_loop import AgentePlanificador
g = build_grafo(AgentePlanificador(llm=ClienteFalso()))
print(g.invoke({'consulta': 'kayak suave para principiantes en Chiloe',
      'fecha': '2026-12-08', 'sesion_id': 'demo1'})['paquete_id'])
"

# 7. Correr las pruebas
uv run python -m pytest -q
uv run python -m tests.eval_agent
```

Interfaz web simple para la demostración: `uv run streamlit run app.py`. Cuaderno con ejemplos paso a
paso: `notebooks/demo.ipynb`.

## Pruebas

- 25 pruebas automatizadas (`tests/`), todas pasando (verificado 2026-10-19):
  RAG y replanificación, memoria y reserva, orquestación LangGraph/CrewAI.
- 12 casos de evaluación (`tests/eval_dataset.json`): sin conflicto,
  replanificación por sendero/clima/guía/temporada, casos sin alternativa y
  citas. Resultado: 12/12.
- Métricas RAG: Precision@1 1,00 / MRR 1,00 (`tests/metricas_rag.py`);
  context precision 0,28 porque el top-5 incluye distractores.

## Entregables EP2

- Informe (4 páginas, APA 7): `docs/EP2_ISY0101_Informe.pdf` y
  `docs/EP2_ISY0101_Informe.docx`.
- Evidencia reproducible: `docs/evidencia-acto1.txt` (PAQ-001 sin conflicto),
  `docs/evidencia-acto2.txt` (PAQ-005 → PAQ-003 por guía no disponible) y
  `docs/evidencia-memoria-reserva.txt` (memoria de sesión + reserva).
- Diagramas: `docs/figura-1-arquitectura.png` y
  `docs/figura-2-adaptacion.png`.

## Notas

- El estado de senderos es simulado (no existe API pública) y el clima solo
  cubre fechas cercanas (~16 días); para fechas lejanas la decisión se apoya
  en las demás fuentes.
- `chroma_db/` se genera con la ingesta (está en `.gitignore`); si se
  actualizan dependencias que cambien chromadb, borrar la carpeta y reingestar.
- Informe EP2 en `docs/EP2_ISY0101_Informe.pdf` (y `.docx`); el informe EP1
  queda como referencia histórica en `docs/EP1_ISY0101_Informe.docx`.
