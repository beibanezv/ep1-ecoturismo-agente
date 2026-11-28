# Agente de Itinerarios — Ecoturismo Sur de Chile

**ISY0101 · Ingeniería de Soluciones con IA · prototipo EP2 seguido en EP3/EFT**

Agente que arma itinerarios de ecoturismo personalizados (sur de Chile) y
los **replanifica automáticamente** cuando algo invalida el plan: sendero
cerrado, mal clima, guía no disponible o fecha fuera de temporada. La memoria
por sesión (corto + largo plazo) y el tool de escritura (reserva) se
implementaron en EP2. `agent/orquestacion.py` expone un grafo LangGraph y un
crew CrewAI como módulos, pero la UI y la CLI llaman directamente a
`planificar()`: no se afirma que LangGraph sea el runtime ni que CrewAI se
haya ejecutado. Si ninguna alternativa del top-8 recuperado sirve, lo dice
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

## Arquitectura (estado real verificado)

```mermaid
graph TB
    U[UI Streamlit / CLI<br/>consulta + fecha] --> LOOP[AgentePlanificador.planificar<br/>RAG + tools + guardrails]
    LOOP --> MEM[(Memoria<br/>JSON corto plazo<br/>+ Chroma largo plazo)]
    LOOP --> RAG[(ChromaDB<br/>26 paquetes)]
    LOOP --> CLI[Tool clima<br/>Open-Meteo real]
    LOOP --> SEN[Tool senderos<br/>trail_status]
    LOOP --> GUI[Tool guía<br/>roster interno]
    LOOP --> RES[Tool escritura<br/>crear_reserva]
    LOOP --> LLM[Groq<br/>120b final / 20b dev]
    MOD[agent/orquestacion.py<br/>LangGraph / CrewAI disponibles] -.no es runtime.-> LOOP
    MOD -.CrewAI sin kickoff.-> CREW[Consultor de verificación → Redactor]
    U --> RESP[Itinerario + citas<br/>+ solicitud opcional]
    LOOP -.trace.-> LOG[logs/trace.jsonl]
    LOOP -.opt-in.-> LS[LangSmith]
```

La UI y la CLI ejecutan directamente `AgentePlanificador.planificar()`; la
escritura requiere un botón explícito y la validación de vigencia de la
preparación. `build_grafo()` existe como módulo, no como runtime de la demo;
`crear_crew()` construye objetos y no se ha ejecutado con `kickoff`. La memoria
y el replanificador viven dentro de `AgentePlanificador`. Decisiones D11–D14 en
`agents.md §2` y `§8`.

## Datos

- `data/internal/paquetes/`: 26 paquetes (región, actividad, dificultad,
  temporada, guía, itinerario con senderos).
- `data/internal/guias_roster.json`: 7 guías con fechas de disponibilidad.
- `data/external/trail_status.json`: estado de 32 senderos (dato simulado,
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

# 4. Módulo LangGraph disponible (no es el runtime de la UI/CLI)
uv run python -c "from agent.llm_client import ClienteFalso; from agent.orquestacion import build_grafo; from agent.reasoning_loop import AgentePlanificador; g = build_grafo(AgentePlanificador(llm=ClienteFalso())); print(g.invoke({'consulta': 'kayak suave para principiantes en Chiloe', 'fecha': '2026-12-08', 'sesion_id': 'demo1'})['paquete_id'])"

# 5. Pruebas y evaluaciones
uv run python -m pytest -q -m "not integracion"
uv run python -m tests.eval_agent
uv run python -m tests.eval_agent --validacion
```

La selección `-m "not integracion"` es la suite offline: no usa Groq, SMTP,
red real ni descargas; `-m integracion` queda reservado a corridas autorizadas
con servicios reales. Las evaluaciones ejecutadas en esta sesión usaron
`ClienteFalso` y stub de clima; no prueban consistencia de Groq real.

## Interfaz Streamlit

```powershell
uv run streamlit run app.py --server.port 8502 --server.address 127.0.0.1
```

Abre `http://127.0.0.1:8502` (Mesa de Viaje).

1. Describe el paseo y escribe la fecha de inicio en formato `AAAA-MM-DD`.
2. Pulsa **Verificar condiciones** para ver el itinerario y sus advertencias.
3. Pulsa **Revisar solicitud** para ver los datos antes de registrarla.
   El registro queda pendiente y no confirma cupos.

**Pedir ayuda para elegir** abre el chat si aún no tienes un paseo o una
fecha. **Ver fuentes y comprobaciones** aparece con una respuesta.
En el panel lateral puedes cargar **Casos de demostración** sin ejecutarlos
y acceder a las **Herramientas de evaluación**. El **Modo determinista** viene
activo: no consume cuota de Groq ni consulta el pronóstico real.

**Consultar sin preparar itinerario**, en las herramientas de evaluación,
usa `planificar(..., modo="consulta")`: responde la duda
con RAG y memoria, sin elegir paquete ni reservar. Si la consulta está fuera del
ámbito de ecoturismo, el LLM redacta una redirección breve sin contestar el tema
ajeno ni ejecutar herramientas de clima, senderos o guías. Los turnos sociales
(saludos, agradecimientos, despedidas y ayuda) también los redacta el LLM, sin
recuperar paquetes. En ambos casos no hay paquete reservable ni fuentes inventadas;
si falla el proveedor o responde vacío, se usa un texto de respaldo y se registra
`respaldo_alcance` en la traza. El modo determinista sigue sin usar Groq:
simula respuestas distintas para saludo, agradecimiento y despedida.

El **Chat** usa `AgentePlanificador.conversar`: recibe el diálogo visible y un
índice compacto del catálogo local, con citas estables y sugerencias del RAG. Desde el saludo presenta
actividades reales y ayuda a elegir con una pregunta útil por turno; después
puede comparar paquetes y retomar preferencias sin exigir códigos internos.
Solo pide elegir paquete y una fecha exacta; no recopila alojamiento, alimentación
ni traslados. La selección validada se conserva aparte del historial. Con ambos
datos aparece **Preparar este itinerario** dentro del chat: verifica el paquete
elegido. Si no puede prepararlo, mantiene abierta la conversación para elegir
otra opción. No aplica la fecha del caso de demostración ni confirma cupos
o reservas desde la conversación. Registrar una solicitud sigue siendo una acción separada y
usa la fecha de la propuesta revisada. Cambiar paquete/fecha o fallar la consulta
invalida las acciones anteriores. **Limpiar chat** elimina contexto y borrador. El modo determinista
solo simula la orientación; la conversación natural requiere Groq real.

Si la verificación falla, el chat muestra el motivo y permite buscar otras fechas
del mismo paseo o paseos similares para el mismo día. Las opciones se filtran
por temporada y agenda de inicio del guía, sin pedir al modelo que sugiera fechas.
Las fechas se ordenan por cercanía al día solicitado.
Cada opción ejecuta la revisión completa sin salir del chat. La preselección
no confirma cupos, clima o senderos, y no registra una reserva.

Con una propuesta en pantalla, **Mapa aproximado del itinerario** muestra los
lugares del catálogo con coordenadas verificadas. Es una referencia visual, no
una ruta de navegación ni puntos de encuentro confirmados; si algún día no tiene
coordenadas, se indica en el subtítulo.

Tras cambiar módulos del agente, reinicie el proceso Streamlit, no solo la
página: una sesión abierta puede seguir usando módulos Python ya importados.

**Avisos en consola:** Hugging Face puede advertir que falta `HF_TOKEN` al
consultar/descargar embeddings públicos; no es un fallo si los pesos cargan.
El token es opcional y mejora los límites de descarga. Un `403` de LangSmith
significa que el servicio rechaza las trazas (clave, permisos, proyecto o
endpoint). Para usar la app sin ese servicio, deje `LANGSMITH_TRACING="false"`
en `.env` y reinicie Streamlit. Los logs locales y Groq siguen funcionando.
Activarlo requiere `LANGSMITH_TRACING="true"` y una clave con acceso válido;
tener solo una clave ya no activa envíos externos.

En **Revisar solicitud**, el nombre y el correo son opcionales. Si escribes un
correo, primero debes abrir **Vista previa del correo**. En modo Groq,
**Registrar y enviar correo** intenta enviar exactamente ese mensaje por SMTP.
El agente **Corresponsal** (`agent/corresponsal.py`) redacta el aviso
con los datos de la solicitud y del paquete (si el LLM
falla o intenta colar un paquete/dato que no corresponde, cae a una plantilla
determinista con los mismos datos).
La vista previa no envía nada; si cambias el destinatario debes revisarla de
nuevo. En modo determinista no se envía correo. El saludo es «Hola,» sin nombre: los casos de demostración no
tienen cliente y el Corresponsal no debe inferirlo. El mensaje usa párrafos y
secciones claras, y sale en texto plano y HTML. Configura en `.env`
`SMTP_USER` (tu Gmail) y `SMTP_PASS` (contraseña de aplicación de Google,
requiere 2FA). Sin esas claves la solicitud se registra igual y la UI avisa que
el correo no partió.

Flujo Ballenas: carga el caso → **Verificar condiciones** → PAQ-005 → PAQ-003
con conflicto de guía visible. Flujo Kayak: carga el caso → **Verificar
condiciones** → PAQ-001 → **Revisar solicitud** → **Registrar solicitud**.
Si falla la red o la cuota, usa el modo determinista y dilo
explícitamente.

Cuaderno con ejemplos paso a paso: `notebooks/demo.ipynb`.

### Panel de observabilidad

En **Herramientas de evaluación → Ver métricas y trazas**, la sección **Observabilidad** muestra la última
corrida y el histórico de `logs/metricas.jsonl`: latencia total y por fase,
memoria pico, tasa de error y percentiles p50/p95. La latencia por fase sale de
`span.duration_ms` (spans reales); si la traza es antigua y no tiene spans, el
panel muestra **N/D** en vez de inferir tiempos de `t_ms`. La memoria pico es la
de `tracemalloc` del proceso Python (pico de asignaciones de Python, no RSS ni
CPU total). `Trazador` es de un solo proceso y no es thread-safe: no compartir
una instancia entre hilos. El panel de **Trazabilidad** filtra por `trace_id` y
muestra los últimos eventos de esa petición; tanto la UI como el CLI
(`--pasos`) filtran por ese identificador.

## Pruebas

- Pruebas automatizadas (`tests/`, `uv run python -m pytest -q -m "not integracion"`):
  RAG y replanificación, memoria y reserva, construcción del grafo LangGraph y
  del crew CrewAI (sin `kickoff`), modo consulta y correo de confirmación
  (corresponsal + validación SMTP, sin red), conversación y respaldo ante fallos
  del LLM, cierre de chat, selección/fecha y preparación desde el diálogo,
  retorno de fallos de verificación al chat con alternativas de un clic,
  cobertura del mapa, trazabilidad y alineación documental. El índice Chroma se
  lee en modo local; las llamadas de red están bloqueadas en la suite offline.
- 12 casos de evaluación (`tests/eval_dataset.json`): sin conflicto,
  replanificación por sendero/clima/guía/temporada, casos sin alternativa en el
  top-8 recuperado y citas. Última corrida determinista: 10/10 ejecutados;
  2 casos marcados `solo_groq` quedan fuera del denominador. El conjunto
  independiente `tests/eval_validacion.json` cerró 12/12 con ClienteFalso:
  reproducibilidad del contrato, no calidad factual de Groq.
- Métricas RAG (`tests/metricas_rag.py`): Precision@1 0,92 / MRR 0,92;
  context precision 0,26 y context recall 1,00; validez de citas 1,00 y
  cumplimiento de contrato 0,83. No se reportan fidelidad/relevancia como 1,00:
  la revisión humana está pendiente en `docs/revision_humana_ep3.md`.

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
- Corrida controlada reproducible (`scripts/medir_ep3.py`, run_id
  `ep3-20261124T061621Z`): 30 peticiones (1 warm-up, 29 medidas), media
  324,99 ms, p50 300,40 ms, p95 406,00 ms, pico Python 312,7 KB, sin errores
  técnicos. Evidencia en `docs/evidencia/ep3-20261124T061621Z/` (`lote.json`,
  `mediciones.csv`, `dashboard.html`). No hay línea base comparable.
- Captura histórica del panel: `docs/dashboard_ep3.png` (otra corrida, no la
  evidencia actual).

## Entregables EFT

- Informe académico: `docs/EFT_ISY0101_Informe.pdf` y `.docx`, con diagramas,
  tablas de resultados y declaración de uso de IA.
- Notebook de Colab con todo el código y los datos: `notebooks/EFT_ISY0101_Colab.ipynb`
  (generado por `scripts/gen_notebook_eft.py`).
- Guion de defensa individual de 10 minutos: `docs/GUION_DEFENSA_EFT.md`.
- Mapa RA/IL → código y evidencia real: `docs/MAPA_APRENDIZAJES_ISY0101.md`.
- Video de demostración de la grabación de pantalla (flujo local con Groq real):
  [ver o descargar el video](https://github.com/beibanezv/ep1-ecoturismo-agente/releases/download/eft-video-2026-11-28/Grabacion.2026-11-28.182022.mp4).
  Se publicó como asset de un Release porque pesa 173 MB y GitHub no admite
  archivos de más de 100 MB dentro del repositorio.
- Pendiente antes de entregar: completar nombre, sección, docente y las dos
  reflexiones personales del informe (redactadas sin IA).

## Notas

- Declaración de herramientas IA: el desarrollo usó asistentes de IA para
  apoyo en redacción y generación de código; el estudiante debe completar los
  usos y citas concretos antes de entregar. No hay revisión humana de
  fidelidad/relevancia realizada en esta sesión (`docs/revision_humana_ep3.md`).
- El estado de senderos es simulado (no existe API pública) y el clima solo
  cubre fechas cercanas (~16 días); para fechas lejanas la decisión se apoya
  en las demás fuentes.
- `chroma_db/` se genera con la ingesta (está en `.gitignore`); si se
  actualizan dependencias que cambien chromadb, borrar la carpeta y reingestar.
- Informe EP2 en `docs/EP2_ISY0101_Informe.pdf` (y `.docx`); el informe EP1
  queda como referencia histórica en `docs/EP1_ISY0101_Informe.docx`.
