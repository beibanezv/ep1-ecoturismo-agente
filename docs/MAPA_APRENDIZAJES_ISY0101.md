# Mapa de aprendizajes ISY0101 → evidencia real del proyecto

Guía breve para preparar la defensa de 10 minutos. Relaciona cada resultado de
aprendizaje (RA/IL) con un símbolo que existe en este repositorio y una prueba o
evidencia ejecutable. **No sustituye al informe académico** (`docs/EFT_ISY0101_Informe.pdf`).

Estado: `demostrado` = hay prueba local reproducible; `parcial` = hay código y
evidencia acotada; `pendiente` = requiere ejecución humana, red o autorización.
La regla del 50% de tecnologías vistas en clase es un concepto guía del curso,
**no exige** usar todo el temario ni todos los frameworks. Las decisiones y
justificaciones personales se completan en H01.

| RA/IL | Concepto visto | Archivo / símbolo real | Test o evidencia | Qué se puede mostrar | Estado y limitación |
|---|---|---|---|---|---|
| RA1/IL1.1 | Proveedor LLM, API, entorno | `agent/llm_client.py`: `ClienteGroq`, `ClienteLangChain`, `ClienteFalso`; `.env.example` | `tests/test_observabilidad.py`, `verify_groq.py` | Conmutar entre modo real y determinista sin cambiar el contrato `completar()` | **demostrado** con falso; credenciales y cuota reales quedan para H03 |
| RA1/IL1.2 | Roles, prompts, contexto y formato | `agent/prompts.py`, `agent/asesor.py::validar_revision` | `tests/test_dominio.py`, `tests/test_asesor.py` | Puerta de dominio, citas `[F#]/[T#]` y JSON del asesor validado por código | **parcial**: la respuesta en lenguaje natural con Groq se revisa en H03 |
| RA1/IL1.3 | Ingesta, chunks, embeddings y RAG | `ingestion/ingest.py`, `agent/retriever.py`, `agent/memoria.py` (colección Chroma) | `tests/metricas_rag.py`, `scripts/gen_notebook_eft.py` | 26 paquetes indexados, recuperación con filtros y 500/50 como en clase | **demostrado** con Chroma; FAISS no se usa y la diferencia se justifica en H01 |
| RA1/IL1.4 | Precisión, recall, fidelidad y relevancia | `tests/metricas_rag.py`, `tests/eval_validacion.json`, `tests/resultado_validacion.json` | `python -m tests.metricas_rag`, `python -m tests.eval_agent --validacion` | P@1/MRR, validez de citas y cumplimiento de contrato por separado | **parcial**: fidelidad/relevancia semántica requiere revisión humana (`docs/revision_humana_ep3.md`) |
| RA2/IL2.1 | Herramientas, decisión y framework | `agent/reasoning_loop.py`, `tools/`, `agent/orquestacion.py::ejecutar_turno` | `tests/test_runtime_unico.py`, `tests/test_fase3.py` | Un solo runtime LangGraph para UI y CLI; herramientas de consulta y escritura | **demostrado** el enrutamiento; no se añade otro agente ni se ejecuta CrewAI |
| RA2/IL2.2 | Memoria de hilo, ventanas y límites | `agent/memoria.py::registrar_turno`, `contexto_para_prompt`, `agent/seguridad.py::Limitador` | `tests/test_memoria_reserva.py`, `tests/test_limites_seguridad.py`, `tests/test_chat_revision_memoria.py` | Más de 20 turnos sin sobrescribir IDs, sesiones aisladas y límite global | **parcial**: recuperación vectorial del chat usa el buffer acotado; multiproceso no soportado |
| RA2/IL2.3 | Plan priorizado, dependencias y reacción | `tools/replanner.py`, `tools/guia_disponibilidad.py`, `app.py::_requiere_aceptacion` | `tests/test_fase4.py`, `tests/test_chat_revision_memoria.py` | Conflicto → motivo → alternativa → consentimiento explícito → nueva verificación | **demostrado** con datos sintéticos; agenda y cupos no se confirman |
| RA2/IL2.4 | Arquitectura y documentación | `README.md`, `agents.md`, `docs/comprobacion_afirmaciones_ep3.md` | `tests/test_alineacion_documentos.py` | Diagrama real, contratos y límites alineados con el código | **demostrado** en Markdown; DOCX/PDF siguen pendientes de H05 |
| RA3/IL3.1 | Logs, métricas y trazas | `agent/trace.py::Trazador`, `agent/metricas.py`, `agent/observabilidad.py` | `tests/test_trazabilidad.py`, `docs/evidencia/ep3-20261124T061621Z/lote.json` | Un `trace_id` correlaciona entrada, tools, escritura y correo; LangSmith es opt-in | **demostrado** localmente; exportación externa no verificada |
| RA3/IL3.2 | Tiempos por etapa y anomalías | `agent/trace.py::span`, `agent/metricas.py::fases_desde_trace`, `app.py::_dashboard_html` | `tests/test_dashboard_metricas.py`, `scripts/medir_ep3.py` | `duration_ms` real, p50/p95 con `n`, errores técnicos separados de degradaciones | **parcial**: pico `tracemalloc` es memoria Python, no RSS/CPU |
| RA3/IL3.3 | Seguridad y uso responsable | `agent/seguridad.py`, `docs/OWASP_SEGURIDAD.md` | `tests/test_seguridad.py`, `tests/test_inyeccion_indirecta.py`, `tests/test_limites_seguridad.py` | Entrada delimitada como dato, secretos redactados, ID aleatorio y matriz OWASP honesta | **parcial**: no es certificación OWASP; despliegue TLS no verificado |
| RA3/IL3.4 | Optimización basada en medición | `tools/weather.py::pronostico_en_cache`, `agent/metricas.py` | `tests/test_clima_estados.py`, evidencia T12 | TTL de éxito/error y latencias del lote determinista | **parcial**: no hay línea base comparable ni medición dedicada de embeddings |
| RA3/IL3.5 | Despliegue, operación y controles | `app.py` (demo local 8502), `main.py` | `tests/test_ui_interaccion.py`, `tests/test_notebook_eft.py` | Demo local reproducible y notebook reconstruible desde cero | **pendiente**: despliegue remoto/Colab real se decide en B06/H03 |

## Exploraciones propias (justificación en H01)

- **Chroma en vez de FAISS**: filtrado por metadata de región/actividad y
  persistencia sencilla; el curso usa FAISS por velocidad en índices pequeños.
- **Streamlit (`app.py`)**: superficie de demo, no parte del agente; el panel
  filtra por `trace_id`, modo y operación.
- **Open-Meteo**: fuente climática real sin API key; el estado de senderos es
  simulado (`data/external/trail_status.json`) porque CONAF no expone API pública.
- **LangGraph**: un grafo de dos nodos como runtime único; CrewAI queda como
  módulo opt-in no ejecutado. Añadir más agentes no era un requisito.

## Lecturas concretas del curso (ruta relativa al workspace)

`../Ingenieria-de-Soluciones-con-IA/RA1/IL1.3/README.md`,
`RA2/IL2.1/5-criterio-frameworks.md`,
`RA2/IL2.4/0-arquitectura-ra2.md`,
`RA3/0-puente-ra2.md`,
`RA3/IL3.2/README.md` y
`RA3/IL3.5/mapa-owasp-2026.md`.

No se convierten en obligación: AgentExecutor clásico, MCP para funciones
locales, más agentes, Langfuse/Arize, AWS, contenedores ni LLM juez. La
replanificación por reglas no se llama STRIPS y una función Python que el LLM
nunca invoca no se llama function calling nativo.
