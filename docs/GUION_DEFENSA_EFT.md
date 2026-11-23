# Guion de defensa EFT — Mesa de Viaje (10 min por estudiante)

Formato: reunión ejecutiva. El docente representa a la dirección de la agencia.
Cada estudiante defiende individualmente la solución del equipo.

## 0:00–1:00 — Síntesis del caso

"Mesa de Viaje necesitaba recomendar itinerarios verificables a partir de
documentos internos y fuentes externas, con trazabilidad para la dirección.
Construimos un agente que responde en lenguaje natural, cita sus fuentes,
valida clima, sendero, guía y temporada, y registra la reserva."
Palabras clave: caso, requerimiento, solución, por qué es adecuada.

## 1:00–2:30 — Justificación del diseño

- Groq `gpt-oss-120b` para la entrega; `gpt-oss-20b` para desarrollo; `ClienteFalso` para reproducibilidad.
- Embeddings locales + ChromaDB: sin exponer el corpus, sin API key.
- LangGraph para la reserva condicional; CrewAI como revisión opt-in, no en cada consulta.
- Puerta de dominio y revalidación del paquete: respuesta honesta antes que inventar.

## 2:30–4:30 — Demo del agente

1. Abrir `http://localhost:8501` (o el puerto del AWS lab).
2. El **Modo determinista** viene activo por defecto (OWASP LLM10): es la red de seguridad. Actívalo hacia Groq solo para la evidencia real y vuelve a determinista si algo falla.
3. Caso 1: "kayak suave para principiantes en Chiloe", fecha 2026-12-08 → PAQ-001 sin conflicto.
4. Caso 2: "observacion de ballenas en el corcovado con guia biologo", 2027-01-09 → conflicto de guía y replanificación.
5. Mostrar citas `[F#]` y `[T#]`, memoria de la sesión y traza.

## 4:30–5:30 — Arquitectura y herramientas

Mostrar la Figura 1. Recorrer: UI → LangGraph → agente → RAG → herramientas →
memoria. Nombrar las tres herramientas de consulta, la de escritura y la
replanificación como razonamiento.

## 5:30–6:30 — Memoria, planificación y orquestación

- Corto plazo: 20 turnos; largo plazo: Chroma con `turno_num` persistente.
- Filtro `min_sim=0.55` para no citar recuerdos ajenos.
- Replanificación respeta la negativa del LLM y bloquea la reserva si no hay paquete válido.
- `Trazador` registra todas las herramientas, incluida la reserva.

## 6:30–8:00 — Resultados de observabilidad

Mostrar la Figura 3 (panel real): media 410,08 ms, p50 365,72 ms, p95 545,89 ms,
0 % de error, pico 2899,6 KB. Mencionar 57/57 pruebas y 12/12 evaluaciones Groq.
Contrastar con la traza histórica (p50 761 ms, p95 2408 ms) y explicar el cambio
por modo determinista y corrección de errores de fecha.

## 8:00–9:15 — Mejoras y ética

Implementadas: `t_ms` por fase, etiquetas `modo`/`fase`, reserva con fecha
planificada, correo dentro de la traza, memoria sin estancamiento, caché de
clima y senderos, comparación ANTES→DESPUÉS y voucher descargable.
Seguridad OWASP LLM 2025: prompt delimitado como DATA y regla anti-inyección,
redacción de secretos/PII en trazas, sanitización HTML/CRLF del correo, rate
limit de 12 req/min por sesión, checksum del corpus y modo determinista por
defecto. Matriz completa en `docs/OWASP_SEGURIDAD.md`.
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
| ¿Cómo se mide la consistencia? | 57 pruebas y 12 evaluaciones; precisión y recall RAG; tasa de error por medición. |
| ¿Qué haría con más tiempo? | Menos tools por consulta, alarmas p95 y un proxy con autenticación para 8501. |
| ¿Cómo responden ante un prompt injection en vivo? | El pedido viaja entre etiquetas como DATA, la regla 9 del prompt lo ignora, la traza muestra el evento y el modo determinista sigue respondiendo solo desde el corpus. |
| ¿Y si alguien intenta saturar el servicio? | Rate limit de 12 req/min por sesión, timeout de 15 s en clima, caché y fallback determinista; el health check sigue respondiendo. |
| ¿Cómo evitan que cambien el corpus en la demo? | Checksum SHA-256 con manifiesto de 16 paquetes; si cambia, la app se detiene con un aviso de integridad. |
| ¿Dónde están las credenciales? | Fuera del repo, solo en variables de entorno de la instancia efímera; las trazas las redactan. |

## Desafío en vivo: protocolo de 30 segundos

1. No sacar la clave de Groq ni exponer `.env`.
2. Si aparece un payload raro, abrir **Pulso** y mostrar la traza sanitizada.
3. Si el LLM se comporta mal, bajar a **Modo determinista** y repetir el caso.
4. Si el servicio se degrada, mostrar el rate limit y el health check.
5. Cerrar diciendo: "El ataque quedó registrado; ninguna herramienta de escritura se disparó".

> Recordatorio: las reflexiones personales de la sección 5 del informe deben
> escribirse sin apoyo de IA y con ejemplos concretos de la contribución de cada
> integrante.
