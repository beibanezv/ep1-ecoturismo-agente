# agents.md — Memoria de decisiones y avance del semestre

**Proyecto:** ep1-ecoturismo-agente (entregable EP2)
**Curso:** ISY0101 Ingeniería de Soluciones con IA — Evaluación Parcial 2 (35%)
**GitHub:** https://github.com/beibanezv
**Última actualización:** 2026-10-19

> Memoria técnica del proyecto. Se actualiza en cada sesión para preservar
> decisiones, tradeoffs y avance entre entregas. Sirve de bitácora para el
> docente (IE7/IE8: justificar decisiones) y para el equipo.

## 1. Contexto del semestre

- EP1 = 1 caso organizacional + informe de 5 páginas APA (IE1–IE9, pauta en
  `../EP1_ISY0101_Estudiante.pdf`). Se desarrolla en parejas, 5 semanas.
- Estrategia histórica: construir dos prototipos con arquitectura base común
  (este y `ep1-veterinaria-agente`, ya archivado en GitHub). El ecoturismo pasó
  a ser respaldo EP2; el entregable principal es `ep2-rescate-agente`.
- Regla del stack: **≥50% con tecnologías vistas en clase es concepto guía,
  no requisito literal.** El profesor alienta la exploración. Toda tecnología
  fuera del curso debe quedar justificada aquí y en el informe.

## 2. Decisiones cerradas

| # | Decisión | Elección | Justificación | Alternativa descartada |
|---|---|---|---|---|
| D1 | Proveedor LLM | Groq: `openai/gpt-oss-120b` (respuesta final) / `gpt-oss-20b` (loops y dev), detrás de `agent/llm_client.py` intercambiable | Único proveedor del curso (CLAUDE.md del repo de materiales); cuota gratis 200k tokens/día | Stub sin proveedor por defecto |
| D2 | Embeddings | `paraphrase-multilingual-MiniLM-L12-v2` local (384d) | Contenido en español; convención del curso; costo 0 y privado | `all-MiniLM-L6-v2` (enfoque inglés, propuesto inicialmente) |
| D3 | Vector store | **ChromaDB** persistente en `chroma_db/` | Filtro nativo por metadata (`region`, `tipo_actividad`, `dificultad`); API simple. Exploración alentada por el profesor | FAISS (lo que enseña RA1/IL1.3). Tradeoff para el informe: curso usa FAISS por velocidad en índices pequeños; Chroma gana en filtrado por metadata |
| D4 | Chunking | `RecursiveCharacterTextSplitter`-style 500/50 | Visto en RA1/IL1.3 (`2-text-chunking.py`); paquetes son documentos cortos | Sin chunking |
| D5 | Gestor de deps | uv + Python 3.13 | Convención del curso (uv.lock en repo materiales) | pip |
| D6 | Repos | Dos repos independientes | Superficie común ~100 líneas (`llm_client` + logger); entrega académica es por repo | Paquete `shared/`, monorepo |
| D7 | Nombres | `ep1-ecoturismo-agente` | Distintivo en GitHub beibanezv (decenas de archivos similares); describe la función (replanificador) | `EP1-Turismo` |
| D8 | Orquestación EP1 | Loop razonamiento-acción propio (sin LangGraph/CrewAI) | Control total del logging de trazabilidad (requisito del encargo); la pauta EP1 pide mostrar el loop explícito | LangGraph (visto en curso; capa extra innecesaria para 1 agente). **Superada por D14 en EP2** |
| D9 | Interfaz demo | CLI + notebook + Streamlit `app.py` (Mesa de Viaje EP2) | La pauta no exige UI; Streamlit es la interfaz EP2 sobre `planificar()`: determinista por defecto, toggle a Groq explícito, memoria, conflicto, traza y reserva; CLI queda como respaldo | Solo CLI |
| D10 | LangChain / LangSmith | `ClienteLangChain` (ChatGroq vía langchain-groq) por defecto + `agent/observabilidad.py` opt-in | Mismo contrato `completar()`; tracing externo solo con flag explícito `LANGSMITH_TRACING=true` y clave válida con permisos; apagado conserva logs locales. Un 403 no bloquea Groq. Tests/evals con tracing apagado | LangGraph / tracing obligatorio |
| D11 | Puerta fuera de dominio | Si la distancia top-1 de Chroma > 0,55, el LLM redacta una redirección breve sin tools ni paquete reservable (actualizado 2026-11-23). Los turnos sociales conocidos pasan antes del RAG con el mismo prompt conversacional; textos fijos solo como respaldo ante fallo/vacío. **Complemento (2026-10-20):** la puerta es *temática*; la *cobertura geográfica* (sur de Chile) se exige con la regla 8 del prompt (regla 7 en modo consulta) y el LLM debe empezar la respuesta con el marcador literal `[SIN_COBERTURA]`; el loop lo detecta (o la frase exacta de la regla 3, comparada sin tildes), veta el top-1 y oculta el marcador (sin paquete, sin reserva) | Conserva límites y verificaciones; acepta una llamada LLM adicional por turno social/ajeno para una conversación natural. Umbral calibrado con 12 consultas válidas ≤0,38 y 6 ajenas ≥0,72 | Clasificador LLM aparte |
| D12 | Memoria EP2 | Buffer JSON de 20 turnos por sesión + colección Chroma `memoria` con recuperación semántica filtrada por sesión | Cubre IE3/IE4: continuidad y recuperación de contexto; sin sesión no guarda | Solo buffer JSON (sin recuperación semántica) |
| D13 | Tool de escritura | `tools/reserva.py`: `crear_reserva()` valida paquete y fecha ISO y escribe `data/reservas/*.json` | Completa la tríada consulta/escritura/razonamiento con efecto verificable | Solo tools de lectura |
| D14 | Frameworks EP2 | LangGraph de 2 nodos (`planificar` → `reservar?`) + CrewAI opt-in (Consultor de verificación → Redactor de itinerarios) | IE2/IE5: orquestación explícita y plan priorizado; el ciclo RAG/tools/memoria permanece determinista dentro de `planificar` | Solo loop propio (D8), sin framework |
| D15 | Chat asesor (2026-11-23) | `conversar()` separado de consulta/plan: historial visible acotado + índice compacto del catálogo con citas estables y sugerencias RAG, una llamada LLM | Guía desde el saludo, propone opciones reales, conserva preferencias y entiende referencias; no aplica fecha oculta ni confirma cupos/reservas. Catálogo completo evita rechazar turnos cortos por baja similitud. Mayor contexto por llamada; fallos con respaldo honesto | Usar modo consulta (prohíbe proponer), clasificador LLM adicional |
| D16 | Cierre del chat (2026-11-23) | JSON de una llamada → borrador validado de paquete/fecha; botón explícito en chat ejecuta el planificador con selección fijada | No entrevista sobre alojamiento, comidas o traslados. Resultado y reserva usan la fecha elegida, no el preset. Cambios/fallos invalidan acciones antiguas; sin alternativa se muestra el motivo. Replan conserva contexto del paquete original para no confundir agenda con cobertura. 142/142 tests y Browse con Groq real | Preparar/reservar por texto sin confirmación; solo agregar instrucciones al prompt sin estado ni acción real |
| D17 | Retorno de verificación al chat (2026-11-23) | `chat_revision` muestra el motivo registrado por el planificador; `tools/alternativas_chat.py` cruza catálogo y agenda para ofrecer fechas cercanas o paquetes similares | La persona puede elegir y revisar una opción sin salir del chat. No se sustituye el paquete sin confirmación ni se prometen cupos. Browse con Groq real: Puñihuil del 1 de marzo al 28 de febrero | Que el modelo improvise disponibilidad o que la persona tenga que copiar el aviso al chat |

Convencion de commits: mensajes simples y en espanol durante todo el semestre.

## 3. Requisitos funcionales (encargo)

Agencia boutique de ecoturismo en el sur de Chile arma itinerarios
personalizados y debe replanificar cuando cambian las condiciones (sendero
cerrado, mal clima, guía no disponible). Dado un pedido de cliente (fechas,
tipo de actividad, nivel de experiencia):

1. RAG: recuperar paquetes/itinerarios internos que calcen con el perfil.
2. Verificar fuentes externas: clima real vía Open-Meteo (sin API key) y
   estado de senderos (`data/external/trail_status.json`, simulada).
3. Si hay conflicto: replanificar eligiendo una alternativa (no solo informar).
4. Entregar itinerario final justificando y citando la fuente de cada decisión.
5. Logging de cada paso (qué recuperó, qué tool llamó, por qué replanificó).

## 4. Estructura

```
ep1-ecoturismo-agente/
├── data/
│   ├── internal/paquetes/     (9 itinerarios .json: PAQ-001..009)
│   ├── internal/guias_roster.json (5 guías GUI-001..005 con disponibilidad)
│   └── external/trail_status.json (14 senderos, simulada, limitación documentada)
├── ingestion/ingest.py        carga → chunk → embed → Chroma (24 docs)
├── agent/
│   ├── llm_client.py          ClienteGroq + ClienteFalso + ClienteLangChain
│   ├── reasoning_loop.py      loop razonamiento-acción (máx N pasos)
│   ├── prompts.py
│   ├── retriever.py           lee EMBEDDING_MODEL del .env, error amable si falta colección
│   ├── observabilidad.py      init_langsmith opt-in + decorador traceable no-op
│   └── trace.py               log JSONL de trazabilidad
├── tools/
│   ├── weather.py             Open-Meteo (real, sin key)
│   ├── trail_status.py        lee trail_status.json como fuente externa
│   ├── guia_disponibilidad.py roster interno como tool [T#]
│   └── replanner.py           elige alternativa ante conflicto
├── main.py                    CLI: pedido cliente → itinerario justificado
├── app.py                     Streamlit Mesa de Viaje EP2 (determinista por defecto)
├── tests/
│   ├── eval_dataset.json      12 consultas con resultado esperado
│   └── eval_agent.py          corre evals y reporta % de aciertos
└── docs/                      informe y diagramas (Fase 6)
```

## 5. Plan de fases

- [x] Fase 0 — Scaffold: uv, pyproject, .env.example, verify_groq.py, git init
- [x] Fase 1 — Datos simulados (8-10 paquetes + 4-5 guías) + ingesta + índice Chroma
- [x] Fase 2 — llm_client.py + prompts + respuesta base con citas
- [x] Fase 3 — Tools clima/senderos + loop razonamiento-acción + trace.jsonl
- [x] Fase 4 — Replanificación automática (`tools/replanner.py` + `tools/guia_disponibilidad.py` + `SISTEMA_REPLAN`; suite 13/13: 10/10 al cerrar la fase, +3 tests en la revisión)
- [x] Fase 5 — Evals: 12 casos en `tests/eval_dataset.json`, 12/12 (100%) ≥ meta 85%
- [x] Fase 6 — README completo + diagrama Mermaid + CLI + notebook demo

## 6. Limitaciones conocidas

- Estado de senderos: CONAF no ofrece API pública → `trail_status.json` se
  consulta como fuente externa simulada. Documentado en README/informe.
- Cuota Groq (200k tokens/día): usar `GROQ_MODEL_FAST` (20b) en dev y evals.

## 7. Historial de decisiones

- **2026-09-03** — Plan aprobado por el equipo (estructura, fases, stack).
  ChromaDB elegido sobre FAISS (D3) tras relajar la regla del 50% a concepto
  guía. Scaffold completado (Fase 0).
- **2026-09-03** — Fase 1 completada: 9 paquetes + 5 guías + 14 senderos,
  índice Chroma con 24 docs, 5/5 verificaciones semánticas OK.
- **2026-09-03** — Fase 2 completada: `agent/llm_client.py` (ClienteGroq +
  ClienteFalso determinista para dev/tests sin cuota), `agent/prompts.py`
  (regla de citas [F#] + negativa honesta), `agent/retriever.py`,
  `agent/agent.py`. Flujo probado end-to-end con ClienteFalso. Decisión D9:
  demo será CLI + notebook (Streamlit se agrega después como espejo de
  demo, ver D9 y la entrada del 2026-09-10).
- **2026-09-04** — Fase 3 completada: `agent/trace.py` (JSONL por paso),
  `tools/trail_status.py` (fuente simulada), `tools/weather.py` (Open-Meteo
  real; fuera de rango devuelve disponible=False sin inventar; umbrales de
  conflicto: lluvia ≥10 mm, viento ≥50 km/h, mínima ≤-2 °C),
  `agent/reasoning_loop.py` (detecta e informa conflictos, no replanifica),
  citas extendidas a [T#] para herramientas. `tests/test_fase3.py`: 5/5 OK.
  Open-Meteo verificado en vivo (Magallanes 2026-09-06).
- **2026-09-04** — Fase 4 completada: `tools/guia_disponibilidad.py` (roster
  interno verificado como tool [T#]; nunca inventa disponibilidad) y
  `tools/replanner.py` (reconsulta RAG con k=8, excluye el paquete
  conflictado, evalúa temporada/senderos/clima/guía y elige el primer viable).
  `agent/prompts.py` agrega `SISTEMA_REPLAN`; `reasoning_loop.py` integra la
  verificación de guía como tercer tipo de conflicto y el flujo de
  replanificación. Contrato de resultado: si replanifica, `paquete_id` es el
  alternativo y `paquete_original_id` conserva el original; si no hay
  alternativa viable, `paquete_id=None` con respuesta honesta; `conflicto` y
  `detalle_conflicto` se mantienen siempre. `tests/test_fase4.py`: 5/5 OK
  (suite total 10/10).
- **2026-09-04** — Fase 5 completada: `tests/eval_dataset.json` con 12 casos
  (sin conflicto, replanificación por sendero/clima/guía/temporada, casos sin
  alternativa y verificación de citas). Expectativas escritas tras sondear el
  comportamiento real del agente (script probe), no teóricas. Evals: 12/12
  (100%) ≥ meta 85%, con `ClienteFalso` (reproducible y sin cuota).
- **2026-09-04** — Fase 6 completada: `main.py` (CLI con `--fecha`, `--pasos`
  para ver el trace de la corrida y `--falso` para ClienteFalso),
  `notebooks/demo.ipynb` (4 casos incluyendo replanificación y replan
  fallida), README con diagrama Mermaid del pipeline. El prototipo veterinario
  (archivado en GitHub, Fases 0-6, evals 14/14) se construyó con la misma
  arquitectura base (D1-D8) y validó la reutilización de la superficie común.

- **2026-09-05** — Guion de demo histórico (probado en desarrollo).
  Todo con `--falso` (ClienteFalso determinista, sin cuota ni API key):
  1. `& ".venv\Scripts\python.exe" main.py "kayak suave para principiantes en Chiloe" --fecha 2026-12-08 --pasos --falso` → PAQ-001 sin conflicto.
  2. `& ".venv\Scripts\python.exe" main.py "trekking exigente en Torres del Paine" --fecha 2026-12-15 --pasos --falso` → replanifica PAQ-002 → PAQ-009 (senda-base-torres cerrado).
  3. `& ".venv\Scripts\python.exe" main.py "observacion de ballenas y fauna marina en Los Lagos" --fecha 2026-12-05 --pasos --falso` → replanifica PAQ-005 → PAQ-003 (fuera de temporada + guía sin agenda).
  4. `& ".venv\Scripts\python.exe" main.py "trekking exigente en Torres del Paine" --fecha 2026-12-04 --pasos --falso` → respuesta honesta sin alternativa en el top-8 recuperado (paquete: None).
  Evidencia cuantitativa actual: `& ".venv\Scripts\python.exe" -m pytest -q` → 28/28 y
  `& ".venv\Scripts\python.exe" -m tests.eval_agent` → 12/12 (100%).
  `--pasos` muestra el trace de la corrida (trazabilidad en vivo). Para la demo
  EP2 con LLM real, quitar `--falso` (requiere GROQ_API_KEY en .env).
  Caveat: fechas de dic 2026 quedan fuera del rango de Open-Meteo (~16 días) →
  clima no disponible, no es conflicto (limitación documentada). Los casos del
  prototipo veterinario están en el agents.md del repo gemelo.
- **2026-09-10** — Corrección pre-entrega: `retriever.py` lee
  `EMBEDDING_MODEL` del `.env` (antes hardcodeado) con error amable que pide
  re-correr ingesta; Streamlit `app.py` agregado como espejo simple del
  veterinario (2 casos del guion, D9 actualizada); `agent/observabilidad.py`
  (LangSmith opt-in, no-op sin key) + `ClienteLangChain` alternativo en
  `llm_client.py` (D10). Re-verificado: pytest 10/10, evals 12/12.
- **2026-09-10 (2)** — Revisión externa + fixes: `tools/weather.py` traduce el
  HTTP 400 de Open-Meteo (fecha fuera de rango) a un motivo claro en vez de
  exponer el error crudo; `tools/replanner.mes_de_fecha` valida el formato ISO
  (antes `int(fecha[5:7])` lanzaba excepción sin captura) y `main.py` la
  reporta con código de salida 2; un sendero sin estado conocido ya no se
  trata como viable (se marca conflicto en el loop y en el replanificador);
  `tests/metricas_rag.py` agrega Precision@1 y MRR y explicita que
  Faithfulness/Answer Relevancy son circulares. Tests nuevos: 13/13.
  Evals 12/12.
- **2026-09-11** — Cableado LangSmith: `ClienteLangChain` por defecto en
  `main.py`/`app.py` (`--falso` y `--groq-directo` como escapes),
  `@traceable("planificar")` en el loop, `init_langsmith()` al inicio;
  tracing apagado en tests/evals (conftest + scripts). Primera corrida real
  trazada al proyecto `ep1-ecoturismo`. Tabla 4 + Figura 2 del informe con
  Precision@1 y MRR (1,00/1,00). Re-verificado: pytest 13/13, evals 12/12.

- **2026-09-11 (2)** — Puerta fuera-de-dominio (D11): Fragmento.score con distancias de Chroma; si el top-1 > 0,55 se redirige al ambito sin quemar tools ni LLM (evento fuera_de_dominio en trace). Calibrado: 12 validas <= 0,38, 6 ajenas >= 0,72. Regla 7 de respaldo en el prompt. main.py con stdout UTF-8 (Windows). Tests nuevos (test_dominio.py): 16/16. Evals 12/12.

## 8. EP2 (cerrado 2026-10-19)

- **D12 Memoria (IE3/IE4):** `agent/memoria.py` — corto plazo buffer JSON
  `memoria/sesiones.json` (20 turnos/sesion) + largo plazo colección Chroma
  `memoria` (recuperación semántica con filtro por sesión, `recuperar()`).
  `reasoning_loop.planificar(..., sesion_id=None)` backward-compatible: inyecta
  historial `[M#]` + recuerdos como herramientas y registra el turno en las 4
  ramas. Tests `test_memoria_reserva.py`: buffer multi-turno, aislamiento por
  sesión, sin-sesión-no-guarda.
- **D13 Escritura (IE1):** `tools/reserva.py` — `crear_reserva()` valida
  paquete + fecha ISO y escribe `data/reservas/*.json`. Completa la tríada
  consulta/escritura/razonamiento. Tests: OK + rechazo de datos malos.
- **D14 Frameworks (IE2/IE5):** `agent/orquestacion.py` — LangGraph
  (`build_grafo`: `planificar` → `reservar?`; el plan priorizado, la memoria
  y el ciclo RAG/tools viven dentro del nodo `planificar`) + CrewAI opt-in
  (`crear_crew`: Consultor de verificación → Redactor de itinerarios,
  secuencial, lazy import, `groq/` vía LiteLLM). El crew queda cableado pero
  sin `kickoff`; los tests cubren su construcción y el fallo sin clave.
  Tests `test_orquestacion.py` 4/4: plan, grafo, grafo+reserva, crew-sin-key.
- **Infra:** `uv add crewai[litellm] + langgraph` degradó chromadb a 1.1.1;
  `chroma_db/` (generado, en .gitignore) se reconstruyó con ingesta (24 docs,
  5/5). Regla: un solo path Chroma por proceso pytest (sesiones test en tmp
  JSON + teardown de recuerdos `T_*`).
- **Verificado:** pytest 28/28 (64s), evals 12/12 (100%).
- **2026-10-06 (2)** — README EP2 (IE7): título EP2, arquitectura con Mermaid
  (LangGraph + CrewAI + memoria + 4 tools), comandos verificados uno por uno
  (incl. `--sesion`/`--reservar` nuevos en `main.py`), pruebas 26 + evals 12/12
  + métricas. Evidencia demo: 2do turno cita `memoria:demo1` como fuente y
  registra `data/reservas/PAQ-001_..._Ana.json`. `.gitignore`: +`memoria/`,
  +`data/reservas/` (artefactos generados).
- **D12-D14 en tabla §2 (IE8):** agregadas el 2026-10-19; corregidas las
  descripciones de grafo (2 nodos) y roles CrewAI (Consultor/Redactor).
- **2026-10-19 — Informe EP2 cerrado (IE9/IE10):** `scripts/gen_informe_ep2.py`
  genera `docs/EP2_ISY0101_Informe.docx` y `scripts/gen_informe_ep2_pdf.py`
  el PDF (4 págs, Letter, APA 7, 2 figuras, 4 tablas, 8 refs). Figuras:
  `docs/figura-1-arquitectura.png` y `docs/figura-2-adaptacion.png`.
  Evidencia: `docs/evidencia-acto1.txt`, `docs/evidencia-acto2.txt` y
  `docs/evidencia-memoria-reserva.txt`. Verificado: pytest 28/28, evals 12/12.
  Placeholders [Nombre 1/2], [Sección] y [Docente] pendientes de completar
  antes de subir a AVA.
- **2026-10-20 — Modo consulta (IE1/IE4):** `planificar(..., modo="consulta")`
  responde con RAG + memoria sin seleccionar paquete ni reservar; `app.py`
  agrega `Consultar`. La puerta fuera de dominio mantiene el rechazo explícito
  sin gastar LLM. Tests 28/28.
- **2026-10-20 (2) — Streaming en la UI:** `completar(..., on_chunk)` opcional
  en los 3 clientes (ClienteLangChain con `chat.stream`, ClienteGroq con
  `stream=True`, ClienteFalso palabra a palabra); `planificar(..., on_chunk)`
  lo propaga a las 4 llamadas LLM y `app.py` muestra el texto creciendo con
  cursor ▌ en un `st.empty` durante `Preparar` y `Consultar`. Sin on_chunk el
  comportamiento queda idéntico (backward-compatible). Tests 28/28, evals
  12/12.
- **2026-10-20 (3) — Paquetes de Puerto Montt:** PAQ-010 (caminata en el
  parque Alerce Andino, 2 dias, GUI-004), PAQ-011 (kayak en la bahia de
  Puerto Montt / isla Tenglo, 1 dia, GUI-001) y PAQ-012 (ciclismo costero
  Puerto Montt-Cochamo, 2 dias, GUI-004). Senderos nuevos en
  `trail_status.json` (sargazo abierto, laguna-chapo precaucion,
  valle-cochamo abierto) y "Los Lagos" agregado a las regiones de GUI-004.
  Prosa de PAQ-010 con "caminata" (no "trekking") para no robar el top-1 de
  E04; verificado en vivo: Pto. Montt -> PAQ-010 (0.275), Torres del Paine
  -> PAQ-002. Ingesta 30 docs, 5/5 verificaciones. App: tercer caso
  "Alerce · Pto. Montt" (fecha 2026-11-03, clima Open-Meteo real). Tests
  28/28, evals 12/12.
- **2026-10-20 (4) — Mapa de ubicaciones (rama feature/mapa-puntos):**
  `app.py` agrega `_COORDENADAS` (~25 lugares con lat/lon) y `_puntos_paquete`
  (matching por substring sin tildes con `unicodedata`, orden especifico antes
  que generico); la propuesta muestra `st.map` con los puntos del itinerario +
  leyenda "D1: lugar · D2: ..." solo si hay puntos mapeables (determinista,
  sin decision del LLM). Verificado en navegador headless con Playwright
  (modo determinista, caso Alerce): seccion UBICACIONES DEL ITINERARIO y 2
  marcadores (Alerce Andino, Lago Chapo). Commit c3c371c fusionado a main
  (019fd59).
- **2026-10-20 (5) — Cobertura geográfica (bug "kayak viña del mar"):** la
  puerta D11 es temática y consultas con actividad válida pero destino no
  cubierto (Viña del Mar, Valparaíso) pasaban con score ~0,33 y el loop
  devolvía el top-1 del RAG como paquete final (`paquete_id =
  fragmentos[0].fuente`, el LLM no podía vetarlo). Arreglo mínimo en dos
  capas: (1) regla 8 en `SISTEMA_BASE` y regla 7 en `SISTEMA_CONSULTA`:
  agencia opera SOLO en el sur de Chile, destino fuera de cobertura → regla
  3/4 y empezar la respuesta con el marcador literal `[SIN_COBERTURA]`
  (constante `MARCADOR_SIN_COBERTURA`); (2) `reasoning_loop` honra la
  negación: si aparece el marcador o `FRASE_SIN_DATOS` (comparada sin tildes
  con `_sin_tildes`, porque Groq escribe "información" y a veces parafrasea),
  `paquete_id=None` y el marcador se oculta al cliente con `REGEX_MARCADOR`.
  Se probó primero solo la frase exacta: Groq la parafraseó y el veto no
  disparó; el marcador literal sí se obedece. `SISTEMA_REPLAN` aclara que la
  regla 8 no aplica en replan (alternativa ya validada). Tests nuevos en
  `test_dominio.py` (regla en prompts, frase con tildes y marcador): 37/37,
  evals 12/12. Verificado en vivo con Groq 120b (2 corridas): trace con
  `paquete_id: null`, texto sin marcador.
- **2026-10-20 (6) — Correo de confirmación (fusionado a main):**
  `agent/corresponsal.py` (agente Corresponsal: redacta con Groq solo con los
  datos de la reserva/paquete; si el LLM falla o menciona otro PAQ o faltan
  datos esenciales, cae a `plantilla_correo` determinista) +
  `tools/correo.py` (`enviar_correo` con `smtplib` SSL, valida destino y falla
  suave sin `SMTP_USER`/`SMTP_PASS`). `app.py`: input "Correo del cliente"
  sobre Registrar reserva; muestra si la confirmación partió o por qué no.
  `.env.example` documenta SMTP de Gmail (contraseña de aplicación). Tests
  `test_correo.py` 6/6 (suite 37/37 tras el merge), evals 12/12. Pendiente: credenciales
  reales en `.env` para probar el envío end-to-end.
- **2026-10-22 (6) - Demo wow + arreglo #2 y #3 (rama demo-wow-y-veto):** arreglo #2 (_reservar con guard reservando), B1 (ANTES -> DESPUES fila por fila), B2 (CASO_TORRES conflicto sendero cerrado), B3 (CASO_VINA badge [SIN_COBERTURA] anti-alucinacion + caso Viña). Commit 88732bb. main intacto.
