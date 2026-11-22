# Agente de Itinerarios — Ecoturismo Sur de Chile

**ISY0101 · Ingeniería de Soluciones con IA · Evaluación Parcial 2 (35%)**

Agente que arma itinerarios de ecoturismo personalizados (sur de Chile) y
los **replanifica automáticamente** cuando algo invalida el plan: sendero
cerrado, mal clima, guía no disponible o fecha fuera de temporada. Novedad
EP2: **memoria por sesión** (corto + largo plazo), **tool de escritura**
(reserva) y **orquestación con LangGraph** (CrewAI queda como módulo opt-in,
sin `kickoff`). Si ninguna alternativa del top-8 recuperado sirve, lo dice
honestamente sin forzar un paquete.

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
itinerario (puerta fuera-de-dominio por distancia Chroma). Si pide un destino
fuera del sur de Chile (p. ej. Viña del Mar o Valparaíso), rechaza con
honestidad: la agencia no cubre esa zona y nunca ofrece un paquete de otra
región solo porque la actividad calce.

## Arquitectura (EP2)

```mermaid
graph TB
    U[Cliente<br/>consulta + fecha] --> G[LangGraph<br/>planificar → reservar?]
    G --> LOOP[AgentePlanificador<br/>RAG + tools + guardrails]
    LOOP --> MEM[(Memoria<br/>JSON corto plazo<br/>+ Chroma largo plazo)]
    LOOP --> RAG[(ChromaDB<br/>16 paquetes)]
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
itinerarios) es un módulo opt-in cableado, requiere `GROQ_API_KEY` y no se ha
ejecutado con `kickoff`; la suite solo verifica que falla sin clave. Decisiones
D11–D14 en `agents.md §2` y `§8`.

## Datos

- `data/internal/paquetes/`: 16 paquetes (región, actividad, dificultad,
  temporada, guía, itinerario con senderos).
- `data/internal/guias_roster.json`: 5 guías con fechas de disponibilidad.
- `data/external/trail_status.json`: estado de 17 senderos (dato simulado,
  a modo de fuente externa).
- `memoria/sesiones.json`: buffer de corto plazo por sesión (se crea solo).
- `data/reservas/`: reservas registradas con el tool de escritura.

## Cómo ejecutarlo

Requisitos: Python 3.13, [uv](https://docs.astral.sh/uv/) y una API key
gratuita de [Groq](https://console.groq.com).

```powershell
uv sync
# Crea .env solo si no existe; NO lo sobrescribas si ya tiene tu GROQ_API_KEY.
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

uv run python -m ingestion.ingest
uv run python scripts/reset_demo.py

# 1. Itinerario real con Groq (sin --falso)
uv run python main.py "kayak suave para principiantes en Chiloe" --fecha 2026-12-08

# 2. Modo offline (respuestas fijas, sin gastar API)
uv run python main.py "trekking exigente en Torres del Paine" --fecha 2026-12-15 --falso

# 3. Memoria de sesión y reserva (turno 2 cita memoria:demo1)
uv run python main.py "kayak suave para principiantes en Chiloe" --fecha 2026-12-08 --sesion demo1
uv run python main.py "kayak tranquilo en Chiloe para principiantes" --fecha 2026-12-08 --sesion demo1 --reservar --cliente "Ana"

# 4. Orquestación LangGraph (programático)
uv run python -c "from agent.llm_client import ClienteFalso; from agent.orquestacion import build_grafo; from agent.reasoning_loop import AgentePlanificador; g = build_grafo(AgentePlanificador(llm=ClienteFalso())); print(g.invoke({'consulta': 'kayak suave para principiantes en Chiloe', 'fecha': '2026-12-08', 'sesion_id': 'demo1'})['paquete_id'])"

# 5. Pruebas y evaluaciones
uv run python -m pytest -q
uv run python -m tests.eval_agent
```

## Interfaz Streamlit (demo EP2)

```powershell
uv run streamlit run app.py --server.port 8502 --server.address 127.0.0.1
```

Abre `http://127.0.0.1:8502` (Mesa de Viaje). Usa **Groq real por defecto**; el
toggle `Determinista` activa `ClienteFalso` y muestra `DETERMINISTA · SIN GROQ`.
La interfaz sí incluye sesión, memoria, conflicto, traza y reserva, y reutiliza
`AgentePlanificador.planificar` y `crear_reserva`.

El botón **Consultar** usa `planificar(..., modo="consulta")`: responde la duda
con RAG y memoria, sin elegir paquete ni reservar. Si la consulta está fuera del
ámbito de ecoturismo, muestra el mismo rechazo explícito con ejemplos, sin
gastar LLM.

Al registrar la reserva, el campo **Correo del cliente** activa la confirmación
real por Gmail: el agente **Corresponsal** (`agent/corresponsal.py`) redacta el
correo con Groq usando solo los datos de la reserva y del paquete (si el LLM
falla o intenta colar un paquete/dato que no corresponde, cae a una plantilla
determinista con los mismos datos) y `tools/correo.py` lo envía por SMTP.
Configura en `.env` `SMTP_USER` (tu Gmail) y `SMTP_PASS` (contraseña de
aplicación de Google, requiere 2FA). Sin esas claves la reserva se registra
igual y la UI avisa que el correo no partió.

Flujo Ballenas: caso rápido → **Preparar itinerario** → PAQ-005 → PAQ-003 con
conflicto de guía visible. Flujo Kayak: caso rápido → PAQ-001 → **Registrar
reserva**. Ejecuta `uv run python scripts/reset_demo.py` antes y después de la
demo. Si falla la red o la cuota, usa el CLI con `--falso` como plan B y dilo
explícitamente.

Cuaderno con ejemplos paso a paso: `notebooks/demo.ipynb`.

### Panel de observabilidad

Debajo de la conversación, la sección **Observabilidad** muestra la última
corrida y el histórico de `logs/metricas.jsonl`: latencia total y por fase
(según `t_ms` de `logs/trace.jsonl`), memoria pico (`tracemalloc`), tasa de
error y percentiles p50/p95. El panel de **Trazabilidad** sigue mostrando los
últimos 18 eventos del agente.

## Pruebas

- 46 pruebas automatizadas (`tests/`), 46/46 en esta máquina (2026-11-22):
  RAG y replanificación, memoria y reserva, grafo LangGraph, construcción del
  crew CrewAI (sin `kickoff`), modo consulta y correo de confirmación
  (corresponsal + validación SMTP, sin red). Requieren `chroma_db/` y red para Open-Meteo.
- 12 casos de evaluación (`tests/eval_dataset.json`): sin conflicto,
  replanificación por sendero/clima/guía/temporada, casos sin alternativa en el
  top-8 recuperado y citas. Resultado: 12/12.
- Métricas RAG (`tests/metricas_rag.py`): Precision@1 1,00 / MRR 1,00 son
  consistentes por construcción (el top-1 inicial siempre encabeza la lista);
  context precision 0,28 mide la unión de recuperación inicial + replan.

## Entregables EP2

- Informe (4 páginas, APA 7): `docs/EP2_ISY0101_Informe.pdf` y
  `docs/EP2_ISY0101_Informe.docx`.
- Evidencia reproducible con Groq real: `docs/evidencia-acto1.txt` (PAQ-001 sin
  conflicto), `docs/evidencia-acto2.txt` (PAQ-005 → PAQ-003 por guía no
  disponible) y `docs/evidencia-memoria-reserva.txt` (memoria + reserva).
- Diagramas: `docs/figura-1-arquitectura.png` y
  `docs/figura-2-adaptacion.png`.

## Entregables EP3

- Informe (5 páginas, APA 7): `docs/EP3_ISY0101_Informe.pdf` y
  `docs/EP3_ISY0101_Informe.docx`, generados desde `docs/INFORME_EP3.md` con
  `scripts/gen_informe_ep3.py`.
- Corrida controlada de 50 consultas en modo determinista:
  `scripts/medir_ep3.py` → `logs/metricas_ep3.jsonl` y `docs/metricas_ep3.csv`
  (media 410,08 ms, p50 365,72 ms, p95 545,89 ms, 0 % de error).
- Captura real del panel: `docs/dashboard_ep3.png`.

## Entregables EFT

- Informe académico: `docs/EFT_ISY0101_Informe.pdf` y `.docx`, con diagramas,
  tablas de resultados y declaración de uso de IA.
- Notebook de Colab con todo el código y los datos: `notebooks/EFT_ISY0101_Colab.ipynb`
  (generado por `scripts/gen_notebook_eft.py`).
- Guion de defensa individual de 10 minutos: `docs/GUION_DEFENSA_EFT.md`.
- Pendiente antes de entregar: completar nombre, sección, docente y las dos
  reflexiones personales del informe (redactadas sin IA).

## Notas

- El estado de senderos es simulado (no existe API pública) y el clima solo
  cubre fechas cercanas (~16 días); para fechas lejanas la decisión se apoya
  en las demás fuentes.
- `chroma_db/` se genera con la ingesta (está en `.gitignore`); si se
  actualizan dependencias que cambien chromadb, borrar la carpeta y reingestar.
- Informe EP2 en `docs/EP2_ISY0101_Informe.pdf` (y `.docx`); el informe EP1
  queda como referencia histórica en `docs/EP1_ISY0101_Informe.docx`.
