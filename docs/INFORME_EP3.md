# Informe EP3 — Observabilidad del agente de itinerarios de ecoturismo

**ISY0101 Ingeniería de Soluciones con IA · Evaluación Parcial 3 · Noviembre 2026**

## 1. Contexto y objetivo

El prototipo `ep1-ecoturismo-agente` arma itinerarios de ecoturismo en el sur de
Chile con RAG sobre una base ChromaDB (Chroma, 2024), verifica clima, senderos y disponibilidad
de guía mediante herramientas, y replanifica ante conflictos. Las evaluaciones
funcionales de EP2 cerraron con 46/46 pruebas y 12/12 casos (Equipo del proyecto,
2026a). El objetivo de esta evaluación es distinto: medir el comportamiento del
sistema en ejecución, no solo su corrección. Se instrumentó `planificar()` con un
arnés basado en `time.perf_counter` y `tracemalloc` (Python Software Foundation,
2024), se conservaron las trazas en `logs/trace.jsonl` y se integró un panel de
observabilidad en la interfaz Streamlit. Las cifras de este informe provienen de
una corrida controlada de 50 consultas (`scripts/medir_ep3.py`, modo
determinista, sin red) y de las trazas acumuladas en el repositorio.

La pregunta que guía el análisis es: ¿qué dicen los datos reales de latencia,
errores, memoria y trazas sobre la confiabilidad del agente y qué conviene
cambiar primero?

## 2. Métricas implementadas

La Tabla 1 reúne las cinco familias exigidas por la pauta. Los valores de latencia,
error y memoria se calcularon sobre 50 registros de `logs/metricas_ep3.jsonl`
(agregador `resumen()` de `agent/metricas.py`, percentil por rango más cercano).
Cada registro incluye ahora `modo` y `fase`, y las trazas nuevas incluyen la marca
`t_ms`. Las métricas de recuperación provienen de `tests/metricas_rag.json`.

**Tabla 1**
*Métricas de observabilidad aplicadas al agente (datos reales del repositorio)*

| Familia | Métrica | Valor observado | Fuente |
|---|---|---|---|
| Latencia | Media / p50 / p95 / máx. de `planificar` | 410,08 / 365,72 / 545,89 / 1.772,63 ms | `logs/metricas_ep3.jsonl` (n=50) |
| Frecuencia de errores | Tasa de error | 0,00 (0/50) | `logs/metricas_ep3.jsonl` |
| Uso de recursos | Pico / mediana / media de memoria trazada | 2.899,6 / 96,7 / 156,8 KB | `logs/metricas_ep3.jsonl` |
| Precisión | Precision@1 y MRR | 1,00 / 1,00 (12 casos) | `tests/metricas_rag.json` |
| Precisión de contexto | Context precision / context recall | 0,28 / 1,00 | `tests/metricas_rag.json` |
| Consistencia | Faithfulness / answer relevancy | 1,00 / 1,00 | `tests/metricas_rag.json` |
| Consistencia funcional | Suite de pruebas / evaluaciones | 46/46 / 12/12 | README (Equipo del proyecto, 2026a) |

Dos precisiones evitarán lecturas erróneas. Primero, Precision@1 y MRR son 1,00
**por construcción**: el top-1 inicial encabeza siempre la lista recuperada, por
lo que miden estabilidad del ranking, no calidad informativa; el indicador útil
es *context precision* de 0,28, que considera la unión de la recuperación inicial
y la replanificación (Equipo del proyecto, 2026a). Segundo, `memoria_pico_kb` es
el pico de `tracemalloc` del proceso, no memoria residente (RSS); sirve para
comparar corridas entre sí, no para dimensionar un contenedor.

La distribución de latencia tiene una cola derecha corta: 31 mediciones entre
100 y 400 ms, 18 entre 400 y 1.000 ms, 1 en 1.000 ms o más y ninguna por debajo
de 100 ms. La media (410,08 ms) supera levemente la mediana (365,72 ms) por esa
única medición de 1.772,63 ms. Para alarmas conviene usar p95, no la media.

## 3. Análisis de trazas y hallazgos

`logs/trace.jsonl` acumula 74 eventos de demostración: 26 llamadas a herramienta,
12 recuperaciones, 10 consultas, 10 eventos de memoria, 9 respuestas finales,
2 inicios de replanificación, 2 replanificaciones efectivas, 2 selecciones
finales y 1 rechazo fuera de dominio. El acumulado de evaluaciones
(`logs/trace_evals.jsonl`, 5.654 eventos) cubre 396 consultas y permite calcular
proporciones estables.

**Hallazgo 1 — las herramientas dominan el trabajo por consulta.** En el
acumulado de evaluaciones hay 3.674 eventos de herramienta para 396 consultas
(9,28 por consulta), frente a 594 recuperaciones (1,5 por consulta). El cuello de
botella no es el buscador vectorial, sino la secuencia de verificaciones externas
(clima, estado de sendero, roster de guía). Una consulta típica encadena varias
verificaciones antes de decidir.

**Hallazgo 2 — la replanificación es frecuente y no siempre exitosa.** Se
registraron 198 inicios de replanificación en 396 consultas (0,50 por consulta);
132 terminaron en una alternativa viable y 66 en `replanificacion_fallida`
(33,3 % de los intentos). El caso se ve en la traza de demostración: para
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

**Hallazgo 4 — la anomalía de memoria es puntual y ya se puede atribuir.** Solo
1 de 50 mediciones supera 1.000 KB (2.899,6 KB) frente a una mediana de 96,7 KB;
el patrón apunta a la carga perezosa del modelo de embeddings, no a un
crecimiento sostenido. Las trazas históricas no tenían la marca `t_ms`, pero el
`Trazador` actual ya la escribe y `fases_desde_trace()` la usa: la duración por
fase dejó de ser una incógnita en las corridas nuevas.

La arquitectura que produce estas trazas se resume en la Figura 1 y el flujo de
adaptación ante conflictos en la Figura 2.

![Figura 1. Arquitectura del agente: RAG, herramientas, memoria y orquestación](figura-1-arquitectura.png)

**Figura 1.** Arquitectura del agente: RAG, herramientas, memoria y orquestación.
Archivo `docs/figura-1-arquitectura.png` (generado para el informe EP2).

![Figura 2. Flujo de replanificación ante conflicto](figura-2-adaptacion.png)

**Figura 2.** Flujo de replanificación ante conflicto. Archivo
`docs/figura-2-adaptacion.png` (generado para el informe EP2).

## 4. Dashboard de monitoreo

El panel *Observabilidad* de `app.py` consume `leer_metricas()` y `resumen()`
para el histórico, y `fases_desde_trace()` para la corrida actual. Muestra cinco
indicadores y una barra de duración por fase. La Figura 3 es una captura real del
panel tomada desde la interfaz desplegada en `localhost:8510`, después de
preparar un itinerario en modo determinista.

![Figura 3. Panel de observabilidad en ejecución](dashboard_ep3.png)

**Figura 3.** Panel *Observabilidad* capturado en la demo (archivo
`docs/dashboard_ep3.png`). La corrida mostrada registra 2.408 ms de latencia
total, 3.074 KB de memoria pico, p50/p95 de 761/2.408 ms sobre 56 corridas
acumuladas y 5 % de error histórico. Las fases de esa corrida muestran duraciones
reales: consulta → memoria 662 ms, memoria → recuperación 248 ms y
replan_inicio → recuperación 142 ms, entre otras.

El panel distingue los agregados históricos (`logs/metricas.jsonl`) de la corrida
controlada de la Tabla 1 (`logs/metricas_ep3.jsonl`): por eso el p95 de la
captura (2.408 ms) y el de la Tabla 1 (545,89 ms) no coinciden. El primero incluye
llamadas reales al proveedor y validaciones de fecha; el segundo aísla el pipeline
determinista. La comparación es parte del análisis: la cola derecha aparece cuando
hay red y modelo externo de por medio. El panel se actualiza después de cada
itinerario y distingue el modo *Groq real* del modo determinista en la cabecera.
Streamlit se usa solo como capa de presentación (Streamlit, 2024); el tracing de
LangSmith es opt-in y no-op sin clave (LangChain, 2024).

## 5. Recomendaciones y escalabilidad

1. **Etiquetar las mediciones por modo y por fase (ya implementado).** `medir()`
   y `medir_llamada()` guardan ahora `modo` y `fase`, y `Trazador` registra
   `t_ms`. El log deja de ser ambiguo: cada medición se atribuye al pipeline
   determinista o a Groq y a la fase que la produjo. Coste: dos campos y ninguna
   dependencia nueva.
2. **Alarmar sobre p95, no sobre la media.** En la corrida controlada el p95 es
   545,89 ms y un solo caso supera 1 s; en el histórico con proveedor externo
   el p95 de la captura llega a 2.408 ms. Fijar objetivo p95 < 600 ms en modo
   determinista y < 1,5 s con Groq, y revisar las llamadas al proveedor antes de
   optimizar el código local.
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

El sistema es consistente en lo que promete: 12/12 evaluaciones, precisión de
ranking estable y rechazos explícitos fuera de dominio. La corrida controlada
muestra p95 de 545,89 ms y cero errores; la captura del panel evidencia que la
cola derecha aparece cuando entran el proveedor y la red. Las mediciones ya
distinguen modo y fase, de modo que las anomalías pueden atribuirse. Queda
abierta la señal de producto: un tercio de las replanificaciones no encuentra
alternativa. El dashboard convierte esas señales en algo observable durante la
demo, cerrando el ciclo Medir → Analizar → Ajustar.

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
