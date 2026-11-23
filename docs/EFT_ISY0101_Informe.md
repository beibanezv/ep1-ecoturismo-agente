# Evaluación Final Transversal — ISY0101

**Solución basada en LLM y RAG para itinerarios de ecoturismo en el sur de Chile**

Estudiante: Benjamín Ibáñez · Sección: 001D · Docente: Giocrisrai Godoy Bonillo · 22 de noviembre de 2026

## 1. Análisis del caso organizacional

La agencia Mesa de Viaje opera itinerarios de ecoturismo en el sur de Chile. Recibe consultas en lenguaje natural sobre paquetes, senderos, guías y clima, y debe responder con recomendaciones verificables, citar sus fuentes y registrar la reserva resultante. El contexto organizacional tiene tres rasgos que condicionan el diseño: el conocimiento está distribuido entre documentos internos (paquetes y guías) y fuentes externas (Open-Meteo y estados de senderos simulados); la oferta depende de temporada, disponibilidad de guía y condiciones climáticas; y cada recomendación debe ser trazable porque la dirección revisa por qué se eligió un paquete sobre otro.

**Requerimientos y desafíos.**

| Requerimiento | Desafío | Componente que lo resuelve |
|---|---|---|
| Responder solo dentro del dominio de la agencia | Consultas fuera de cobertura geográfica o temática | Puerta de dominio y marcador `[SIN_COBERTURA]` |
| Recomendar paquetes vigentes y citar evidencia | ChromaDB puede devolver fragmentos obsoletos | Revalidación del paquete contra `data/internal/paquetes/` |
| Adaptarse a clima, sendero, guía y temporada | El top-1 del RAG puede no ser viable | Replanificador con alternativas y conflicto explícito |
| Registrar reservas de forma consistente | El usuario puede cambiar la fecha después de planificar | `fecha_planificada` guardada y validada en la escritura |
| Demostrar desempeño y trazabilidad | Sin métricas no hay mejora fundada | `Trazador`, `medir()` y panel de observabilidad |

![Figura 1. Arquitectura general de la solución](figura-1-arquitectura.png)

*Figura 1. Arquitectura general: UI, orquestación, agente, RAG, herramientas y memoria.*

## 2. Diseño de la solución basada en LLM y RAG

### 2.1 Formulación de prompts

El sistema usa tres prompts separados en `agent/prompts.py`. `SISTEMA_BASE` fija el rol de asesor de viajes, obliga a citar con `[F#]` para fragmentos y `[T#]` para herramientas, prohíbe inventar paquetes, precios o disponibilidad, e incluye la regla de cobertura geográfica: si el destino no está en el corpus, debe emitir `[SIN_COBERTURA]`. `CONSULTA` entrega la pregunta, la fecha, los fragmentos recuperados y el historial de memoria. `REPLANIFICACION` expone el paquete original, el motivo del conflicto y las alternativas recuperadas para pedir una nueva recomendación. Separar los prompts evita que la instrucción de rechazo se diluya en respuestas largas y permite auditar qué información vio el modelo en cada decisión.

| Prompt | Entrada | Salida esperada | Control asociado |
|---|---|---|---|
| `SISTEMA_BASE` | Rol y reglas | Respuesta con citas | Prohibición de invención y cobertura |
| `CONSULTA` | Pregunta, fecha, fragmentos, memoria | Recomendación o rechazo | Marcador `[SIN_COBERTURA]` |
| `REPLANIFICACION` | Paquete original, conflicto, alternativas | Paquete alternativo o rechazo | Conflicto registrado en la traza |

### 2.2 Pipelines RAG

La recuperación combina dos fuentes. El pipeline **interno** usa `ingestion/ingest.py` para chunkificar los 26 paquetes y cargarlos en ChromaDB con embeddings locales `paraphrase-multilingual-MiniLM-L12-v2`; `agent/retriever.py` recupera los fragmentos más cercanos y expone `Fragmento` con id, texto y distancia. El corpus ampliado cubre Los Ríos (Valdivia, Lago Ranco), Araucanía (Nahuelbuta), Los Lagos (Llanquihue, Pérez Rosales, Hornopirén), Aysén (Cerro Castillo, Laguna San Rafael) y Magallanes (Dientes de Navarino, fiordos), con 7 guías y 32 senderos. El pipeline **externo** consulta Open-Meteo para el clima, `trail_status.json` para los senderos y `guias_roster.json` para la agenda de guías; ambos se normalizan como herramientas antes de entrar al prompt. Durante la replanificación, `tools/replanner.py` vuelve a recuperar con la consulta enriquecida con el `paquete_id` recordado de la sesión, de modo que un follow-up como "algo similar pero más barato" no cambie de dominio.

![Figura 2. Flujo de adaptación ante conflictos](figura-2-adaptacion.png)

*Figura 2. Flujo de adaptación: recuperación, validación, conflicto y replanificación.*

### 2.3 Arquitectura y control de contexto

La arquitectura tiene cinco capas: interfaz Streamlit, orquestación LangGraph, agente (`reasoning_loop`), recuperación y herramientas, y almacenamiento (ChromaDB + JSON de sesiones). El control de contexto se ejerce en tres puntos: la puerta de dominio decide si se consulta al modelo; el recuperador limita los fragmentos inyectados; y la memoria filtra recuerdos por similitud mínima antes de citarlos como `[T#]`. LangGraph aporta los nodos `planificar` y `reservar`, y CrewAI queda como revisión opt-in que no sustituye la decisión del agente.

### 2.4 Justificación de decisiones

Las decisiones están documentadas como D1–D14 en `agents.md` del repositorio. Se usaron modelos Groq `gpt-oss-120b` para la entrega y `gpt-oss-20b` para iteración, con `ClienteFalso` para pruebas deterministas: separar el proveedor del razonamiento permite reproducir la demo sin cuota y sin red. Los embeddings locales evitan exponer datos del corpus a un proveedor externo y funcionan sin API key. ChromaDB fue elegido por su integración con LangChain y porque permite separar la colección de conocimiento de la de memoria. LangGraph se prefirió sobre una cadena lineal porque la reserva debe ser un nodo condicional y trazable. Se mantuvo a CrewAI como capa opt-in para no encarecer cada consulta. Finalmente, el veto por distancia del top-1 y la revalidación del paquete responden a un fallo observado en evaluaciones: recuperar un paquete obsoleto y recomendarlo como válido.

> Nota de integridad: esta justificación se apoya en las decisiones D1–D14 registradas por el equipo. El texto final debe ser revisado y validado por los estudiantes antes de la entrega, según las indicaciones de uso de IA de la pauta.

## 3. Desarrollo del agente funcional

### 3.1 Herramientas de consulta, escritura y razonamiento

| Herramienta | Tipo | Función |
|---|---|---|
| `pronostico` / `pronostico_determinista` | Consulta | Clima real u offline para la fecha planificada |
| `estado_sendero` | Consulta | Estado simulado del sendero |
| `consultar_guia` | Consulta | Disponibilidad del guía |
| `recuperador.buscar` | Razonamiento | Fragmentos internos con distancia |
| `replan.buscar_alternativa` | Razonamiento | Alternativas ante conflicto |
| `crear_reserva` | Escritura | Registro de la reserva validada |
| `enviar_correo` | Escritura | Confirmación al cliente, con falla suave |

El modo determinista usa `pronostico_determinista` y bloquea el correo, de modo que la demo sea reproducible y no envíe mensajes reales. La reserva usa siempre la fecha guardada durante la planificación y el envío se registra en la traza como otra herramienta.

### 3.2 Memoria y recuperación de contexto

`agent/memoria.py` mantiene un buffer de 20 turnos en `memoria/sesiones.json` y una colección ChromaDB de largo plazo. Cada turno recibe un `turno_num` persistente derivado del máximo ID almacenado, de modo que la memoria sigue creciendo después del vigésimo turno. `recuperar()` aplica un umbral de similitud (`min_sim=0.55`) para no inyectar recuerdos no relacionados. El contenido recuperado se agrega al prompt como herramientas citables, no como sustituto de la recuperación del corpus.

### 3.3 Planificación y toma de decisiones

`AgentePlanificador.planificar()` ejecuta: puerta de dominio, recuperación, validación de paquete, evaluación de clima/sendero/guía/temporada, decisión de replanificar, respuesta y registro en traza. La negativa del modelo se respeta en ambas ramas: si aparece `[SIN_COBERTURA]` o la frase de no datos, `paquete_id` queda en `None` y el detalle de conflicto pasa a `rechazo_del_llm`, evitando que la UI habilite una reserva sin respaldo. Cuando el paquete recuperado ya no existe en el corpus, se registra el conflicto `paquete inexistente` y tampoco se habilita la reserva.

### 3.4 Orquestación y flujo automatizado

LangGraph define el grafo `planificar → ¿reservar? → reservar`, con `decide_reserva` como compuerta que exige fecha y paquete válido. Todas las herramientas pasan por `Trazador`, que escribe `logs/trace.jsonl` con marca `t_ms`; desde ahí `fases_desde_trace()` reconstruye la duración entre eventos. El panel de observabilidad de `app.py` consume la traza y `logs/metricas.jsonl`.

## 4. Observabilidad, trazabilidad y seguridad

### 4.1 Métricas aplicadas

| Dimensión | Métrica | Resultado | Evidencia |
|---|---|---|---|
| Precisión RAG | Precision@1 / MRR | 1,00 / 1,00 | `tests/metricas_rag.json` |
| Precisión RAG | Context precision / recall | 0,28 / 1,00 | `tests/metricas_rag.json` |
| Latencia (50 corridas) | Media / p50 / p95 | 410,08 / 365,72 / 545,89 ms | `docs/metricas_ep3.csv` |
| Latencia (traza UI) | p50 / p95 histórico | 761 / 2408 ms | Panel de observabilidad |
| Consistencia | Suite pytest / evaluaciones | 57/57 / 12/12 (Groq real) | `pytest -q`, `tests.eval_agent --groq` |
| Errores | Tasa en corrida controlada | 0 % | `logs/metricas_ep3.jsonl` |
| Recursos | Memoria pico (tracemalloc) | 2899,6 KB | `logs/metricas_ep3.jsonl` |

![Figura 3. Panel de observabilidad](dashboard_ep3.png)

*Figura 3. Panel real de la app: latencia, memoria, percentiles, fases y trazabilidad.*

### 4.2 Análisis de registros y mejoras

El análisis de `trace_evals.jsonl` (5.654 eventos, 396 consultas) mostró 9,28 llamadas a herramientas por consulta y 33,3 % de replanificaciones fallidas. Las mejoras implementadas fueron: trazas con `t_ms` y fases reales; etiquetado de cada medición con `modo` y `fase`; memoria con `turno_num` persistente y filtro de similitud; revalidación del paquete; y registro de reserva y correo en la traza. Las mejoras propuestas son: alarmas por p95 mayor a 600 ms en modo determinista y 1,5 s con Groq, caché de clima y deduplicación de herramientas para bajar las 9,28 llamadas por consulta, y medición por versión de modelo.

### 4.3 Seguridad y uso responsable

Las credenciales de Groq, LangSmith y SMTP se leen desde variables de entorno y no se escriben en logs. El modo determinista —activo por defecto en la demo— desactiva red y correo. La puerta de dominio evita responder fuera del caso organizacional y la revalidación anti-invención del corresponsal bloquea paquetes, fechas o precios inventados. Se implementaron controles alineados con el OWASP Top 10 for LLM Applications (2025): delimitación del pedido como dato no confiable y regla anti-inyección en el prompt (LLM01/LLM07), redacción de secretos y PII en trazas (LLM02), corpus verificado por checksum y manifiesto (LLM04), escape HTML y saneamiento de correo (LLM05), reserva y correo solo mediante acción explícita (LLM06), filtro regional y umbral de distancia en la recuperación (LLM08), citas obligatorias y marcador `[SIN_COBERTURA]` (LLM09), y límite de 12 solicitudes por minuto con longitud acotada y timeouts (LLM10). El detalle de la matriz, las pruebas de regresión y el guion ante el desafío en vivo están en `docs/OWASP_SEGURIDAD.md`; la cadena de dependencias queda fijada por `uv.lock` (LLM03). La IA se usó como apoyo de redacción y generación de apoyo técnico; ideas, decisiones y reflexiones son responsabilidad del equipo.

## 5. Conclusiones y reflexión ética

**Reflexión personal — estudiante 1 (redactar sin IA):**
[NOMBRE: escribir aquí un párrafo propio sobre aprendizaje y contribución al proyecto.]

**Reflexión personal — estudiante 2 (redactar sin IA):**
[NOMBRE: escribir aquí un párrafo propio sobre aprendizaje y contribución al proyecto.]

## 6. Declaración de uso de inteligencia artificial

Se declaró el uso de asistentes de IA para apoyo en redacción, búsqueda de referencias y generación de apoyo técnico. Todo el contenido fue revisado por los estudiantes. No se usó IA para redactar las reflexiones individuales de la sección 5, ni para sustituir las justificaciones técnicas propias del equipo. Guía de referencia: https://bibliotecas.duoc.cl/ia.

## Referencias

Alammar, J., & Grootendorst, M. (2024). *Hands-on large language models*. O’Reilly Media.

DataLab, & Vankrunkelsven, S. (2025). *Building agents with LangChain and LangGraph*. Packt.

Equipo del proyecto. (2026a). *README del repositorio Mesa de Viaje*. GitHub.

Equipo del proyecto. (2026b). *Informe EP2 ISY0101* [Informe técnico]. Duoc UC.

Equipo del proyecto. (2026c). *Informe EP3 ISY0101* [Informe técnico]. Duoc UC.

OpenAI. (2023). GPT-4 technical report. *arXiv*. https://doi.org/10.48550/arXiv.2303.08774

OWASP Foundation. (2025). *OWASP Top 10 for LLM applications*. https://owasp.org/www-project-top-10-for-large-language-model-applications/
