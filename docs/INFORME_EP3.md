# Informe EP3 — Observabilidad del agente de itinerarios de ecoturismo

**Borrador · ISY0101 Ingeniería de Soluciones con IA · Evaluación Parcial 3**

## 1. Contexto y objetivo

El prototipo `ep1-ecoturismo-agente` arma itinerarios de ecoturismo en el sur de
Chile con RAG sobre una base ChromaDB (Chroma, 2024), verifica clima, senderos y disponibilidad
de guía mediante herramientas, y replanifica ante conflictos. Las evaluaciones
funcionales de EP2 cerraron con 37/37 pruebas y 12/12 casos (Equipo del proyecto,
2026a), y la suite actual suma 41/41 con las cuatro pruebas del arnés de métricas. El objetivo de esta evaluación es distinto: medir el comportamiento del
sistema en ejecución, no solo su corrección. Se instrumentó `planificar()` con un
arnés basado en `time.perf_counter` y `tracemalloc` (Python Software Foundation,
2024), se conservaron las trazas en `logs/trace.jsonl` y se integró un panel de
observabilidad en la interfaz Streamlit.

La pregunta que guía el análisis es: ¿qué dicen los datos reales de latencia,
errores, memoria y trazas sobre la confiabilidad del agente y qué conviene
cambiar primero?

## 2. Métricas implementadas

La Tabla 1 reúne las cinco familias exigidas por la pauta. Los valores de latencia,
error y memoria se calcularon sobre los 50 registros de `logs/metricas.jsonl`
(con el agregador `resumen()` de `agent/metricas.py`, percentil por rango más
cercano). Las métricas de recuperación provienen de `tests/metricas_rag.json`.

**Tabla 1**
*Métricas de observabilidad aplicadas al agente (datos reales del repositorio)*

| Familia | Métrica | Valor observado | Fuente |
|---|---|---|---|
| Latencia | Media / p50 / p95 / máx. de `planificar` | 641,79 / 752,88 / 1.664,08 / 1.889,17 ms | `logs/metricas.jsonl` (n=50) |
| Frecuencia de errores | Tasa de error | 0,04 (2/50); ambos `ValueError` de fecha inválida | `logs/metricas.jsonl` |
| Uso de recursos | Pico / mediana / media de memoria trazada | 2.602,1 / 63,3 / 161,6 KB | `logs/metricas.jsonl` |
| Precisión | Precision@1 y MRR | 1,00 / 1,00 (12 casos) | `tests/metricas_rag.json` |
| Precisión de contexto | Context precision / context recall | 0,28 / 1,00 | `tests/metricas_rag.json` |
| Consistencia | Faithfulness / answer relevancy | 1,00 / 1,00 | `tests/metricas_rag.json` |
| Consistencia funcional | Suite de pruebas / evaluaciones | 41/41 / 12/12 | README (Equipo del proyecto, 2026a) |

Dos precisiones evitarán lecturas erróneas. Primero, Precision@1 y MRR son 1,00
**por construcción**: el top-1 inicial encabeza siempre la lista recuperada, por
lo que miden estabilidad del ranking, no calidad informativa; el indicador útil
es *context precision* de 0,28, que considera la unión de la recuperación inicial
y la replanificación (Equipo del proyecto, 2026a). Segundo, `memoria_pico_kb` es
el pico de `tracemalloc` del proceso, no memoria residente (RSS); sirve para
comparar corridas entre sí, no para dimensionar un contenedor.

La distribución de latencia es bimodal: 10 mediciones por debajo de 100 ms,
14 entre 100 y 400 ms, 13 entre 400 y 1.000 ms y 13 en 1.000 ms o más. Los dos
errores se detectan en 1,54 ms y 2,42 ms, es decir, antes de cualquier llamada
al modelo: la validación de fecha falla rápido y no consume cuota. La media
(641,79 ms) queda por debajo de la mediana (752,88 ms) justamente por esos dos
valores mínimos; para alarmas conviene usar p95, no la media.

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

**Hallazgo 4 — dos anomalías de memoria merecen seguimiento.** Solo 2 de 50
mediciones superan 1.000 KB (2.602,1 y 2.601,5 KB), mientras la mediana es
63,3 KB. El patrón sugiere mediciones tomadas mientras se cargaba el modelo de
embeddings o el primer cliente LLM, no un crecimiento sostenido. Como
contrapartida, las trazas históricas no contienen la marca `t_ms`: la duración
por fase solo puede calcularse en corridas nuevas con el `Trazador` instrumentado
en el árbol de trabajo, y el panel lo hace en vivo.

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
indicadores y una barra de duración por fase. La Figura 3 reconstruye su
composición a partir del código; **no es una captura de pantalla** (ver la nota
sobre evidencia visual al final).

**Figura 3.** Composición del panel de observabilidad (esquema reconstruido de
`app.py`, no captura).

```
┌─ Observabilidad ───────────────── latencia · errores · memoria ─┐
│ Latencia total          1.061 ms      (última medición)        │
│ Memoria pico               72 KB      (tracemalloc)             │
│ Error                      ninguno                              │
│ p50 / p95 (50 corridas)   753 / 1.664 ms                        │
│ Tasa de error              4%                                   │
│ DURACIÓN POR FASE                                               │
│   consulta → recuperación        ████████  — ms                 │
│   recuperación → herramienta     ████████████████  — ms         │
│   herramienta → respuesta_final  ██████████  — ms               │
└─────────────────────────────────────────────────────────────────┘
```

Las barras muestran la estructura del componente; el valor de cada fase queda
como `— ms` porque las trazas históricas no registran `t_ms` y este borrador no
ejecutó nuevas corridas. Los indicadores numéricos del panel sí corresponden a
los agregados reales de la Tabla 1. El panel se actualiza después de cada
itinerario y distingue el modo
*Groq real* del modo determinista en la cabecera, lo que permite interpretar si
una latencia alta proviene del proveedor o del propio pipeline. Streamlit se
usa solo como capa de presentación (Streamlit, 2024); el tracing de LangSmith es
opt-in y no-op sin clave (LangChain, 2024).

## 5. Recomendaciones y escalabilidad

1. **Etiquetar las mediciones por modo y por fase.** El log actual solo guarda
   `operacion=planificar`, por lo que la distribución bimodal no puede
   atribuirse con certeza. Añadir `modo` (determinista/Groq) y `fase` a cada
   registro es el cambio de mayor retorno: convierte una anomalía en una causa.
   Coste: dos campos y ninguna dependencia nueva.
2. **Alarmar sobre p95, no sobre la media.** Con p95 de 1.664,08 ms y p50 de
   752,88 ms, un umbral de 1,5 s ya habría señalado 6 de 50 corridas (12 %). Fijar
   objetivo p95 < 1,2 s y revisar las llamadas al proveedor antes de optimizar
   el código local.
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
el modo determinista permite demostrar el flujo sin consumir cuota ni datos
reales. Riesgo pendiente: las trazas sí contienen texto libre del cliente y
nombre del guía; si el sistema sale del entorno académico, esos campos deben
seudonimizar antes de persistirse. El estado de senderos es simulado por falta
de API pública (Equipo del proyecto, 2026b), limitación que debe
seguir declarada en cualquier informe.

## 7. Conclusión

El sistema es consistente en lo que promete: 12/12 evaluaciones, precisión de
ranking estable y rechazos explícitos fuera de dominio. El riesgo está en la
cola derecha del tiempo de respuesta: p95 de 1.664,08 ms, dependencia de nuevas
trazas para medir fases y un tercio de replanificaciones sin alternativa. Las
cinco recomendaciones priorizan etiquetar, alarmar y reducir verificaciones
antes que cambiar el modelo. El dashboard convierte esas señales en algo
observable durante la demo, cerrando el ciclo Medir → Analizar → Ajustar.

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
