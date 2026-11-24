# Guion de defensa EFT — Mesa de Viaje (10 min por estudiante)

Formato: reunión ejecutiva. El docente representa a la dirección de la agencia.
Cada estudiante defiende individualmente la solución del equipo.

## 0:00–1:00 — Síntesis del caso

"Mesa de Viaje necesitaba recomendar itinerarios verificables a partir de
documentos internos y fuentes externas, con trazabilidad para la dirección.
Construimos un agente que responde en lenguaje natural, cita sus fuentes,
 valida clima, sendero, guía y temporada, y registra una solicitud pendiente."
Palabras clave: caso, requerimiento, solución, por qué es adecuada.

## 1:00–2:30 — Justificación del diseño

- Groq `gpt-oss-120b` para la entrega; `gpt-oss-20b` para desarrollo; `ClienteFalso` para reproducibilidad.
- Embeddings locales + ChromaDB: sin exponer el corpus, sin API key.
- La UI/CLI llaman a `agent/orquestacion.py::ejecutar_turno`, un runtime único
  con LangGraph; las decisiones internas siguen encapsuladas en `planificar()`.
  CrewAI es un módulo opt-in que no se ejecuta en la demo.
- Mapa RA/IL → código y evidencia: `docs/MAPA_APRENDIZAJES_ISY0101.md`.
- Puerta de dominio y revalidación del paquete: respuesta honesta antes que inventar.

## 2:30–4:30 — Demo del agente

1. Abrir `http://localhost:8502`. Si se usa un laboratorio remoto, confirmar el
   puerto publicado antes de la defensa; no asumir 8501.
2. El **Modo determinista** viene activo por defecto (OWASP LLM06): es la red de seguridad. Actívalo hacia Groq solo para la evidencia real y vuelve a determinista si algo falla.
3. Caso 1: "kayak suave para principiantes en Chiloe", fecha 2026-12-08 → PAQ-001 sin conflicto.
4. Caso 2: "observacion de ballenas en el corcovado con guia biologo", 2027-01-09 → conflicto de guía y replanificación.
5. Pulsar **Verificar condiciones**. Abrir **Ver fuentes y comprobaciones** para
   mostrar citas `[F#]` y `[T#]`. Abrir **Revisar solicitud** para mostrar la
   confirmación explícita; el registro no confirma cupos.

## 4:30–5:30 — Arquitectura y herramientas

Mostrar la Figura 1. Recorrer: UI/CLI → `ejecutar_turno()` (LangGraph) →
`planificar()` → RAG, herramientas y memoria → respuesta. Identificar las
herramientas de consulta, la escritura de la solicitud y la replanificación.

## 5:30–6:30 — Memoria, planificación y orquestación

- Corto plazo: 20 turnos; largo plazo: Chroma filtrado por sesión, con un
  identificador único por turno independiente del tamaño del historial.
- No hay un umbral `min_sim` configurado: la recuperación es semántica y se
  restringe a la sesión.
- Replanificación respeta la negativa del LLM y bloquea la reserva si no hay paquete válido.
- `Trazador` registra las herramientas ejecutadas, incluida la solicitud de reserva.

## 6:30–8:00 — Resultados de observabilidad

Abrir **Herramientas de evaluación → Ver métricas y trazas**. Para las cifras
reproducibles, mostrar el panel del lote (`docs/evidencia/ep3-20261124T061621Z/dashboard.html`):
media 324,99 ms, p50 300,40 ms, p95 406,00 ms, 0 errores técnicos, pico Python
312,7 KB sobre 29 mediciones. Mencionar 286/286 pruebas offline (2026-11-24, determinista; histórico 243/243) y 12/12
evaluaciones con ClienteFalso; la Figura 3 es histórica y no se compara sin
declarar modo. No decir que las evaluaciones usaron Groq real.

## 8:00–9:15 — Mejoras y ética

Implementadas: spans con `duration_ms`, etiquetas `modo`/`fase`/`trace_id`,
solicitud con fecha planificada, correo dentro de la traza, caché de clima,
comparación antes/después y comprobante descargable.
Seguridad OWASP LLM 2026: prompt delimitado como DATA y regla anti-inyección,
redacción de secretos/PII en trazas, sanitización HTML/CRLF del correo, límite
de 12 req/min por sesión y 60 req/min global, checksum del catálogo interno y
modo determinista por defecto. Matriz con estados parciales en
`docs/OWASP_SEGURIDAD.md`; no decir que OWASP está 100 % cubierto.
Propuestas: alarmas p95 y deduplicación de 9,28 tools/consulta.
Ética: credenciales en entorno, sin correos en modo demo, declaración de IA y
reflexiones sin IA.

## 9:15–10:00 — Cierre

"La solución cumple el caso porque convierte una conversación en una
recomendación verificable y trazable; las métricas muestran dónde mejorar y ya
corregimos las fallas críticas detectadas."

## Preguntas probables

| Pregunta | Respuesta corta |
|---|---|
| ¿Por qué ChromaDB y no un vector store administrado? | Integración con LangChain, embeddings locales y separación de colecciones sin costo externo. |
| ¿Cómo evita alucinaciones? | Regla de citas, revalidación del paquete, puerta de dominio y corresponsal con validación anti-invención. |
| ¿Qué pasa si el LLM se niega durante una replanificación? | Se respeta: `paquete_id=None`, conflicto `rechazo_del_llm` y la reserva queda bloqueada. |
| ¿Por qué el p95 bajó de 2408 a 545 ms? | corrida controlada sin red, sin errores de fecha y con clima determinista; la traza histórica mezclaba Groq y fallos. |
| ¿Cómo se mide la consistencia? | 286 pruebas offline (2026-11-24; histórico 243) y 12 evaluaciones deterministas; precisión y recall RAG; errores técnicos vs. degradaciones. La fidelidad humana está pendiente. |
| ¿Qué haría con más tiempo? | Menos tools por consulta, alarmas p95 y un proxy con autenticación si se llega a desplegar. |
| ¿Cómo responden ante un prompt injection en vivo? | El pedido viaja entre etiquetas como DATA, la regla 9 del prompt lo ignora, la traza muestra el evento y el modo determinista sigue respondiendo solo desde el corpus. |
| ¿Y si alguien intenta saturar el servicio? | Rate limit de 12 req/min por sesión, timeout de 15 s en clima, caché y fallback determinista; el health check sigue respondiendo. |
| ¿Cómo evitan que cambien el corpus en la demo? | Checksum SHA-256 de todos los paquetes del corpus; si cambia, la app se detiene con un aviso de integridad. |
| ¿Dónde están las credenciales? | Fuera del repo, solo en variables de entorno de la instancia efímera; las trazas las redactan. |

## Desafío en vivo: protocolo de 30 segundos

1. No sacar la clave de Groq ni exponer `.env`.
2. Si aparece una entrada bloqueada, abrir **Herramientas de evaluación → Ver métricas y trazas** y mostrar la traza sanitizada.
3. Si el LLM se comporta mal, bajar a **Modo determinista** y repetir el caso.
4. Si el servicio se degrada, mostrar el rate limit y el health check.
5. Cerrar diciendo: "El ataque quedó registrado; ninguna herramienta de escritura se disparó".

> Recordatorio: las reflexiones personales de la sección 5 del informe deben
> escribirse sin apoyo de IA y con ejemplos concretos de la contribución de cada
> integrante.
