# Informe EP3 — Observabilidad del agente de itinerarios de ecoturismo

**ISY0101 Ingeniería de Soluciones con IA · Evaluación Parcial 3 · Noviembre 2026**

## 1. Contexto y objetivo

El prototipo `ep1-ecoturismo-agente` arma itinerarios de ecoturismo en el sur de
Chile con RAG sobre una base ChromaDB (Chroma, 2024), verifica clima, senderos y disponibilidad
de guía mediante herramientas, y replanifica ante conflictos. Las evaluaciones
funcionales de EP2 se reportaron en entregas anteriores; en la sesión actual
la suite offline quedó en 286/286 pruebas (2026-11-24, modo determinista; el histórico era 243/243) y el conjunto de validación
independiente en 12/12 casos con `ClienteFalso` (Equipo del proyecto, 2026a).
El objetivo de esta evaluación es distinto: medir el comportamiento del sistema
en ejecución, no solo su corrección. Se instrumentó `planificar()` con un arnés
basado en `time.perf_counter` y `tracemalloc` (Python Software Foundation,
2024), se conservaron las trazas en `logs/trace.jsonl` y se integró un panel de
observabilidad en la interfaz Streamlit. Las cifras nuevas provienen del lote
`ep3-20261124T061621Z` de `scripts/medir_ep3.py`: 30 peticiones, 1 warm-up y
29 mediciones en modo determinista, sin red, sin Groq y sin SMTP.

La pregunta que guía el análisis es: ¿qué dicen los datos reales de latencia,
errores, memoria y trazas sobre la confiabilidad del agente y qué conviene
cambiar primero?

## 2. Métricas implementadas

La Tabla 1 reúne las cinco familias exigidas por la pauta. Los valores de latencia,
error y memoria se calculan sobre las 29 mediciones del lote actual
(`docs/evidencia/ep3-20261124T061621Z/mediciones.csv`) con el agregador
`resumen()` de `agent/metricas.py` y percentil por rango más cercano. Cada
registro incluye `modo`, `fase`, `trace_id` y `sesion_id`; las trazas nuevas
registran spans con `span_id`, `parent_span_id` y `duration_ms`. Las métricas de
recuperación provienen de `tests/metricas_rag.json`.

**Tabla 1**
*Métricas de observabilidad aplicadas al agente (datos reales del repositorio)*

| Familia | Métrica | Valor observado | Fuente |
|---|---|---|---|
| Latencia | Media / p50 / p95 / máx. de `planificar` | 324,99 / 300,40 / 406,00 / 461,59 ms | `docs/evidencia/ep3-20261124T061621Z/mediciones.csv` (n=29) |
| Frecuencia de errores | Errores técnicos y degradaciones | 0 / 0 (29 mediciones) | `docs/evidencia/ep3-20261124T061621Z/mediciones.csv` |
| Uso de recursos | Pico de Python (`tracemalloc`) | 312,7 KB | `docs/evidencia/ep3-20261124T061621Z/lote.json` |
| Precisión | Precision@1 y MRR | 0,92 / 0,92 (12 casos) | `tests/metricas_rag.json` |
| Precisión de contexto | Context precision / context recall | 0,26 / 1,00 | `tests/metricas_rag.json` |
| Validez y contrato | Validez de citas / cumplimiento de contrato | 1,00 / 0,83 | `tests/metricas_rag.json` |
| Consistencia funcional | Suite offline / validación independiente | 286/286 (2026-11-24, determinista) / 12/12 (ClienteFalso) | `docs/evidencia/validacion-final-ep3-eft.md`, `tests/resultado_validacion.json` |

Dos precisiones evitarán lecturas erróneas. Primero, la reproducción con
`ClienteFalso` demuestra contrato y determinismo, no consistencia de un proveedor
real; la fidelidad y la relevancia quedan pendientes de revisión humana en
`docs/revision_humana_ep3.md` (Equipo del proyecto, 2026a). Segundo,
`memoria_pico_kb` es el pico de `tracemalloc` del intérprete Python, no memoria
residente (RSS) ni CPU; sirve para comparar corridas entre sí, no para
dimensionar un contenedor. La media (324,99 ms) supera a la mediana (300,40 ms)
sin una cola larga en este lote; para alarmas conviene usar p95, no la media.

## 3. Análisis de trazas y hallazgos

El formato actual de `logs/trace.jsonl` es `traza.v1`: cada evento lleva
`trace_id`, `thread_id`, `operacion`, `modo`, `paso` y `hora_utc`, y los spans
asocian `span_id`, `parent_span_id` y `duration_ms`. Las corridas nuevas se
lean por `trace_id`, no por desplazamiento de líneas, de modo que dos peticiones
intercaladas no se mezclan. Los contadores de trazas históricas (por ejemplo,
5.654 eventos sobre 396 consultas) corresponden a artefactos anteriores y no se
presentan como medición del lote actual.

**Hallazgo 1 — las verificaciones externas dominan el trabajo por consulta.**
El acumulado histórico de evaluaciones (396 consultas) registró 9,28 eventos de
herramienta por consulta frente a 1,5 recuperaciones. El lote actual no vuelve
a medir esa proporción: su etapa más costosa fue `raíz → recuperacion`
(58.900,80 ms acumulados), que incluye la búsqueda local y el arranque del
índice, no una atribución aislada a embeddings. Una consulta típica encadena
varias verificaciones antes de decidir.

**Hallazgo 2 — la replanificación puede no encontrar alternativa.** En el
mismo acumulado histórico, un tercio de los intentos terminó en
`replanificacion_fallida`; el lote actual solo reporta 0 errores técnicos y 0
degradaciones, porque `replanificacion_fallida` es un resultado de negocio, no
una excepción. El caso se ve en la traza de demostración: para
«observación de ballenas en el Corcovado con guía biólogo», el agente consulta
el sendero (precaución), el clima (fuera del rango de ~16 días de Open-Meteo) y
el roster (guía sin agenda), y recién entonces inicia el replan con k=8. La
función de clima traduce el HTTP 400 a un motivo legible en vez de exponer el
error crudo (Equipo del proyecto, 2026b), de modo que la ausencia de pronóstico
no se confunde con un conflicto.

**Hallazgo 3 — la puerta de dominio funciona y ahorra trabajo.** La consulta
«kayak viña del mar diciembre» produce recuperación de paquetes pero termina con
`paquete_id: null` y un evento `fuera_de_dominio`: el veto por marcador evita
ofrecer un paquete de otra región aunque la actividad calce (Equipo del
proyecto, 2026a). Es la evidencia de que la consistencia depende de reglas
explícitas, no solo del modelo.

**Hallazgo 4 — la memoria se mide como pico de Python y las fases ya son
reales.** El lote actual reporta 312,7 KB de pico de `tracemalloc`, sin la
anomalía aislada de corridas anteriores; esa cifra no es RSS ni memoria del
proceso completo. Las trazas antiguas no tenían spans y el panel muestra **N/D**
en lugar de inventar tiempos; en las corridas nuevas `fases_desde_trace()` usa
únicamente `duration_ms` de los spans.

La arquitectura que produce estas trazas se resume en la Figura 1 y el flujo de
adaptación ante conflictos en la Figura 2.

![Figura 1. Arquitectura del agente: RAG, herramientas, memoria y orquestación](figura-1-arquitectura.png)

**Figura 1.** Arquitectura del agente: RAG, herramientas, memoria y orquestación.
Archivo `docs/figura-1-arquitectura.png` (generado para el informe EP2).

![Figura 2. Flujo de replanificación ante conflicto](figura-2-adaptacion.png)

**Figura 2.** Flujo de replanificación ante conflicto. Archivo
`docs/figura-2-adaptacion.png` (generado para el informe EP2).

## 4. Dashboard de monitoreo

El panel *Observabilidad* de `app.py` filtra `logs/metricas.jsonl` por modo,
operación, `sesion_id` y `trace_id` con `filtrar_mediciones()`, y separa
registros legados e ignorados en lugar de mezclarlos con la corrida actual.
Muestra n, p50/p95 en ms, errores técnicos y degradaciones por separado, pico de
Python y la duración de fases desde spans (`N/D` si no los hay). La evidencia
actual es HTML del propio panel en
`docs/evidencia/ep3-20261124T061621Z/dashboard.html`; la Figura 3 es una
captura histórica, no la medición de la Tabla 1.

![Figura 3. Panel de observabilidad en ejecución](dashboard_ep3.png)

**Figura 3.** Captura histórica del panel (`docs/dashboard_ep3.png`) tomada en
otra corrida; no se usa para calcular las cifras de este informe.

El panel distingue la corrida identificada por `trace_id` de los agregados
filtrados y de los registros legados: por eso el p95 de la captura histórica y el
p95 de la Tabla 1 no son comparables sin declarar modo, conjunto y fecha. En el
lote actual el modo es determinista y el proveedor de clima es un stub; no se
atribuyen diferencias a Groq. Streamlit se usa solo como capa de presentación
(Streamlit, 2024); el tracing de LangSmith es opt-in y no-op sin clave
(LangChain, 2024).

## 5. Recomendaciones y escalabilidad

1. **Correlacionar por `trace_id` y medir spans reales (ya implementado).**
   `medir()` y `medir_llamada()` guardan `modo`, `fase`, `trace_id` y
   `sesion_id`; `Trazador` registra spans con `duration_ms`. El panel filtra por
   la corrida en vez de sumar el histórico global. Coste: campos adicionales y
   ninguna dependencia nueva.
2. **Alarmar sobre p95, no sobre la media.** En el lote actual el p95 es
   406,00 ms y ningún caso supera 500 ms con ClienteFalso. Fijar objetivo
   p95 < 600 ms en modo determinista sería una propuesta, no una medición con
   Groq real; antes de optimizar conviene repetir la corrida con proveedor
   autorizado.
3. **Reducir verificaciones redundantes.** Con 9,28 herramientas por consulta,
   agrupar las comprobaciones de clima/sendero/guía en una sola pasada o
   memorizar por (paquete, fecha) recortaría latencia y cuota sin tocar la
   lógica de decisión.
4. **Tratar el 33,3 % de replanificaciones fallidas como señal de producto.**
   No es un error técnico, pero indica que el corpus no cubre ciertas
   combinaciones de fecha y región; conviene registrarlo como evento de
   cobertura y alimentar la ingesta de paquetes.
5. **Escalar con métricas por versión de modelo.** Groq ofrece `gpt-oss-20b`
   para desarrollo y `120b` para respuesta final (Groq, 2024); separar sus
   latencias permitiría decidir cuándo el modelo rápido es suficiente.

## 6. Seguridad y uso responsable

La instrumentación registra tipos de evento, duraciones y resultados, no
credenciales: la clave de Groq y las credenciales SMTP viven en variables de
entorno y no se escriben en `logs/`. El tool de clima no requiere API key y el
envío de correo falla suavemente si faltan `SMTP_USER`/`SMTP_PASS`, sin bloquear
la reserva (Equipo del proyecto, 2026a). La puerta de dominio y el veto por
cobertura evitan inventar disponibilidad u ofrecer paquetes fuera de la zona, y
el modo determinista usa pronóstico local y bloquea el envío de correo, por lo
que permite demostrar el flujo sin consumir cuota, tocar red ni enviar datos
reales. La reserva y el correo quedan registrados en la traza, de modo que la
escritura también es auditable. Riesgo pendiente: las trazas contienen texto
libre del cliente y nombre del guía; si el sistema sale del entorno académico,
esos campos deben seudonimizar antes de persistirse. El estado de senderos es simulado por falta
de API pública (Equipo del proyecto, 2026b), limitación que debe
seguir declarada en cualquier informe.

## 7. Conclusión

El sistema cumple los contratos verificables en modo determinista: 286/286 (2026-11-24, determinista; histórico 243/243)
pruebas offline, 12/12 casos de validación, precisión de ranking estable y
rechazos explícitos fuera de dominio. La corrida controlada muestra p95 de
406,00 ms, pico Python de 312,7 KB y cero errores técnicos. Las mediciones ya
distinguen modo, fase y `trace_id`, de modo que las anomalías pueden atribuirse
dentro de una sola petición. Quedan abiertas dos señales: la proporción histórica
de replanificaciones sin alternativa y la revisión humana de fidelidad y
relevancia. El dashboard convierte esas señales en algo observable, cerrando el
ciclo Medir → Analizar → Ajustar sin presentar el modo simulado como operación
real.

## Referencias

Chroma. (2024). *Chroma documentation* [Documentación en línea].
https://docs.trychroma.com/

Equipo del proyecto. (2026a). *README de ep1-ecoturismo-agente* [Archivo de
repositorio]. https://github.com/beibanezv/ep1-ecoturismo-agente

Equipo del proyecto. (2026b). *agents.md: decisiones y bitácora del semestre*
[Archivo de repositorio]. https://github.com/beibanezv/ep1-ecoturismo-agente

Groq. (2024). *Groq API documentation* [Documentación en línea].
https://console.groq.com/docs

LangChain. (2024). *LangSmith observability* [Documentación en línea].
https://docs.langchain.com/langsmith/observability

Open-Meteo. (2024). *Open-Meteo weather API documentation* [Documentación en
línea]. https://open-meteo.com/en/docs

Python Software Foundation. (2024). *tracemalloc — Trace memory blocks allocated
by Python* [Documentación en línea]. https://docs.python.org/3/library/tracemalloc.html

Streamlit. (2024). *Streamlit documentation* [Documentación en línea].
https://docs.streamlit.io/
