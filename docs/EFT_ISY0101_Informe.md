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

La arquitectura observable tiene cinco capas: interfaz Streamlit, agente
(`reasoning_loop`), recuperación y herramientas, almacenamiento (ChromaDB + JSON
de sesiones) y un módulo de orquestación disponible en `agent/orquestacion.py`.
La UI y la CLI llaman directamente a `planificar()`; `build_grafo()` existe como
módulo y no es el runtime de la demo, y `crear_crew()` construye objetos sin
ejecutar `kickoff`. El control de contexto se ejerce en tres puntos: la puerta de
dominio decide si se consulta al modelo; el recuperador limita los fragmentos
inyectados; y la memoria recupera recuerdos por similitud dentro de la sesión
antes de citarlos como `[T#]`. No se afirma una revisión multimodal agregada.

### 2.4 Justificación de decisiones

Las decisiones están documentadas como D1–D14 en `agents.md` del repositorio. Se usaron modelos Groq `gpt-oss-120b` para la entrega y `gpt-oss-20b` para iteración, con `ClienteFalso` para pruebas deterministas: separar el proveedor del razonamiento permite reproducir la demo sin cuota y sin red. Los embeddings locales evitan exponer datos del corpus a un proveedor externo y funcionan sin API key. ChromaDB fue elegido por su integración con LangChain y porque permite separar la colección de conocimiento de la de memoria. El módulo LangGraph quedó cableado como opción, pero no se ejecuta en la UI/CLI ni se presenta como evidencia de orquestación por framework en esta entrega; CrewAI tampoco se invoca con `kickoff`. Finalmente, el veto por distancia del top-1 y la revalidación del paquete responden a un fallo observado en evaluaciones: recuperar un paquete obsoleto y recomendarlo como válido.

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

`agent/memoria.py` mantiene un buffer de 20 turnos en `memoria/sesiones.json` y una colección ChromaDB de largo plazo filtrada por sesión. `recuperar()` devuelve los recuerdos más cercanos de esa sesión y el contenido se agrega al prompt como herramientas citables, no como sustituto de la recuperación del corpus. Limitación pendiente: el identificador del vector se deriva del tamaño de la ventana de 20 turnos, por lo que un turno posterior puede sobrescribir uno anterior; no se afirma aquí una numeración persistente ni un umbral de similitud que el código no aplica.

### 3.3 Planificación y toma de decisiones

`AgentePlanificador.planificar()` ejecuta: puerta de dominio, recuperación, validación de paquete, evaluación de clima/sendero/guía/temporada, decisión de replanificar, respuesta y registro en traza. La negativa del modelo se respeta en ambas ramas: si aparece `[SIN_COBERTURA]` o la frase de no datos, `paquete_id` queda en `None` y el detalle de conflicto pasa a `rechazo_del_llm`, evitando que la UI habilite una reserva sin respaldo. Cuando el paquete recuperado ya no existe en el corpus, se registra el conflicto `paquete inexistente` y tampoco se habilita la reserva.

### 3.4 Orquestación y flujo automatizado

El flujo demostrado es `planificar()` en la UI/CLI, con la escritura condicionada
a un botón explícito y a la vigencia de la preparación; el módulo LangGraph no
es el runtime demostrado. Las herramientas y los LLM ejecutados se registran con
`Trazador` en `logs/trace.jsonl` (`traza.v1`) y los spans incluyen `duration_ms`;
`fases_desde_trace()` solo usa esos spans y muestra `N/D` en trazas antiguas. El
panel de `app.py` filtra por `trace_id` y separa registros legados e ignorados.

## 4. Observabilidad, trazabilidad y seguridad

### 4.1 Métricas aplicadas

| Dimensión | Métrica | Resultado | Evidencia |
|---|---|---|---|
| Precisión RAG | Precision@1 / MRR | 0,92 / 0,92 | `tests/metricas_rag.json` |
| Precisión RAG | Context precision / recall | 0,26 / 1,00 | `tests/metricas_rag.json` |
| Latencia (29 medidas) | Media / p50 / p95 | 324,99 / 300,40 / 406,00 ms | `docs/evidencia/ep3-20261124T061621Z/mediciones.csv` |
| Latencia (captura histórica) | p50 / p95 | No comparable con el lote actual | `docs/dashboard_ep3.png` |
| Consistencia | Suite offline / validación | 286/286 (2026-11-24, determinista) / 12/12 (ClienteFalso) | `pytest -q -m "not integracion"`, `tests/resultado_validacion.json` |
| Errores | Errores técnicos / degradaciones | 0 / 0 (29 mediciones) | `docs/evidencia/ep3-20261124T061621Z/lote.json` |
| Recursos | Pico de Python (`tracemalloc`) | 312,7 KB | `docs/evidencia/ep3-20261124T061621Z/lote.json` |

![Figura 3. Panel de observabilidad](dashboard_ep3.png)

*Figura 3. Panel real de la app: latencia, memoria, percentiles, fases y trazabilidad.*

### 4.2 Análisis de registros y mejoras

El acumulado histórico de `trace_evals.jsonl` (5.654 eventos, 396 consultas) mostró 9,28 llamadas a herramientas por consulta y 33,3 % de replanificaciones fallidas; no son cifras del lote actual. Las mejoras implementadas fueron: trazas `traza.v1` con spans y `duration_ms`; etiquetado de cada medición con `modo`, `fase`, `trace_id` y `sesion_id`; revalidación del paquete; y registro de la solicitud y del correo en la traza. Las mejoras propuestas son: alarmas por p95 mayor a 600 ms en modo determinista y 1,5 s con Groq (sin medición real aún), caché de clima y deduplicación de herramientas, y medición por versión de modelo.

### 4.3 Seguridad y uso responsable

Las credenciales de Groq, LangSmith y SMTP se leen desde variables de entorno y no se escriben en logs. El modo determinista —activo por defecto en la demo— desactiva red y correo. La puerta de dominio evita responder fuera del caso organizacional y la revalidación anti-invención del corresponsal bloquea paquetes, fechas o precios inventados. Se implementaron controles parciales documentados en `docs/OWASP_SEGURIDAD.md`,
con equivalencia entre la lista 2025 y la reordenación de 2026 (y una matriz ASI
reducida): delimitación del pedido como dato no confiable y regla anti-inyección,
redacción de secretos y PII en trazas, checksum del catálogo interno, escape HTML
y saneamiento de correo, solicitud y correo solo mediante acción explícita,
filtro regional, citas obligatorias, límite de 12 por minuto por sesión y 60 por
minuto global, y longitudes acotadas. El checksum cubre solo
`data/internal/paquetes/`; `uv.lock` fija dependencias pero no sustituye un
análisis de vulnerabilidades, que queda pendiente. No se declara cumplimiento
total de OWASP. La IA se usó como apoyo de redacción y generación técnica; ideas,
decisiones y reflexiones son responsabilidad del equipo y las reflexiones
personales siguen pendientes.

## 5. Conclusiones y reflexión ética

**Reflexión personal — estudiante 1 (redactar sin IA):**
[NOMBRE: escribir aquí un párrafo propio sobre aprendizaje y contribución al proyecto.]

**Reflexión personal — estudiante 2 (redactar sin IA):**
[NOMBRE: escribir aquí un párrafo propio sobre aprendizaje y contribución al proyecto.]

## 6. Declaración de uso de inteligencia artificial

Se declara el uso de asistentes de IA para apoyo en redacción, búsqueda de
referencias y generación de apoyo técnico. La revisión final por los estudiantes
y las reflexiones individuales de la sección 5 quedan pendientes; no se afirma
que ya hayan sido revisadas ni se usó IA para redactar esas reflexiones. Guía de
referencia: https://bibliotecas.duoc.cl/ia.

## Referencias

Alammar, J., & Grootendorst, M. (2024). *Hands-on large language models*. O’Reilly Media.

DataLab, & Vankrunkelsven, S. (2025). *Building agents with LangChain and LangGraph*. Packt.

Equipo del proyecto. (2026a). *README del repositorio Mesa de Viaje*. GitHub.

Equipo del proyecto. (2026b). *Informe EP2 ISY0101* [Informe técnico]. Duoc UC.

Equipo del proyecto. (2026c). *Informe EP3 ISY0101* [Informe técnico]. Duoc UC.

OpenAI. (2023). GPT-4 technical report. *arXiv*. https://doi.org/10.48550/arXiv.2303.08774

OWASP Foundation. (2025). *OWASP Top 10 for LLM applications*. https://owasp.org/www-project-top-10-for-large-language-model-applications/
