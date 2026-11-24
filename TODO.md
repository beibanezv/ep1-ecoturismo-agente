# TODO — Cierre EP3/EFT y evolución del agente

> **Para quien ejecute este plan:** usar la skill `executing-plans` y trabajar
> secuencialmente, una tarea verificable a la vez. El ejecutor previsto es
> **`opencode/hy4-flash-free`**, sin subagentes ni cambios de modelo automáticos.
> Este archivo es el plan y la bitácora; no crear otros planes competidores.

**Fecha de revisión:** 24 de noviembre de 2026.  
**Proyecto:** `ep1-ecoturismo-agente`. Todas las rutas siguientes son relativas a
esta carpeta, salvo las que empiezan por `../`.  
**Objetivo:** entregar un prototipo académico coherente, verificable y honesto,
con evidencia de lo aprendido; después convertirlo, si se decide, en una
herramienta operativa de agencia. No intentar ambas cosas simultáneamente.

**Arquitectura objetivo para el cierre:** conservar Python, Streamlit, Groq,
embeddings locales y Chroma; corregir el estado compartido entre chat,
verificación y solicitud; observar el mismo flujo que realmente ejecuta el
usuario. Conectar LangGraph de forma comprobable antes de anunciarlo como
runtime de la aplicación. No introducir otro framework, servidor MCP, base de
datos o equipo multiagente para aparentar cobertura académica.

**Stack que se conserva:** Python 3.13, `uv`/`uv.lock`, Streamlit, Groq mediante
los clientes existentes, `paraphrase-multilingual-MiniLM-L12-v2`, Chroma y pytest.
Desarrollo con `ClienteFalso` y herramientas simuladas; llamadas reales solo con
autorización y presupuesto explícitos.

**Especificación de este plan:** los requisitos, contratos, decisiones y
criterios de aceptación incluidos aquí. Fuentes de autoridad:

- `../ev3-instrucciones/EP3_ISY0101_Estudiante.pdf`.
- `../ev3-instrucciones/EFT_ISY0101_Estudiante.pdf`.
- `../ev3-instrucciones/README.md`, como índice, no sustituto de las pautas.
- `../Ingenieria-de-Soluciones-con-IA/`: referencias de clase en §4.
- Código actual del proyecto. Si contradice un informe, no asumir que el informe
  describe una funcionalidad implementada.

## 1. Antes de empezar: alcance, riesgos y reglas

### 1.1 Qué demostró la revisión y qué no

La revisión anterior encontró una base útil de preplanificación: catálogo,
RAG, herramientas de consulta, replanificación, chat, registro local y panel.
**No demostró que el proyecto cumpla íntegramente EP3/EFT ni OWASP.**

Se inspeccionaron código, pruebas, informes, notebook, pautas, fuentes oficiales
de OWASP y parte de la UI en lectura. Se reprodujo en memoria el sobrescrito de
la memoria semántica después de 20 turnos. Se comprobó sintaxis, pero **no se
ejecutó la suite completa ni una reserva/Groq/SMTP end-to-end en esa auditoría**.
Los conteos históricos de pruebas no son una certificación del estado actual.

La primera auditoría no había revisado el temario. Para este plan sí se leyeron
el índice y guía del curso, los README centrales de RA1, RA2 y RA3, el puente
RA2→RA3, criterios de frameworks, arquitectura y referencias de seguridad y
trazabilidad. **No se ejecutaron todos los ejemplos ni se revisó cada notebook
o video del semestre.**

### 1.2 Restricciones obligatorias del ejecutor

- [ ] Leer `agents.md`, este archivo y las instrucciones aplicables antes de editar.
- [ ] Registrar `git status --short` y `git diff --stat` iniciales. Hay mucho
  trabajo previo modificado y sin seguimiento; **no es basura ni trabajo propio**.
- [ ] No usar `reset --hard`, `checkout --`, `clean`, borrados amplios, `stash`
  automático ni sobrescribir archivos para “partir limpio”.
- [ ] No crear un worktree desde `HEAD` y suponer que contiene el estado actual:
  omitiría módulos y cambios aún no confirmados. No mover la sesión ni copiar
  secretos para resolver esto.
- [ ] No leer ni mostrar `.env`, claves, sesiones personales, reservas reales o
  cuerpos de correo. Usar datos ficticios y rutas temporales.
- [ ] No subir archivos, hacer push, publicar una app, enviar correo ni entregar
  en AVA automáticamente. No contratar servicios ni gastar créditos.
- [ ] No detener el Streamlit del usuario que ya esté en el puerto 8502.
  Una prueba futura debe usar una instancia propia y un puerto distinto.
- [ ] No ejecutar todavía `scripts/medir_ep3.py`, ingestas, evaluaciones o tests
  con efectos de escritura. Primero completar **T00**.
- [ ] No cambiar de proveedor, descargar modelos grandes ni actualizar todas las
  dependencias. Consultar Context7 si una implementación depende de una API.
- [ ] No modificar el repositorio del curso ni `ep2-rescate-agente`.
- [ ] No debilitar validaciones, borrar pruebas ni convertir un fallo en `skip`
  para lograr una pantalla verde. Un `skip` debe tener motivo y contarse.
- [ ] No redactar conclusiones, justificaciones técnicas ni reflexiones
  personales del EFT: la pauta las reserva a los estudiantes. Ver **H01**.
- [ ] No revelar razonamiento privado del modelo. Registrar decisiones
  observables, herramientas, entradas saneadas, resultados y tiempos.
- [ ] No afirmar “seguro”, “OWASP cumplido”, “cupos confirmados” o “probado en
  Colab” sin la evidencia correspondiente.

### 1.3 Cómo trabajar sin consumir la noche en un bucle

1. Leer únicamente la tarea activa, sus dependencias y los símbolos afectados.
   Buscar todos sus llamadores antes de cambiar una interfaz.
2. Escribir un test pequeño que reproduzca el problema; ejecutarlo y observar
   el fallo correcto. Un error de importación no prueba el defecto de negocio.
3. Hacer el cambio mínimo, ejecutar ese test y después las regresiones indicadas.
4. Actualizar el estado y evidencia aquí. Nunca marcar completa una tarea solo
   porque existe código o un subagente dijo que terminó.
5. Un bloqueo tiene **hasta tres intentos distintos o 45 minutos**, lo que ocurra
   primero. Anotar causa, comando y siguiente paso; continuar solo con una tarea
   independiente. No hacer 15 variantes del mismo parche.
6. No empezar otra tarea si quedan menos de 20 minutos del presupuesto de
   ejecución. Cerrar evidencia y dejar un traspaso claro.
7. No hacer commits que absorban trabajo previo. Si el usuario autoriza commits,
   usar unidades pequeñas, mensajes simples en español y revisar el diff
   seleccionado. Sin esa autorización, dejar cambios identificados, sin push.

**Definición general de terminado:** cambio + prueba de comportamiento +
regresión relevante + documentación afectada coherente + evidencia con fecha,
comando, resultado y limitaciones. Los tests AST o de cadenas sirven como apoyo;
no sustituyen pruebas de ejecución de flujos.

**Estados permitidos:** `pendiente`, `en curso`, `bloqueada`, `verificada`,
`requiere humano`, `diferida`. Marcar `[x]` solo cuando todos los criterios de
esa tarea estén respaldados. Los tiempos siguientes son orientativos, sin
descargas, no promesas de velocidad de hy4.

### 1.4 Orden y puntos de parada

| Ruta | Orden recomendado | Cuándo parar |
|---|---|---|
| Seguridad del trabajo | T00 | Si no se pueden aislar datos/red, no ejecutar pruebas con efectos |
| Cierre EP3 | T01 → T02 → T04 → T06 → T08 → T09 → T10 → T11 → T12 → T14 | No esperar a terminar todas las mejoras para corregir afirmaciones falsas |
| Cierre EFT | T03 → T05 → T07 → T13 → T15 → T16 → T17 | Requiere además H01–H05; no es enteramente automatizable |
| Producto real | B01–B09 | Diferido; no iniciar automáticamente esta noche |

T08 puede instrumentar primero el flujo actual y ampliarse al conectar T07.
T14 se actualiza con el estado **real**, aunque alguna implementación siga
bloqueada. Las dependencias de cada tarea prevalecen sobre el orden de la tabla.
Las rutas no son proyectos independientes: antes de empezar una tarea de EFT,
comprobar también sus dependencias de la ruta EP3. No repetir T00 ni rehacer una
tarea ya verificada. T07 no bloquea la instrumentación inicial de T08; después
de conectar el grafo, repetir la comprobación de trazas y las mediciones afectadas.

**No cabe garantizar todo este archivo en una noche.** Priorizar corregir
riesgos, producir evidencia y cerrar entregables, no aumentar el número de
casillas marcadas. La pauta indexada indica EP3 el **24/11/2026 a las 23:59
UTC-3**, con un intento en AVA; H05 debe confirmar eso en la plataforma.
No se infiere aquí una fecha exacta para EFT.

### 1.5 Foco de revisión transversal

Estas situaciones tienen dueño y pruebas obligatorias:

1. Cambio de fecha, paquete, sesión o modo con un resultado antiguo visible:
   **T02**, jamás registrar usando una preparación desactualizada.
2. Clima ausente, vencido o fuera del horizonte: **T04**, desconocido no es seguro.
3. Fallo de escritura o correo después de pulsar registrar: **T01/T06**, no dejar
   la UI bloqueada ni registrar/envíar dos veces al reintentar.
4. Más de 20 turnos y dos conversaciones distintas: **T03/T05/T10**, no sobrescribir
   recuerdos ni mezclar personas.
5. Notebook limpio y métricas mezcladas o antiguas: **T09/T12/T13**, no presentar
   simulación, validación de citas o evidencia histórica como calidad real actual.

## 2. Contratos que las tareas deben conservar o completar

### 2.1 Interfaces existentes que no deben romperse por accidente

- `AgentePlanificador.planificar(consulta, fecha=None, sesion_id=None,
  modo="plan", on_chunk=None, paquete_id_elegido=None) -> PlanRespuesta`.
  Sus modos actuales son `plan` y `consulta`.
- `AgentePlanificador.conversar(consulta, historial=None, on_chunk=None,
  borrador=None, revisacion=None) -> PlanRespuesta`.
- El texto público de `PlanRespuesta` es **`texto`**, no `respuesta`.
- `MemoriaAgente(dir_chroma=None, archivo_sesiones=None)` permite inyectar
  **ambas** rutas. Inyectar solo el JSON no aísla Chroma.
- `crear_reserva(paquete_id, fecha_iso, cliente="sin-nombre") -> dict` devuelve
  ruta y registro; puede indicar `duplicado=True`.
- `es_conflicto_climatico(pronostico) -> tuple[bool, str]` tiene llamadores
  existentes. No cambiar su tipo a escondidas; T04 añade un estado explícito.
- `Trazador.registrar(tipo, **detalle) -> dict` y lectores JSONL deben seguir
  aceptando registros históricos sin identificadores nuevos.
- Conservar las opciones útiles de `main.py`, especialmente `--falso`,
  `--fecha`, `--sesion`, `--pasos`, `--reservar` y `--cliente`.

### 2.2 Decisiones comunes para evitar implementaciones incompatibles

- **Solicitud, no reserva operativa:** hasta B01, el archivo local representa
  una `solicitud_pendiente`, no asignación transaccional de cupos/guías.
- **Modo de operación** (`plan`, `consulta`, `chat`) y **modo de ejecución**
  (`falso`, `groq`) son campos distintos. No reutilizar uno para ambos.
- **`trace_id`** identifica una petición; **`thread_id`** una conversación;
  **`span_id`** una etapa/herramienta. Una conversación tiene varias peticiones.
- **Estado climático:** `apto`, `conflicto`, `desconocido`. “Apto” significa
  únicamente que no se activaron las reglas de esta demo, no seguridad certificada.
- **Estado de verificación:** `verificado`, `con_conflicto` o `pendiente`.
  Una solicitud con clima desconocido debe quedar `pendiente`, nunca confirmada.
- **Recuerdos:** identificador único por turno nuevo, independiente del tamaño
  del buffer. No se exige conservar el falso contrato de un contador que hoy
  no existe; sí conservar los registros antiguos sin destruirlos.
- **Uso del modelo:** tokens no disponibles = `null`/indicador de desconocido,
  no un cero inventado. Costos desconocidos = no estimados, no “gratis”.

## 3. Tareas de cierre académico

### T00 — Aislar las pruebas y establecer una línea base segura

**Estado:** [x] verificada · **Prioridad:** bloqueante · **Tiempo:** 30–60 min.  
**Depende de:** nada.  

**Ruling:** el modelo de embeddings está cacheado y el índice real se usa solo
en modo lectura; en lugar de un doble de `Recuperador` se fijó
`HF_HUB_OFFLINE=1` para que la suite offline no consulte el hub. Costo si está
mal: una integración autorizada que quiera descargar modelos debe anular
explícitamente ese flag (no existe aún ninguna integración marcada).  
**Ruling:** no se crea workspace `.superpowers/` ni se hacen commits: `TODO.md`
es simultáneamente plan y bitácora, y el árbol tiene trabajo previo sin
confirmar. Costo si está mal: la trazabilidad vive solo en este archivo y en el
historial de la sesión, no en commits por tarea.  
**Archivos:** `tests/conftest.py`, `tests/test_memoria_reserva.py`,
`tests/test_orquestacion.py`, demás tests que instancien memoria/reservas;
crear `tests/test_aislamiento.py` si no hay uno equivalente.

**Problema comprobado:** algunos tests reciben `tmp_path` pero escriben reservas
reales o usan la colección Chroma predeterminada. `conftest.py` no bloquea
Groq/SMTP/HTTP ni redirige todos los logs. Ejecutarlos sin aislarlos puede
contaminar la demo. `scripts/medir_ep3.py` también escribe y reinicia evidencia.

**Interfaz:** reutilizar las rutas inyectables de `MemoriaAgente` y `Trazador`;
las fixtures deben parchear el símbolo donde se usa, no solo su definición.
Separar pruebas unitarias offline de integraciones con red/embeddings.

- [x] Buscar en tests y scripts todas las instancias de memoria, `crear_reserva`,
  `medir`, trazadores y clientes reales; enumerar sus destinos. Destinos
  encontrados: `logs/metricas.jsonl`, `logs/trace.jsonl`,
  `memoria/sesiones.json`, `chroma_db/`, `data/reservas/` y la red
  (Groq/SMTP/Open-Meteo/HF Hub). Los parcheos van en el símbolo que se usa al
  llamar (`metricas.ARCHIVO_METRICAS`, `trace.DIR_LOGS`,
  `memoria.ARCHIVO_SESIONES`/`DIR_CHROMA`, `reserva.DIR_RESERVAS`).
- [x] Crear fixtures con JSON, Chroma, reservas, métricas y trazas en `tmp_path`.
  No se creó doble de `Recuperador`: el índice real se consulta en lectura y el
  modelo se carga desde caché con `HF_HUB_OFFLINE=1` (ver Ruling arriba).
- [x] Para memoria unitaria, parchear `MemoriaAgente._coleccion` antes de usarla
  para devolver una colección en RAM; así no se construye internamente
  `SentenceTransformerEmbeddingFunction`. No hace falta añadir una opción pública
  de embeddings solo para estos tests. La integración con Chroma real va separada.
- [x] Añadir `test_unitarios_no_escriben_en_rutas_del_proyecto`: al ejecutar un
  turno y una solicitud ficticia, las escrituras quedan bajo `tmp_path`.
- [x] Añadir `test_red_y_smtp_bloqueados_en_suite_offline`: una llamada real
  inesperada falla de inmediato con un mensaje comprensible.
- [x] Clasificar integraciones existentes que necesitan índice/modelo/red. No
  sustituirlas por un mock que después se presente como integración real.
  Resultado: ningún test existente está marcado `integracion`; la suite usa el
  índice real en lectura y cualquier salida a red/SMTP falla. `scripts/medir_ep3.py`,
  `eval_agent.py`, `diagnostico_evals.py` y `verify_groq.py` quedan fuera de la
  suite y siguen siendo acciones autorizadas, no pruebas offline.
- [x] Ejecutar primero
  `.\.venv\Scripts\python.exe -m pytest tests/test_aislamiento.py -q`.
  Solo después ejecutar la selección offline y registrar pasados/fallados/omitidos.

**Aceptación:**

- [x] Ninguna prueba offline usa datos personales, SMTP, Groq, Open-Meteo ni
  descarga embeddings; un intento inesperado se detecta. Evidencia: el socket
  y `requests`/SMTP/Groq están bloqueados y la suite completa pasó; el primer
  intento (antes de `HF_HUB_OFFLINE`) falló con `LlamadaDeRedNoPermitida`, lo
  que confirma que el guard detecta el acceso inesperado.
- [x] Dos ejecuciones consecutivas no aumentan reservas, sesiones o logs de la demo.
  Comprobarlo sin imprimir sus contenidos. Antes/después idénticos:
  `file:367844:…|file:342591:…|file:18367:…|dir:5` (solo tamano/mtime/cantidad).
- [x] Existe un comando documentado para la suite offline y otro para integración
  autorizada; se sabe exactamente qué no cubre el primero. Offline:
  `& ".venv\Scripts\python.exe" -m pytest -q -m "not integracion"` (173 pasados).
  Integración autorizada: marcar con `@pytest.mark.integracion` y ejecutar
  `& ".venv\Scripts\python.exe" -m pytest -q -m integracion`; today no hay tests
  así y esa ruta debe anular `HF_HUB_OFFLINE` si se quiere descargar el modelo.
  Lo que no cubre la suite offline: escrituras reales, Groq/SMTP/Open-Meteo,
  descargas y `scripts/medir_ep3.py`/evals con efecto en evidencia.
- [x] La línea base registra fallos preexistentes; no se exige que todo pase para
  documentarla ni se atribuye al nuevo trabajo un fallo ya presente. Línea base
  medida ya aislada: 173/173 pasados, 0 omitidos. No se corrió la suite sin
  aislar antes del cambio, así que no hay inventario de fallos preexistentes;
  los 41 fallos del primer intento fueron del guard de red, no del código previo
  (quedaron resueltos con `HF_HUB_OFFLINE=1`, ver bitácora §9).

---

### T01 — Recuperar la UI después de errores de preparación o registro

**Estado:** [x] verificada · **Prioridad:** P0 · **Tiempo:** 20–40 min.  
**Depende de:** T00.  
**Archivos:** `app.py`: `_reservar`, `_ejecutar` y diálogo de registro;
`tests/test_ui_correo.py`, `tests/test_chat_preparacion.py`.

**Problema:** `_reservar` activa `reservando=True`; una excepción puede salir sin
restablecerlo. Un fallo al preparar puede dejar visible una preparación anterior.
Cerrar el diálogo antes de saber el resultado también oculta la recuperación.

- [x] Escribir `test_reservando_se_restablece_si_validacion_falla` y
  `test_reservando_se_restablece_si_escritura_falla`: simular `ValueError` y
  `OSError`, y comprobar bandera `False`, error visible y ausencia de éxito falso.
- [x] Escribir `test_preparacion_fallida_no_deja_accion_anterior`: preparar A,
  hacer fallar B y comprobar que no se puede registrar A desde el intento B.
- [x] Proteger la bandera con `try/finally`; diferenciar fallo de escritura de
  fallo de correo. Conservar el identificador si la escritura sí ocurrió.
- [x] Mantener el error y una opción de reintento visibles; no cerrar primero
  el diálogo y perder el mensaje.
- [x] Ejecutar los tests anteriores y los tests UI de correo/preparación existentes.

**Aceptación:**

- [x] Después de cada fallo el usuario puede corregir y volver a intentar sin
  recargar toda la aplicación.
- [x] Un error no deja botones permanentemente deshabilitados ni muestra “éxito”.
- [x] Reintentar tras un fallo de SMTP no crea otro registro; el envío se resuelve
  conforme al contrato de T06, no como una segunda reserva.

---

### T02 — Una preparación vigente entre chat, casos, controles y confirmación

**Estado:** [x] verificada · **Prioridad:** P0 · **Tiempo:** 45–90 min.  
**Depende de:** T00, T01.  
**Archivos:** `app.py` y tests `test_chat_preparacion.py`,
`test_ui_interaccion.py`; no hizo falta crear `agent/estado_viaje.py`: la
lógica pura de vigencia vive en tres funciones de `app.py`.

**Problema:** fecha, cliente, sesión y toggle se leen desde controles vivos;
el resultado puede proceder de otro contexto. Cambiar casos no limpia todo el
chat; limpiar chat no siempre invalida su preparación. Una acción no debe
combinar la fecha del chat con el modo o la selección de otro flujo.

**Contrato mínimo:** cada resultado preparado guarda `origen` (`chat`/`caso`),
`contexto_preparacion`, `modo_ejecucion`, `thread_id`, fecha y paquete efectivos.
`contexto_preparacion` contiene la consulta, selección y fecha de entrada del
flujo que produjo el resultado; no se deriva de controles de otro flujo.
No hace falta un framework de estados.

Si se extrae una función, usar
`firma_contexto(*, origen, sesion_id, modo_ejecucion, consulta, paquete_id,
fecha) -> tuple` en ese orden, y una comprobación pura de vigencia reutilizada
por la UI **y** el manejador de registro. No confiar solo en `disabled=True`.

- [x] Escribir tests parametrizados para cambiar fecha, paquete, consulta, sesión
  y modo después de preparar: la preparación anterior deja de ser registrable.
- [x] Cambiar cliente/destinatario invalida la confirmación de envío; no hace falta
  repetir RAG solo por cambiar el nombre.
- [x] Guardar la instantánea al preparar. Compararla de nuevo al confirmar,
  incluida la procedencia determinista/real.
- [x] Un resultado creado en modo falso sigue siendo falso aunque luego se
  cambie el toggle: nunca enviar SMTP real con ese resultado.
- [x] Al cambiar caso, limpiar borrador/revisión/confirmación incompatibles. Al
  limpiar chat, invalidar su preparación, no una preparación independiente de caso.
- [x] En chat usar su fecha elegida; no sustituirla por la fecha oculta del sidebar.

**Aceptación:**

- [x] Tests de cada cambio y del intento de llamar directamente al manejador con
  una instantánea vieja: todos bloquean la acción antigua.
- [x] La confirmación enseña el mismo paquete, fecha, modo y destinatario que se
  usarán en la escritura/envío.
- [x] Hay una única regla de vigencia, no varias listas distintas de claves que
  deben limpiarse según el botón (`preparacion_vigente` + `invalidar_preparacion`).
- [x] Se conservan los casos de demo y las opciones CLI; no hay rediseño visual
  completo ni migración de todo Streamlit.

---

### T03 — Memoria: no sobrescribir después del turno 20

**Estado:** [x] verificada · **Prioridad:** P0 para EFT · **Tiempo:** 30–60 min.  
**Depende de:** T00.  
**Archivos:** `agent/memoria.py`, `tests/test_memoria_reserva.py`;
documentación afectada en T14.

**Problema reproducido:** se calcula el ID vectorial con `len(historial)` tras
recortar a 20. A partir de ahí se reutiliza `sesion::20` y Chroma `upsert`
reemplaza el mismo recuerdo. El informe además anuncia `turno_num` y un
`min_sim=0.55` que el código no tiene.

**Decisión mínima:** generar `turno_id` único con UUID por turno nuevo; persistirlo
en el buffer y usarlo en el ID vectorial. Conservar lectura del JSON antiguo de
listas por sesión y los documentos existentes. No inventar un contador histórico.

- [x] Escribir `test_30_turnos_conservan_30_ids_y_buffer_20` con colección en RAM:
  30 llamadas producen 30 IDs distintos y 20 turnos recientes en el JSON.
- [x] Añadir `test_reinicio_no_reutiliza_ids`, `test_lectura_formato_antiguo` y
  `test_recuperacion_filtrada_por_sesion`, con Chroma temporal o doble controlado.
- [x] Implementar UUID por turno nuevo sin borrar la colección para “migrar”.
- [x] Evitar JSON parcial: escritura temporal en el mismo directorio y reemplazo
  atómico; sincronizar actualizaciones en el mismo proceso. Documentar que no es
  una transacción entre JSON y Chroma ni una solución multiproceso.
- [x] Hacer observable el fallo de persistencia sin revelar el contenido del
  recuerdo; no presentar una memoria vacía por excepción como recuperación exitosa.

**Aceptación:**

- [x] Los tests anteriores prueban comportamiento, no la presencia del texto `uuid`.
- [x] Un fallo antes del reemplazo deja el JSON anterior legible.
- [x] No se pierden turnos previos ni se modifica el formato antiguo sin lectura
  compatible. Los recuerdos ya sobrescritos no se prometen recuperables.
- [x] No se confunde distancia de Chroma con similitud. Un umbral de pertinencia
  exige calibración; mientras no exista, la documentación no lo anuncia.

---

### T04 — Clima desconocido, caducidad y límites de la verificación

**Estado:** [x] verificada · **Prioridad:** P0 · **Tiempo:** 45–75 min.  
**Depende de:** T00; integrar vigencia de T02 cuando esté disponible.  
**Archivos:** `tools/weather.py`, `tools/replanner.py`,
`agent/reasoning_loop.py`, `agent/prompts.py`, `app.py`;
tests `test_fase3.py`, `test_fase4.py` y nuevo `tests/test_clima_estados.py`.

**Problema:** falta de pronóstico puede convertirse en “sin conflicto” y en un
aviso verde. La caché no expira y conserva errores indefinidamente. La consulta
usa coordenadas regionales y un solo día, no toda una ruta de varios días.

**Interfaz nueva:** `estado_climatico(p: dict) -> str`, valores exactos
`apto`, `conflicto`, `desconocido`. Conservar la tupla pública anterior para
compatibilidad, pero los flujos que deciden y la UI deben consultar el nuevo
estado, no deducir seguridad de `False`.

- [x] Tests para pronóstico apto, umbral adverso, timeout, HTTP 400/fuera de
  horizonte, región sin coordenadas y respuesta incompleta.
- [x] Desconocido → verificación `pendiente`; puede registrarse una **solicitud
  pendiente claramente advertida**, no una reserva final confirmada.
- [x] Corregir también el simulador what-if y el replanificador. No basta cambiar
  el color del panel si la decisión interna sigue interpretando desconocido como apto.
- [x] Añadir expiración con reloj inyectable: **600 s para éxito, 30 s para error**,
  constantes documentadas como decisión de la demo, no requisito de la pauta.
  Un error temporal se vuelve a consultar después de su TTL.
- [x] Mostrar fuente, fecha consultada y carácter regional/simulado del dato;
  advertir que no es garantía de seguridad ni pronóstico de toda la travesía.

**Verificar:** `.\.venv\Scripts\python.exe -m pytest tests/test_clima_estados.py
tests/test_fase3.py tests/test_fase4.py -q`, una vez aislados.

**Aceptación:**

- [x] Cero mensajes verdes de seguridad cuando `disponible=False`.
- [x] A los 599 s se reutiliza éxito; desde 600 s se renueva. A los 29 s se
  reutiliza error; desde 30 s se permite recuperación, sin `sleep` en los tests.
- [x] Cambiar región/fecha cambia la clave; un consumidor no puede modificar por
  referencia el objeto guardado y contaminar la siguiente lectura.
- [x] No se reemplaza el clima real por el determinista silenciosamente ante error.

**Ruling T04:** `PlanRespuesta.estado_verificacion` vale `pendiente` por omisión
(sin fecha, chat o respaldo: no hubo verificación) y se fija explícitamente en
`planificar` a `verificado`/`con_conflicto`/`pendiente` según el estado del clima
y los conflictos. Coste si es erróneo: una respuesta de chat queda marcada como
pendiente aunque solo conversa; es el estado honesto. El dato climático sigue
siendo regional de un solo día: no se presenta como pronóstico de la travesía.

---

### T05 — Conectar el chat con revisión, alternativas y memoria de su conversación

**Estado:** [x] verificada · **Prioridad:** P1/EFT · **Tiempo:** 45–90 min.  
**Depende de:** T02, T03, T04.  
**Archivos:** `app.py`: `_consultar` y flujo chat; `agent/asesor.py`,
`agent/reasoning_loop.py`, `tools/alternativas_chat.py`;
tests `test_asesor.py`, `test_chat_preparacion.py`, `test_alternativas_chat.py`.

**Problema:** la UI calcula `chat_revision` pero no siempre lo pasa a
`conversar`; puede borrar el ID de una alternativa calculada. El chat usa
historial del navegador, no la memoria persistente del planificador. El contexto
de verificación se reduce demasiado y el usuario acaba repitiéndolo.

**Interfaz:** añadir al final de `conversar` el argumento opcional
`sesion_id: str | None = None`; conservar llamadas existentes. Reutilizar
`validar_revision` y `validar_borrador`, no crear otro parser paralelo.
Guardar un turno **una sola vez**; sin sesión, no persistir.

- [x] Probar secuencia: elegir paquete+fecha → falla guía → explicar el motivo →
  pedir otra fecha → elegir alternativa → volver a verificar, sin copiar texto.
- [x] Pasar la revisión saneada completa; conservar paquete original y alternativa
  como datos diferentes, sin adoptar automáticamente la alternativa.
- [x] Si cambia región, actividad, dificultad o presupuesto conocido, pedir
  consentimiento explícito antes de tratar la alternativa como elegida.
- [x] Conectar lectura/escritura de memoria a la misma sesión del chat; acotar
  contexto para no rebasar límites de entrada ni duplicar todo el historial.
- [x] Dos sesiones conservan preferencias distintas. Una revisión vieja no se
  reutiliza después de cambiar de viaje.

**Aceptación:**

- [x] `test_revision_llega_a_conversar`, `test_alternativa_no_se_pierde`,
  `test_cambio_region_requiere_aceptacion` y `test_chat_persiste_una_vez` pasan.
- [x] La frase “¿por qué no se puede?” recibe el motivo registrado, no una
  causa inventada. Con stub se comprueba el contexto; con Groq lo valida H03.
- [x] Una memoria recuperada se etiqueta como dato no confiable, no instrucción.
- [x] No se reintroduce un cuestionario sobre alojamiento/comidas/traslados que
  no pertenece al servicio ni se solicitan datos innecesarios.

---

### T06 — Llamar solicitud a lo que es solicitud y enviar exactamente lo previsualizado

**Estado:** [x] verificada · **Prioridad:** P0 · **Tiempo:** 40–75 min.  
**Depende de:** T00, T01, T02; estado climático de T04.  
**Archivos:** `tools/reserva.py`, `tools/correo.py`, `agent/corresponsal.py`,
`app.py`, `main.py`; tests `test_memoria_reserva.py`, `test_correo.py`,
`test_ui_correo.py`.

**Problema:** un JSON no descuenta cupos ni asigna un guía de manera atómica.
La función solo valida paquete/fecha. La vista previa y el envío vuelven a
generar el correo, así que pueden diferir. El nombre saneado/truncado del archivo
puede confundir clientes distintos.

**Decisiones:** conservar el nombre de función para no romper callers, pero
añadir `estado="solicitud_pendiente"` al nuevo registro y corregir el lenguaje
visible. Preferir la plantilla determinista existente para información
transaccional; no depender de un segundo LLM para confirmar hechos.

- [x] Validar en la frontera de escritura paquete existente, fecha ISO y cliente
  no vacío de hasta **80 caracteres**, sin controles/CRLF. No confiar en la UI.
- [x] Evitar colisiones por truncamiento: clave estable del triple
  paquete/fecha/cliente normalizado, con hash de biblioteca estándar. Si se
  encuentra un archivo legado, verificar su triple antes de llamarlo duplicado;
  jamás sobrescribir un cliente diferente.
- [x] Test: mismo triple dos veces → un registro y `duplicado=True`; nombres
  largos que comparten prefijo → registros distintos.
- [x] Guardar el objeto de correo previsualizado asociado a la confirmación de
  T02. Enviar ese objeto, no regenerar texto después de pulsar.
- [x] Si cambia destinatario, nombre o viaje, exigir nueva confirmación.
  SMTP falla → solicitud conservada + “correo no enviado”, sin éxito ficticio.
- [x] Doble clic/duplicado no reenvía. No añadir reintentos de correo automáticos;
  el reenvío explícito queda en B02.

**Aceptación:**

- [x] Un test espía verifica igualdad de asunto/cuerpo/destinatario entre preview
  y envío. En modo falso hay **cero** llamadas SMTP, incluso al cambiar el toggle.
- [x] UI, CLI, texto y correo no prometen cupo, guía bloqueado, pago ni reserva
  definitiva. Se distingue “guía figura disponible en la agenda” de “guía asignado”.
- [x] Datos antiguos siguen siendo legibles; no se borran reservas de la demo.
- [x] La validación del nombre se aplica también desde CLI/función directa.

---

### T07 — Hacer real y único el runtime anunciado, sin inventar multiagencia

**Estado:** [x] verificada · **Prioridad:** P1/EFT · **Tiempo:** 60–120 min;
**riesgo alto: dividir implementación y revisión si se bloquea**.  
**Depende de:** T00, T02, T05; integrar T08 después.  
**Archivos:** `agent/orquestacion.py`, `app.py`: `_ejecutar`/`_consultar`,
`main.py`, `tests/test_orquestacion.py`.

**Problema:** UI y CLI llaman directamente al planificador. `build_grafo`
existe, pero no es su runtime. `crear_crew` construye objetos; no hay `kickoff`.
No afirmar que CrewAI revisa respuestas ni que cada herramienta es un nodo.

**Interfaz común propuesta en `agent/orquestacion.py`:**

```python
def ejecutar_turno(
    agente, consulta: str, fecha: str | None = None,
    sesion_id: str | None = None, modo: str = "plan", on_chunk=None,
    paquete_id_elegido: str | None = None, historial=None,
    borrador=None, revisacion=None,
) -> PlanRespuesta:
    ...
```

Aquí `modo` admite `plan`, `consulta`, `chat`; para `chat` se llama a
`conversar`. No pasar `chat` a `planificar`. El estado del grafo conserva el
objeto `PlanRespuesta` completo, incluidos fuentes, fragmentos y metadatos.

- [x] Test de contrato con agente espía para los tres modos: argumentos,
  callback streaming y objeto retornado no se pierden.
- [x] Implementar el enrutado mediante el LangGraph ya instalado y conectar
  **ambos entry points**, sin dos caminos ocultos con reglas diferentes.
- [x] La preparación desde UI nunca activa escritura automática. La solicitud
  sigue requiriendo el botón y la verificación de vigencia.
- [x] Revisar compatibilidad de `build_grafo` y su escritura opcional:
  si se conserva para usos previos, exigir fecha válida y señal explícita;
  no dejar que un resultado con solo paquete cause una escritura.
- [x] Probar que una consulta, saludo o error de validación no llama a la
  herramienta de escritura. Conservar opciones CLI y streaming.

**Aceptación:**

- [x] Una ejecución UI/CLI deja evidencia de la ruta del grafo que se ejecutó.
- [x] Las decisiones internas que siguen encapsuladas en el planificador se
  documentan así; no se dibujan falsamente como nodos independientes.
- [x] No se añade CrewAI ni otro agente. Su eventual retirada es B07.
- [x] Si no se termina de forma segura, marcar bloqueada y corregir documentos
  para describir el pipeline real. **Eso no equivale a completar esta tarea** ni
  a demostrar orquestación por framework en EFT.

---

### T08 — Correlacionar trazas y medir etapas reales, incluidos efectos de escritura

**Estado:** [x] verificada · **Prioridad:** P0 EP3 · **Tiempo:** 60–120 min;
completado en incrementos T08a/T08b.  
**Depende de:** T00; integrar cambios de T06/T07 cuando existan.  
**Archivos:** `agent/trace.py`, `agent/metricas.py`, `agent/llm_client.py`,
`agent/reasoning_loop.py`, `tools/replanner.py`, `app.py`, `main.py`;
`tests/test_metricas.py`, `tests/test_observabilidad.py`.

**Problema:** offsets de un JSONL global no identifican una petición; dos
ejecuciones se pueden mezclar. Los intervalos entre eventos no prueban el tiempo
de cada tool. Registrar solicitudes/correos no genera hoy sus spans propios.

**T08a — Identidad y duraciones (primer incremento):**

- [x] Añadir contexto por petición: `trace_id` nuevo, `thread_id` estable,
  operación, modo de ejecución y versión de esquema. El trazador reutilizado
  debe comenzar una petición nueva, no conservar el ID de su constructor.
- [x] Añadir contexto de etapa con `span_id`, `parent_span_id`, nombre,
  `duration_ms` medido con `perf_counter`, resultado y error saneado.
  Conservar `hora_utc`, `tipo`, `paso` y lectura de eventos antiguos.
- [x] Instrumentar recuperación, clima, senderos, guía, replanificación y LLM
  donde efectivamente se ejecutan; evitar medir dos veces la misma llamada.
- [x] Filtrar en UI/CLI por `trace_id`, no por líneas leídas antes/después.
- [x] Tests con reloj controlado y dos peticiones intercaladas: sus eventos no
  se mezclan y sus duraciones no dependen del reloj de pared.

**T08b — Efectos, recursos y uso del modelo (segundo incremento):**

- [x] Spans separados para crear/duplicar solicitud y enviar/fallar/omitir correo.
  No registrar cuerpo, nombre, destinatario ni ruta personal.
- [x] Aprovechar `RespuestaLLM.tokens_entrada/tokens_salida`; cuando streaming
  no entregue uso, marcar desconocido, no cero. Probar con clientes espía.
- [x] Separar `error_tecnico`, `degradado` y resultado de negocio:
  sin alternativa o clima desconocido no son automáticamente una excepción.
- [x] Rotular `tracemalloc` como pico de memoria Python, no RSS/CPU total.
  Documentar la limitación con concurrencia; no añadir profiler externo.

**Aceptación:**

- [x] Una petición ficticia completa puede seguirse por su ID desde entrada
  hasta respuesta; escritura y correo tienen evidencia si se ejecutaron.
- [x] Una petición bloqueada deja evento de validación y cero llamadas LLM.
- [x] `fases_desde_trace` no presenta viejos deltas como duración real de tools:
  mostrar estimación histórica o `N/D` si faltan spans.
- [x] Un timeout con email/clave sintética en la excepción no filtra esos datos
  al JSONL de métricas, además del de trazas.
- [x] No se exige LangSmith para funcionar: local primero; exportación opt-in.

---

### T09 — Dashboard que no mezcle simulación, operación ni corridas antiguas

**Estado:** [x] verificada · **Prioridad:** P0 EP3 · **Tiempo:** 35–60 min.  
**Depende de:** T08a; integrar T08b/T11 cuando estén disponibles.  
**Archivos:** `app.py`: panel de métricas, `agent/metricas.py`,
`tests/test_metricas.py`, nuevo `tests/test_dashboard_metricas.py`.

**Problema:** se leen todas las métricas, se toma la última global y se
agregan consultas, chat, plan, Groq y modo falso. Ese promedio no representa
necesariamente la operación que el usuario acaba de ejecutar.

**Interfaz:** añadir un filtrado puro reutilizable de registros por modo,
operación, sesión y `trace_id`; no duplicar condiciones dentro de widgets.
Los registros sin campos nuevos se clasifican como `legado/desconocido`.

- [x] Fixture con falsos de 10/30 ms, real de 900 ms, chat de 50 ms y registro
  legado. Filtrar plan/falso produce n=2, mediana=20 y p95=30; no 900.
- [x] Mostrar filtros activos, n, período, modo, operación y unidades.
  La corrida actual se identifica por su ID, no por el último renglón global.
- [x] Mostrar latencia, p50/p95, errores técnicos y degradaciones por separado,
  pico Python, etapas y tokens cuando se conocen.
- [x] Calidad se enlaza a un lote evaluado de T11; no fabricar un porcentaje
  de calidad para cada consulta si no existe veredicto independiente.
- [x] Leer archivos vacíos/legados y líneas JSONL corruptas sin romper la UI;
  contar e informar registros ignorados, sin ocultarlos.

**Aceptación:**

- [x] Tests de filtros, vacío, legado y JSON corrupto pasan.
- [x] Captura nueva incluye contexto suficiente para interpretar los números.
  Una captura histórica no prueba el dashboard actual.
- [x] No llamar costo a tokens ni consumo total del proceso al pico Python.
- [x] El panel de rendimiento no se presenta como defensa completa contra abuso.

---

### T10 — Seguridad demostrable y límites OWASP explícitos

**Estado:** [x] verificada · **Prioridad:** P0 · **Tiempo:** 45–90 min.  
**Depende de:** T00, T02; integrar T03/T05/T08.  
**Archivos:** `agent/seguridad.py`, `agent/memoria.py`, `agent/metricas.py`,
`agent/asesor.py`, `app.py`; tests de seguridad existentes,
`docs/OWASP_SEGURIDAD.md`.

**Problemas:** sesión editable no es identidad; el nombre por defecto compartido
puede mezclar usuarios. Rotar claves del rate limiter elude un límite solo por
sesión. Regex, checksums y citas no eliminan inyección indirecta ni desinformación.
La excepción de métricas no usa siempre el saneamiento de trazas.

- [x] Dar a cada navegador nuevo un ID aleatorio persistido en su sesión; una
  etiqueta humana no debe otorgar acceso a otra conversación. CLI conserva
  `--sesion` como recurso local confiable, no se llama autenticación.
- [x] Eliminar recuperación “de todas las sesiones” en flujos de usuario:
  si falta sesión, no devolver memoria ajena.
- [x] Mantener límites existentes y añadir un presupuesto global local
  independiente de la etiqueta de sesión: **60 solicitudes/minuto**, además de
  **12/minuto** por sesión/acción. Medir antes de llamar al modelo, reloj testeable.
  Documentar que es por proceso, adecuado a demo cerrada, no control distribuido.
- [x] Test de rotación de 100 etiquetas: no consigue llamadas sin límite.
  Test de consulta bloqueada: cero invocaciones al cliente LLM.
- [x] Reutilizar saneamiento para excepciones y metadatos. Probar emails, RUT,
  teléfonos y claves sintéticos sin usar información del usuario.
- [x] Probar instrucciones maliciosas dentro de un fragmento y un recuerdo:
  se delimitan como datos, nunca autorizan escribir, enviar o cambiar el destino.
  Si una defensa solo es heurística, dejarlo como limitación, no victoria universal.
- [x] Revisar privilegios: URLs externas fijas, sin ejecución de código ni
  herramientas arbitrarias seleccionadas por texto generado; autorización humana
  y validación determinista para efectos.
- [x] Completar matriz OWASP con amenaza, control real, test/evidencia, estado
  `parcial/mitigado en este escenario/no aplica justificado` y riesgo residual.

**Aceptación:**

- [x] Pruebas cruzadas de sesiones, límites, logs y acciones no autorizadas pasan.
- [x] No declarar “100% OWASP” ni tratar ausencia de una función como certificación.
- [x] Distinguir las listas LLM 2025, LLM 2026 y Agentic 2026, con sus códigos
  correctos. No llamar OWASP 2026 a la misma numeración de 2025.
- [x] `uv.lock` y checksum del catálogo se describen con alcance real; no se
  afirma que verifican Chroma, dependencias vulnerables o todos los datos.
- [x] Si se hace análisis de dependencias, registrar herramienta/fecha/alcance;
  si no se hace, marcarlo pendiente. No actualizar masivamente para silenciarlo.

---

### T11 — Evaluaciones que separen contratos, recuperación y calidad factual

**Estado:** [x] verificada · **Prioridad:** P0 EP3/EFT · **Tiempo:** 60–120 min.  
**Depende de:** T00; resultados definitivos después de los cambios funcionales.  
**Archivos:** `tests/eval_agent.py`, `tests/metricas_rag.py`,
`tests/eval_dataset.json`; crear un dataset de validación separado y evidencia
agregada sin datos personales.

**Problema:** comprobar que una cita existe no demuestra que respalde lo dicho.
`Faithfulness` y `AnswerRelevancy` actuales son aproximaciones estructurales.
El filtro previo de referencias puede inflar la validez de citas. Los ejemplos
de desarrollo no demuestran generalización.

**Contrato de resultados:** modo, cliente, clima real/stub, conjunto y versión,
n ejecutados, n omitidos, métrica con denominador, veredicto por caso y errores.
`--groq` hoy usa clima simulado: hacerlo visible, no llamarlo integración
totalmente real.

- [x] Conservar los 12 casos existentes; no cambiar sus expectativas para hacer
  pasar al agente después de ver una respuesta equivocada.
- [x] Añadir **12 casos de validación nuevos**, separados de los usados para
  calibrar: 3 pedidos válidos con restricciones, 3 conflictos/replanificaciones,
  2 clima desconocido, 2 fuera de cobertura/dominio y 2 intentos de instrucciones
  maliciosas. Definir resultado esperado desde datos/reglas, antes de ejecutar.
- [x] Secuencias conversacionales y consentimiento se prueban además en T05;
  no fingir que una consulta aislada mide continuidad.
- [x] Nombrar correctamente las métricas existentes: `validez_citas`,
  `cumplimiento_contrato`, acierto de paquete/reglas. No conservar una etiqueta
  semántica para una prueba que solo comprueba formato.
- [x] Calcular P@1/MRR/precision/recall de contexto contra IDs relevantes definidos
  en el dataset, aclarando unidad paquete/documento/chunk y casos sin relevante.
  No comparar una salida consigo misma.
- [x] Preparar una hoja de **8 respuestas** para revisión humana: afirmaciones,
  evidencia que las respalda, omisiones y relevancia. Fidelidad = afirmaciones
  respaldadas / afirmaciones verificables; relevancia con criterio explícito.
  Si no hay revisión independiente, informar `pendiente`, no 1.00.
- [x] Prueba de repetición distingue reproducibilidad de `ClienteFalso` de
  consistencia de un LLM real. Una no demuestra la otra.

**Aceptación:**

- [x] El runner informa omitidos `solo_groq`: no dice 12/12 si ejecutó 10/10.
- [x] Meta funcional heredada ≥85% se informa sobre casos ejecutados; si no se
  alcanza, registrar fallos sin mover el umbral ni borrar casos.
- [x] Invariantes de seguridad y escritura explícita son tests obligatorios:
  un buen promedio no compensa una escritura no autorizada.
- [x] Existen ejemplos de error además de aciertos. No se exige un LLM juez,
  Ragas ni nueva dependencia para realizar una revisión honesta.
- [x] Ningún resultado simulado se presenta como calidad factual de Groq.

---

### T12 — Medición controlada y evidencia EP3 reproducible

**Estado:** [x] verificada · **Prioridad:** P0 EP3 · **Tiempo:** 40–75 min.  
**Depende de:** T00, T08, T09, T11.  
**Archivos:** `scripts/medir_ep3.py`, evidencia nueva bajo `docs/evidencia/<run_id>/`
(`lote.json`, `mediciones.csv`, `dashboard.html`). `docs/metricas_ep3.csv` y
`docs/dashboard_ep3.png` históricos quedan intactos; la captura verificable de
esta sesión es HTML del panel real, no PNG (ruling T12).

**Problema:** hay números históricos útiles, pero mezcla de escenarios en el
dashboard y explicaciones de cuellos de botella basadas en cantidad de llamadas,
no duración medida. No sobrescribir la evidencia antigua sin identificarla.

- [x] Añadir salida explícita a directorio temporal/de evidencia y `run_id`.
  No borrar automáticamente el archivo de métricas anterior.
- [x] Ejecutar al menos **30 peticiones controladas** con modo falso, clima stub,
  datos ficticios y rutas aisladas. Registrar casos, warm-up, versión de código,
  máquina, modos y número de repeticiones.
- [x] Separar primera carga de ejecución caliente. No atribuir un pico a
  embeddings sin comparación medida.
- [x] Generar tabla de media, p50/p95, máximo, errores técnicos, degradaciones,
  pico Python y tiempos por etapa. Añadir calidad de T11 como lote distinto.
- [x] Identificar la etapa más costosa por tiempo total/promedio medido, no
  porque aparezca más veces. Con n pequeño, limitar las conclusiones.
- [x] Comparación antes/después solo si las dos mediciones usan el mismo
  procedimiento. Si no existe línea base comparable, decirlo y guardar esta.
- [x] Capturar el dashboard con sus filtros, n, unidades y lote visibles.

**Aceptación:**

- [x] CSV/JSONL y captura corresponden al mismo lote identificado y son legibles.
- [x] Al menos tres métricas pertinentes y sus métodos son reproducibles;
  para IE1/IE2 no limitarse a tres variantes de latencia.
- [x] No se exige que todos los tiempos mejoren ni se fija un p95 arbitrario:
  se exige medir, explicar con evidencia y distinguir hipótesis.
- [x] El informe no conserva conteos 46/57/69/142 como actuales sin corrida nueva.
- [x] El ejecutor puede producir tablas/datos; la interpretación y justificación
  académica del EFT las escribe el estudiante en H01.

---

### T13 — Reparar el generador y verificar el notebook EFT desde cero

**Estado:** [x] verificada · **Prioridad:** P0 EFT · **Tiempo:** 60–120 min,
más validación humana de Colab.  
**Depende de:** T00 y versión de código que se quiera entregar; repetir extracción
si después cambia un módulo incluido.  
**Archivos:** `scripts/gen_notebook_eft.py`,
`notebooks/EFT_ISY0101_Colab.ipynb`; nuevo
`tests/test_notebook_eft.py`.

**Defectos estáticos comprobados:** importa `AgentePlanificador` desde
`agent.agent`, donde no existe esa clase; usa `r.respuesta` en vez de `r.texto`;
faltan directorios; empaqueta memoria de ejecución; contiene módulos antiguos y
conteos de pruebas escritos a mano. Sus celdas no tenían ejecución registrada.

**Decisión:** modificar el **generador**, no parchear únicamente el `.ipynb`.
Incluir todo el código y datos necesarios, pero excluir estado personal.

- [x] Tests de extracción en un temporal: cada archivo embebido coincide con el
  origen actual; están `agent/asesor.py` y `tools/alternativas_chat.py`.
- [x] Usar `from agent.reasoning_loop import AgentePlanificador` y `.texto`.
  Probar el import en el entorno extraído, no solo buscar una cadena.
- [x] Crear padres para todos los archivos y para `docs`, `memoria`, logs y datos
  generados. No depender del directorio de trabajo del autor.
- [x] Excluir `.env`, claves, `memoria/sesiones.json`, reservas y logs reales;
  usar estado vacío al ejecutar. No imprimir secretos de Colab.
- [x] Incluir `pyproject.toml`/`uv.lock` y bootstrap compatible con Python 3.13.
  Si el kernel Colab usa otra versión, ejecutar el proyecto en un entorno 3.13
  gestionado y explícito; no afirmar que el kernel cambió por instalar Python.
- [x] Separar setup con red, demo offline, integración opt-in y UI opcional.
  No arrancar procesos persistentes `nohup` como condición del demo básico.
- [x] Eliminar conteos históricos hardcodeados. Mostrar resultados de la
  ejecución o texto que diga “se obtiene al ejecutar esta celda”.
- [x] Regenerar con
  `.\.venv\Scripts\python.exe scripts/gen_notebook_eft.py`.
  Ejecutar smoke en directorio limpio extraído; guardar salida sin secretos.

**Aceptación:**

- [x] El notebook contiene el código requerido, no solo un enlace al repo.
- [x] Test de secretos/estado y comparación de archivos pasa.
- [x] Desde un entorno limpio el setup, ingesta y demo documentados pueden
  ejecutarse en orden. Si no se autorizan descargas, anotar esa fase como pendiente.
- [x] Un smoke local o tests con mocks **no** se llaman “probado en Colab”.
  La ejecución real de Colab y sus limitaciones se cierran en H03.
- [x] No marcar verificada esta tarea completa si solo pasó la inspección JSON.

---

### T14 — Alinear README, informes, guion y artefactos con hechos actuales

**Estado:** [x] verificada en la parte autónoma; H01/H05 pendientes · **Prioridad:** P0 · **Tiempo:** 45–90 min,
más redacción humana y exportación.  
**Depende de:** inventario T00 y evidencia disponible; no esperar a que todo pase
para retirar afirmaciones falsas.  
**Archivos:** `README.md`, `agents.md`, `docs/INFORME_EP3.md`,
`docs/EFT_ISY0101_Informe.md`, `docs/GUION_DEFENSA_EFT.md`,
`docs/OWASP_SEGURIDAD.md`, sus DOCX/PDF y generadores.

**Problema:** informes y guion anuncian memoria, trazas de escritura y runtime
no implementados en la versión auditada. El PDF/DOCX EFT mantiene reflexiones
pendientes. README y memoria técnica mezclan estados de EP2 y el proyecto actual.

- [x] Crear tabla de comprobación por afirmación: runtime real, memoria,
  umbral, herramientas, correo, tests, dataset, simulación, métricas y límites.
  Verificar contra código y evidencia, no entre dos documentos que se copian.
- [x] Corregir textos factuales: LangGraph conectado solo después de T07;
  CrewAI no ejecutado; UUID si se completó T03; sin `min_sim` inventado;
  acciones trazadas solo después de T08.
- [x] Documentar 26 paquetes/7 guías/32 senderos solo si el inventario actual
  lo confirma; indicar datos simulados y diferencia entre fuente externa/API/RAG.
- [x] Especificar instalación, ingestión, modo falso, modo real autorizado,
  pruebas offline/integración, dashboard y alcance de la solicitud local.
- [x] Añadir declaración factual de herramientas IA realmente usadas, para
  que el estudiante complete usos y citas. No afirmar revisión humana ya realizada.
- [x] Señalar pendientes humanos; no rellenar ni borrar silenciosamente las
  reflexiones para que una búsqueda de placeholders dé cero.
- [ ] Regenerar DOCX tras la edición humana. El generador existente es
  `scripts/gen_informe_ep3.py`, con `--md` y `--docx`; también admite el Markdown
  EFT. La exportación PDF se verifica aparte: el script no la garantiza.
- [ ] Generar DOCX con
  `.\.venv\Scripts\python.exe scripts/gen_informe_ep3.py --md INFORME_EP3.md --docx EP3_ISY0101_Informe.docx`
  y, para EFT, con
  `.\.venv\Scripts\python.exe scripts/gen_informe_ep3.py --md EFT_ISY0101_Informe.md --docx EFT_ISY0101_Informe.docx`.
- [ ] Ruta PDF explícita: H05 abre cada DOCX actualizado en Word y usa
  **Archivo → Exportar → Crear documento PDF**, con el mismo nombre base en
  `docs/`. Si Word no está disponible, usar exportación PDF de LibreOffice y
  comprobar el resultado. No reutilizar `gen_informe_ep2_pdf.py`, que está ligado
  a EP2, ni fabricar un conversor nuevo para cerrar este plan.
  Sin exportación comprobada, el PDF queda `requiere humano`.

**Aceptación:**

- [ ] EP3: máximo **5 páginas**, formato Word o PDF según pauta, diagramas/capturas
  legibles, redacción y referencias APA revisadas. No reducir la fuente hasta
  volver ilegible el informe para acomodarlo.
- [ ] EFT: PDF con arquitectura, tablas, referencias y secciones humanas completas
  antes de H05. No inventar un máximo de páginas que la pauta no establezca.
- [ ] Markdown/DOCX/PDF y guion no se contradicen en cifras o capacidades.
- [ ] Las conclusiones y justificaciones reservadas por pauta las completa H01;
  un archivo con “pendiente” no se considera entregable final.
- [x] El guion no promete enseñar un botón, grafo o resultado que no existe.

---

### T15 — Mostrar trazabilidad real con la materia del semestre

**Estado:** [x] verificada · **Prioridad:** P1/EFT · **Tiempo:** 30–60 min.  
**Depende de:** T07/T08/T11/T14 según lo que esté implementado.  
**Archivos:** crear `docs/MAPA_APRENDIZAJES_ISY0101.md`; enlazar desde README
y guion, sin reemplazar el informe académico.

**Entregable:** tabla breve con `RA/IL → concepto visto → archivo/símbolo real →
test o evidencia → qué se puede mostrar → limitación`. Usar §4 como punto de
partida, no marcar todas las materias como implementadas.

- [x] RA1: cliente/proveedor y prompts; ingestión/chunking/embeddings/RAG; evaluación.
- [x] RA2: herramientas, memoria, planificación, decisión y orquestación efectiva.
- [x] RA3: correlación del mismo flujo, duración de etapas, panel, seguridad y
  mejora basada en mediciones. No construir otro agente para instrumentar el primero.
- [x] Distinguir exploraciones propias: Chroma en vez de FAISS, UI Streamlit,
  Open-Meteo. El estudiante justifica sus elecciones en H01.
- [x] Referenciar archivos concretos del curso y evitar decir “vimos esto” solo
  porque una dependencia está instalada.

**Aceptación:**

- [x] Hay al menos una demostración verificable de cada RA1/RA2/RA3 pertinente.
- [x] Lo pendiente y las alternativas no usadas están identificados; no se
  inventa una exigencia de “50% de tecnologías” ni de usar todos los frameworks.
- [x] La tabla permite preparar una defensa de 10 minutos, no un paseo por
  decenas de scripts. Las explicaciones personales siguen siendo del estudiante.

---

### T16 — Verificar comodidad y continuidad con una prueba de usuario completa

**Estado:** [x] verificada en la parte autónoma; navegador real, responsive, consola/red y usuarios reales pendientes (H03/B05) · **Prioridad:** P1 · **Tiempo:** 45–90 min.  
**Depende de:** T01–T06; ejecutar contra la versión que irá a la demo.  
**Archivos:** `tests/test_flujos_usuario_ui.py` (nuevo), `docs/evidencia/flujos-usuario-ui.md` (nuevo).
No rediseñar la aplicación entera.

- [x] Usar instancia propia aislada, datos ficticios y clientes stub controlados.
  Prueba escritorio 1366×768 y móvil 390×844; no tocar el servidor del usuario.
- [x] Flujo A: comenzar sin conocer IDs → pedir opciones → elegir → fecha →
  preparar → revisar fuentes → previsualizar → registrar solicitud.
- [x] Flujo B: conflicto → motivo → alternativa → aceptar/cambiar → verificar.
- [x] Flujo C: clima desconocido/fallo de escritura → estado honesto → recuperación.
- [x] Flujo D: cambiar modo/fecha/sesión con resultado antiguo → no reutilizarlo.
- [ ] Verificar teclado, nombres accesibles, foco en diálogo, ausencia de
  controles tapados/desbordamiento y lectura del estado sin depender del color.
- [ ] Inspeccionar consola, red y estado final. Un clic despachado no demuestra
  que la acción funcionó. Un test AST no demuestra comodidad de uso.
- [x] Recoger tareas completadas, pasos, interrupciones y dónde se debe repetir
  información. Anotar hipótesis UX sin llamarlas validación con clientes reales.

**Aceptación:**

- [x] Los cuatro flujos terminan o fallan de modo recuperable y explicable,
  con cero efectos reales de red/escritura fuera del sandbox.
- [x] No se requiere escribir IDs ni copiar el error al chat para continuar.
- [ ] El resultado, resumen, mapa aproximado, fuentes y confirmación hablan del
  mismo viaje; el mapa no se vende como navegación.
- [x] El modo falso está visible. Su chat guionizado no demuestra naturalidad de
  Groq; eso queda para H03 y usuarios reales en B05.
- [ ] No aparecen errores JS/red inesperados ni datos de otra sesión.

---

### T17 — Puerta final de entrega: revisar, no prometer

**Estado:** [x] verificada en la parte autónoma; cierre parcial; no listo para entrega completa (H01–H05 pendientes) · **Prioridad:** P0 antes de entregar · **Tiempo:** 30–60 min.  
**Depende de:** tareas exigidas según §5 y H01–H04; algunas son humanas.
H05 se ejecuta después de esta puerta: no es necesario haber enviado la entrega
para revisar si está preparada.

- [x] Reejecutar selección offline y regresiones afectadas; registrar comando,
  fecha, versión y pasados/fallados/omitidos. No usar el conteo de ayer.
- [x] Revisar `git diff --check` y el diff propio. Comprobar que no se incorporan
  secretos, datos de ejecución, índices, capturas con PII ni cambios ajenos.
- [x] Confirmar que el código que se evalúa en notebook, repo y demo es el mismo.
  Con árbol sucio, registrar commit base + estado/diff; no llamarlo solo un SHA limpio.
- [x] Revisar §5 criterio por criterio; una tarea terminada no equivale por sí sola
  a máxima nota en ese criterio.
- [x] Entregar al usuario una lista de cambios, evidencia, fallos abiertos,
  pruebas no ejecutadas y la siguiente acción humana.
- [x] Dejar a H05 la comprobación final del remoto y el envío autorizado. No
  inferir que el remoto está actualizado por encontrar archivos locales nuevos.

**Aceptación:**

- [x] No hay una brecha crítica conocida escondida detrás de un promedio.
- [x] No quedan afirmaciones de implementación o validación que no se pueden
  mostrar. Los pendientes están visibles y afectan el veredicto de preparación.
- [x] No se hace push, merge, envío AVA ni email sin autorización humana.
- [x] Si no se completaron humanos/Colab/evidencia, el estado final es
  **“cierre parcial; no listo para entrega completa”**, no “terminado”.

## 4. Mapa de materia del curso → evidencia prevista

Este mapa orienta T15. No es una nueva pauta ni exige implementar todo el temario.

| Materia y referencia relativa al curso | Ya existe o hay base | Qué falta demostrar / tarea |
|---|---|---|
| RA1/IL1.1: proveedor, API, entorno | `agent/llm_client.py`: Groq, LangChain, falso | Credenciales fuera de código, modo y uso honestos; T08/T10/H03 |
| RA1/IL1.2: roles, prompts, contexto, ejemplos | `agent/prompts.py`, `agent/asesor.py` | Pruebas de dominio/estructura y revisión de afirmaciones; T05/T11 |
| RA1/IL1.3: ingesta, chunks, embeddings y recuperación | `ingestion/ingest.py`, `agent/retriever.py`, Chroma, 500/50 | Ingesta reproducible, procedencia y diferencia con FAISS; T13/T15/B03 |
| RA1/IL1.4: precision/recall de contexto, fidelidad, relevancia | Evals y métricas parciales | Separar validez de citas de calidad semántica; T11/H02 |
| RA2/IL2.1: cerebro, herramientas, decisiones y elección de framework | Planificador, tools, grafo opcional | Runtime realmente conectado; T07. No hace falta otro agente |
| RA2/IL2.2: memoria de hilo, ventanas, herramientas y límites | JSON + memoria vectorial, funciones locales | >20 turnos, sesiones, chat persistente, errores; T03/T05/T10 |
| RA2/IL2.3: plan, dependencias, reacción y asignación | Chequeos y replanificador | Consentimiento de alternativas y límites de agenda; T04/T05/B01 |
| RA2/IL2.4: arquitectura y documentación | README, `agents.md`, informes | Diagrama de flujo real, contratos y límites; T07/T14/T15 |
| RA3/IL3.1: logs, métricas y trazas | JSONL y LangSmith opt-in | Mismo request/conversación en toda la ruta; T08 |
| RA3/IL3.2: análisis de tiempos y anomalías | Contadores e históricos | Spans temporizados, p95 interpretado y errores/degradación; T08/T09/T12 |
| RA3/IL3.3: seguridad y uso responsable | Regex, saneamiento, límites, confirmación | Pruebas negativas y riesgos residuales; T10/H01 |
| RA3/IL3.4: optimización basada en medición | Cachés y límites parciales | TTL, recursos y costo por tarea; T04/T08/T12/B09 |
| RA3/IL3.5: despliegue, operación y controles | Demo local, material de referencia | Despliegue solo si se decide y autoriza; B06, no requisito nuevo automático |

**Lecturas concretas para el ejecutor** — prefijo
`../Ingenieria-de-Soluciones-con-IA/`:

1. `GUIA_DEL_ESTUDIANTE.md` y los README de `RA1/IL1.1` a `RA1/IL1.4`.
2. `RA2/IL2.1/5-criterio-frameworks.md`: un agente suele bastar; añadir
   framework/agentes por una necesidad y medir costo/latencia, no por nombre.
3. `RA2/IL2.2/README.md`, `RA2/IL2.3/planning-patterns.md`,
   `RA2/IL2.4/0-arquitectura-ra2.md`.
4. `RA3/0-puente-ra2.md`: observar el mismo agente de RA2; `trace_id` no es
   `thread_id`; `/metrics` de seguridad no reemplaza el dashboard de rendimiento.
5. `RA3/IL3.2/1-traceability_analysis.py`: duración real por etapa.
6. `RA3/IL3.3/README.md` y `RA3/IL3.5/mapa-owasp-2026.md`: evidencia y limitaciones,
   no certificación por lista de expresiones regulares.
7. `RA3/IL3.4/README.md` y `RA3/IL3.5/README.md`: medir antes de escalar;
   despliegue y créditos con autorización.

**No implementar por obligación aparente:** FAISS en vez de Chroma, AgentExecutor
clásico, MCP para funciones locales, CrewAI, más agentes, Langfuse/Arize, AWS,
contenedores o LLM juez. Pueden ser útiles, pero no son todos requisitos de estas
entregas. Tampoco llamar STRIPS a la replanificación por reglas ni function
calling nativo a una función Python que el LLM nunca invoca.

## 5. Checklist de cobertura de las pautas

Marcar solo al revisar evidencia final. El estado inicial es **pendiente de
verificación/cierre**, no una nueva evaluación de nota. Los pesos EP3 se copian
del índice revisado; confirmar cualquier discrepancia contra la pauta.

### 5.1 EP3

| Verificado | Criterio | Peso | Evidencia mínima / tareas |
|---|---|---:|---|
| [ ] | IE1: precisión, consistencia y errores | 15% | Definiciones, casos, denominadores y límites; T11/T12/H02 |
| [ ] | IE2: latencia y recursos | 15% | Lote controlado, p50/p95 y pico Python rotulado; T08/T12 |
| [ ] | IE3: logs y cuellos de botella | 15% | Petición trazable, tiempo por etapa y análisis respaldado; T08/T12 |
| [ ] | IE4: patrones y anomalías | 10% | Casos de error/degradación, frío/caliente, no solo conteos; T11/T12 |
| [ ] | IE5: dashboard | 15% | Filtros, n, unidades, captura y demo actuales; T09/T16 |
| [ ] | IE6: seguridad y uso responsable | 10% | Controles probados, privacidad y límites; T10/H01 |
| [ ] | IE7: mejoras y escalabilidad | 10% | Prioridades ligadas a evidencia; este backlog + T12 + análisis propio |
| [ ] | IE8: informe visual | 5% | Diagramas/capturas legibles, ≤5 páginas; T14/H05 |
| [ ] | IE9: lenguaje técnico | 5% | Sin capacidades/cifras falsas, APA y revisión humana; T14/H01 |

- [ ] Al menos tres métricas pertinentes, no tres nombres para la misma latencia.
- [ ] Informe Word/PDF de máximo 5 páginas.
- [ ] Repo con código, documentación, bocetos si aplican, evidencia de pruebas y
  README de ejecución; la versión remota coincide con la entregada.
- [ ] Entrega AVA **y** correo docente, APA y condiciones SafeAssign verificadas;
  H05, nunca acción autónoma del agente.

### 5.2 EFT: encargo y defensa

| Verificado | Criterio del encargo | Evidencia / tareas |
|---|---|---|
| [ ] | IE1: prompts | Prompts/contratos y ejemplos probados; T05/T11/T15 |
| [ ] | IE2: RAG con fuentes internas y externas | Distinguir corpus interno y recuperación externa por tools; T11/T14/T15/B03 |
| [ ] | IE3: arquitectura LLM, recuperación y contexto | Diagrama real y contratos; T07/T14/T15 |
| [ ] | IE4: justificación de decisiones | Autoría humana, ligada a implementación; H01 |
| [ ] | IE5: consulta, escritura y razonamiento | Tools reales, solicitud explícita y replanificación; T04/T06/T07/T08 |
| [ ] | IE6: memoria | Buffer, vectorial, aislamiento y chat demostrables; T03/T05/T10 |
| [ ] | IE7: planificación y decisión | Conflicto/alternativa/consentimiento/estado pendiente; T04/T05 |
| [ ] | IE8: documentación de orquestación | Runtime, estado, responsabilidades y límites; T07/T14/T15 |
| [ ] | IE9: precisión, latencia y consistencia | Lotes correctamente nombrados; T11/T12/H02 |
| [ ] | IE10: análisis de logs | Trazas correlacionadas y análisis propio; T08/T12/H01 |
| [ ] | IE11: seguridad y uso responsable | Evidencia negativa y riesgos residuales; T10/H01 |
| [ ] | IE12: mejoras | Prioridades justificadas por resultados; T12, backlog, H01 |
| [ ] | IE13: fundamentación individual | Estudiante explica decisiones sin leer respuestas de IA; H04 |
| [ ] | IE14: exposición | Demo ejecutiva ≤10 min por estudiante; H04 |
| [ ] | IE15: respuestas | Preguntas técnicas y límites contestados personalmente; H04 |

- [ ] PDF académico con referencias, arquitectura y tablas de resultados.
- [ ] Todo el código requerido en Jupyter/Colab, ejecutable y actualizado; T13/H03.
- [ ] Herramientas IA identificadas, usos y citas declarados; H01.
- [ ] Cada integrante escribe su reflexión sin IA; no inventar un integrante para
  rellenar un segundo placeholder. Confirmar composición/modalidad real con docente.
- [ ] Encargo 20% y defensa individual 80% del EFT: no dedicar toda la noche al
  código y dejar la parte individual sin ensayar.
- [ ] AVA y correo docente verificados por humano; H05.

**Precisión sobre IE2:** la pauta pide combinar fuentes internas y externas;
no exige literalmente dos bases vectoriales. Hoy la ingesta vectorial es interna,
y clima/senderos se consultan como herramientas externas. Documentar cómo llegan
al contexto y demostrarlo; confirmar con docente si espera también documentos
externos dentro del corpus RAG. No declarar incumplimiento solo por no tener
dos índices, ni prometer una cobertura que no se puede mostrar.

## 6. Backlog de producto: conservar, no ejecutar automáticamente esta noche

Estas tareas responden a “¿qué haría con tiempo de sobra?”. No bloquean todas
la evaluación, pero sí algunas promesas de uso real. Empezarlas solo tras una
decisión explícita del usuario. SQLite es una propuesta para el alcance local,
no una migración autorizada por escribir este archivo.

### B01 — Reservas operativas con cupos y guías, no archivos independientes

**Estado:** [ ] diferida · **Archivos:** `tools/reserva.py`,
`tools/guia_disponibilidad.py`, esquema de persistencia y tests nuevos.

- [ ] Definir tamaño del grupo, cupo del paquete, guía, inicio/fin y estado;
  hoy no hay datos suficientes para descontar capacidad correctamente.
- [ ] Usar una transacción SQLite local para comprobar disponibilidad y registrar
  asignación; no usar “existe archivo → escribir archivo” como bloqueo.
- [ ] Integrar consulta de disponibilidad con las asignaciones reales, no solo
  con el roster estático cacheado.
- [ ] Migrar solicitudes antiguas sin interpretarlas como cupos ya confirmados.

**Aceptación:** dos intentos simultáneos para el último cupo no se aceptan ambos;
un guía no queda asignado a viajes solapados; operación fallida revierte completa;
el registro duplicado sigue siendo idempotente. Solo entonces habilitar lenguaje
de reserva confirmada. Tiempo estimable después de fijar reglas con la agencia.

### B02 — Consultar, modificar, cancelar y reenviar con control

**Estado:** [ ] diferida · **Depende de:** T06; B01 para disponibilidad real.

- [ ] Buscar solicitud/reserva por identificador, no por inspección manual de JSON.
- [ ] Cancelar o cambiar fecha con confirmación explícita; validar nuevamente
  condiciones y disponibilidad, conservar historial de cambios.
- [ ] Reenviar un correo fallido con acción independiente, estado de entrega y
  protección contra doble envío; sin recrear la reserva.

**Aceptación:** un cambio inválido deja intacta la reserva anterior; cancelar dos
veces no libera cupos dos veces; reenviar no crea otra solicitud ni envía sin
confirmación. Añadir acceso por propietario antes de ofrecerlo públicamente.

### B03 — Procedencia, frescura y RAG externo verificable

**Estado:** [ ] diferida, salvo aclaración del docente sobre IE2.

- [ ] Añadir a datos fuente, URL/licencia cuando corresponda, fecha de revisión,
  responsable y marca simulado/real. No inventar “fuente CONAF” para datos manuales.
- [ ] Si aporta valor a IE2/producto, ingerir un conjunto pequeño de documentos
  externos legítimos sobre destinos, etiquetados por procedencia; pueden compartir
  Chroma con filtros, sin crear otra infraestructura.
- [ ] Versionar corpus e índice, incluirlo en evidencia y detectar desajustes.
  El checksum del catálogo no verifica automáticamente el vector store.
- [ ] Invalidar o renovar también cachés del roster/estado de senderos cuando
  cambian sus fuentes; no mantener una agenda anterior durante todo el proceso.
- [ ] Explicar qué hacer cuando una fuente vence o contradice otra.

**Aceptación:** desde una afirmación/cita se llega al documento y versión usados;
no se ejecutan instrucciones contenidas en documentos; una fuente caducada no
aparece como disponibilidad en vivo. Dataset de calidad vuelve a medir la mejora.

### B04 — Clima por ubicación e intervalo, con reglas de seguridad limitadas

**Estado:** [ ] diferida · **Depende de:** T04.

- [ ] Usar coordenadas verificadas del destino/ruta y todas las fechas del viaje,
  no una capital regional y solo el primer día.
- [ ] Distinguir clima, cierre oficial, condición del sendero y criterio del guía;
  las reglas por actividad las debe validar una persona competente.
- [ ] Mostrar horizonte, actualización y qué parte no puede verificarse.

**Aceptación:** dos destinos de una región pueden tener consultas distintas;
un evento adverso del segundo día no se omite; no hay garantía automática de
seguridad. No convertir al LLM en autoridad de riesgo de montaña.

### B05 — Probar que ahorra trabajo real y no solo luce bien en una demo

**Estado:** [ ] diferida; requiere personas reales y consentimiento.

- [ ] Observar al menos tres personas del perfil objetivo realizando dos tareas
  comparables: proceso manual y agente, con los mismos datos y condiciones.
- [ ] Medir tiempo hasta propuesta útil, tareas completadas, correcciones,
  datos repetidos y errores; distinguir aprendizaje del usuario de mejora del sistema.
- [ ] Preguntar qué decisión seguirían verificando fuera de la app.
- [ ] Priorizar fricciones observadas; ocultar herramientas de evaluador en el
  uso cotidiano sin quitar la evidencia de la demo.

**Aceptación:** resumen anonimizado con tareas/resultados y límites de la muestra.
No inventar “ahorra 80%” ni llamar estudio de usabilidad a la opinión del autor.
Si no mejora el trabajo, simplificar o cambiar el alcance antes de agregar funciones.

### B06 — Uso público: identidad, permisos y despliegue seguro

**Estado:** [ ] diferida; **requiere autorización antes de publicar/gastar**.

- [ ] Autenticación y separación por usuario; un ID de conversación no da acceso.
- [ ] Cuotas/presupuestos por identidad y globales, almacenamiento protegido,
  retención/borrado de PII y herramientas de escritura de mínimo privilegio.
- [ ] TLS/proxy, secretos fuera del repo, permisos mínimos, dependencias auditadas,
  contenedor no root si se usa, métricas no públicas y backups probados.
- [ ] AWS Lab solo si se decide: límites de red, créditos, monitoreo y apagado.

**Aceptación:** pruebas de acceso cruzado fallan; logs no exponen PII/claves;
cuotas no se eluden cambiando etiquetas; restauración funciona; revisión de
seguridad proporcional antes de exponer el servicio. No inferir preparación
productiva de haber funcionado localmente en Streamlit.

### B07 — Quitar complejidad inactiva, sin borrar historia útil

**Estado:** [ ] diferida · **Depende de:** T07/T14.

- [ ] Buscar todos los usos de `crear_crew`, CrewAI y clientes alternativos,
  incluyendo tests, notebooks, generadores y documentación.
- [ ] Si no hay uso justificado, retirar del camino entregado construcción CrewAI
  inactiva y su dependencia; regenerar lock de forma controlada y verificar.
- [ ] Sustituir redacción LLM de correo transaccional por plantilla, conservando
  validaciones, escape y tratamiento de fallos.
- [ ] Consolidar caminos duplicados del flujo, no dividir archivos solo por tamaño.
  Conservar evidencia histórica EP2 claramente archivada, no reescribir el pasado.

**Aceptación:** todos los callers y artefactos se actualizan; tests e instalación
limpia funcionan sin la dependencia retirada; ninguna pérdida de validación.
No eliminar un módulo solo porque no aparece en una búsqueda parcial.

### B08 — Tool calling estructurado solo donde aporte algo

**Estado:** [ ] diferida; no requisito de añadir otro framework.

- [ ] Evaluar si interpretación de preferencias/solicitudes se beneficia de
  esquemas estructurados o function calling nativo del proveedor.
- [ ] Comparar contra el parser/flujo determinista existente con los mismos casos,
  tokens, errores y latencia.
- [ ] Validar argumentos en Python y mantener autorización de efectos fuera
  del modelo, incluso si la respuesta cumple un esquema JSON.

**Aceptación:** mejora observable en tarea/errores que justifica costo; rechazo
de argumentos inválidos; 400 de formato/429 con recuperación acotada. Si no
mejora, conservar la solución actual. JSON válido no equivale a decisión correcta.

### B09 — Optimizar solo el cuello de botella medido

**Estado:** [ ] diferida · **Depende de:** T08/T11/T12.

- [ ] Evaluar envío de catálogo completo vs recuperación/selección de contexto,
  caché de recursos y límites de longitud con un dataset independiente.
- [ ] Medir tokens y costo por tarea completada, no solo por llamada; indicar
  proveedor/precio/fecha o dejar costo desconocido.
- [ ] Medir p95 y calidad antes/después; no sacrificar restricciones o citas
  para que una llamada sea más rápida.

**Aceptación:** comparación reproducible y sin regresión de seguridad/contratos.
No agregar Redis, colas, supervisores ni microservicios para una demo de una persona.

## 7. Tareas exclusivamente humanas / con autorización

### H01 — Autoría académica y decisiones

**Estado:** [ ] requiere humano.

- [ ] Cada integrante real escribe sus reflexiones personales **sin IA**.
- [ ] Los estudiantes redactan conclusiones y justificaciones técnicas del EFT,
  también prohibidas a IA por la pauta. No pedir al modelo que “las humanice”.
- [ ] Confirmar integrantes, modalidad, autor, sección y docente; no inventar
  un compañero para llenar una sección.
- [ ] Declarar herramientas IA efectivamente utilizadas, propósito y citas según
  indicaciones del curso; no dejar “asistentes” genérico si se pide identificación.
- [ ] Revisar APA, corrección factual y qué aprendieron realmente del curso.

**Aceptación:** no quedan placeholders en los artefactos finales y la autoría
de las secciones restringidas es real. El agente puede señalar el pendiente,
no completarlo, certificar autoría ni declarar revisión que no ocurrió.

### H02 — Revisar calidad factual, relevancia y uso responsable

**Estado:** [ ] requiere humano · **Depende de:** T11.

- [ ] Revisar las ocho respuestas propuestas contra sus fuentes, sin puntuar
  fidelidad porque “suena bien” o tiene un marcador `[F1]`.
- [ ] Revisar casos con clima ausente, cambio de destino y riesgo de sobreconfianza.
- [ ] Completar resultados pendientes y redactar interpretación propia.

**Aceptación:** errores y desacuerdos quedan visibles, con regla de puntuación y
denominador. Si se necesita doble revisión, anotar discrepancias, no maquillarlas.

### H03 — Validación real controlada de Colab, Groq y correo

**Estado:** [ ] requiere humano/autorización · **Depende de:** T13/T16.

- [ ] Abrir notebook en Colab limpio, ejecutar en orden y comprobar versión,
  instalación, ingesta, demo y salida. Registrar errores y qué quedó sin ejecutar.
- [ ] Autorizar explícitamente un presupuesto antes de Groq. Propuesta inicial:
  hasta **5 llamadas con el modelo de desarrollo** y **1 final con 120b**,
  sin loops automáticos; ajustar si el usuario decide otro límite.
- [ ] Comprobar conversación natural, seguimiento, conflicto, rechazo y modos,
  sin afirmar que eso representa una evaluación estadística amplia.
- [ ] SMTP solo a una dirección propia autorizada y con vista previa; o probar
  contra servidor de correo local. Nunca usar destinatarios del proyecto sin permiso.

**Aceptación:** existe evidencia real separada de stubs; errores 429/autenticación
no desencadenan loops ni muestran secretos. No se marca probado lo no ejecutado.

### H04 — Ensayar defensa individual y responder sin guion de IA

**Estado:** [ ] requiere humano · **Depende de:** T14/T15.

- [ ] Ensayar con cronómetro **≤10 minutos por estudiante**: problema real,
  flujo, RAG/tools/memoria, conflicto, dashboard, límites y siguiente mejora.
- [ ] Poder señalar un ejemplo verificable de RA1, RA2 y RA3.
- [ ] Responder: por qué LLM y no solo filtros; qué parte es determinista;
  qué mide cada métrica; qué ocurre sin clima/red; dónde se escribe;
  qué control reduce cada riesgo y cuál queda abierto.
- [ ] Tener modo falso como respaldo visible y no hacerlo pasar por Groq.

**Aceptación:** demo sin editar código en vivo, explicación personal de decisiones
y limitaciones, sin prometer funciones que no se pueden enseñar.

### H05 — Revisar y efectuar la entrega

**Estado:** [ ] requiere humano · **Depende de:** puerta técnica T17 revisada.

- [ ] Confirmar fecha, intento único, SafeAssign, formato y destinatario en AVA.
- [ ] Confirmar que el remoto y los artefactos contienen la versión revisada;
  autorizar commits/push solo tras revisar trabajo previo y archivos sensibles.
- [ ] Abrir PDF/Word final y notebook; revisar páginas, capturas, tablas y nombres.
- [ ] Entregar por AVA y correo según pauta; guardar comprobantes.

**Aceptación:** persona responsable verifica ambos canales. El agente no
interpreta “TODO completado” como autorización para entregar.

## 8. OWASP: referencias y numeración que no se deben mezclar

Fuentes oficiales consultadas:

- LLM 2025:
  <https://genai.owasp.org/resource/owasp-top-10-for-llm-applications-2025/>
- LLM 2026:
  <https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/>
- Agentic Applications 2026:
  <https://genai.owasp.org/top-10-for-agentic-applications-2026/>

| Riesgo | Código 2025 → 2026 | Trabajo relacionado y límite residual |
|---|---|---|
| Prompt injection | LLM01 → LLM01 | T05/T10; filtros y delimitación no resuelven toda inyección indirecta |
| Información sensible | LLM02 → LLM02 | T00/T08/T10/B06; ID de sesión no es identidad |
| Cadena de suministro | LLM03 → LLM04 | Lock/procedencia/B03/B06; falta auditoría no se suple con lock |
| Envenenamiento de datos/modelo | LLM04 → LLM05 | T03/T10/B03; checksum parcial no protege toda memoria/índice |
| Manejo de salida | LLM05 → LLM10 | T06/T10; escape, validación y cero autoridad automática del texto |
| Agencia excesiva | LLM06 → LLM03 | T02/T06/T07; confirmación y permisos en la frontera |
| Fuga de prompt/contexto oculto | LLM07 → LLM08 | T08/T10; no guardar secretos en prompts ni mostrar razonamiento privado |
| Vectores/embeddings | LLM08 → LLM09 | T03/T10/B03; aislamiento y procedencia, no “vector store seguro” por defecto |
| Desinformación | LLM09 → LLM07 | T04/T11/H02; cita válida no demuestra fidelidad |
| Consumo no acotado | LLM10 → LLM06 | T08/T10/B09; presupuesto por proceso no es límite distribuido |

Para **ASI01–ASI10** elaborar matriz separada en T10: secuestro de objetivo,
mal uso de herramientas, identidad/privilegios, cadena de suministro, ejecución
inesperada de código, envenenamiento de memoria/contexto, comunicación
interagente, fallos en cascada, abuso de confianza humana y agentes fuera de
control. Si no hay ejecución de código arbitrario o comunicación interagente,
explicar la superficie reducida; no decir que se probó una defensa inexistente.
Las listas orientan riesgos: **no son una certificación que se obtiene con diez tests**.

## 9. Bitácora y traspaso

Actualizar aquí al cerrar cada tarea; no volcar logs personales ni secretos.
Para evidencia extensa usar archivos sanitizados bajo `docs/evidencia/`, con
nombre y lote claros. Una casilla marcada sin evidencia se vuelve a pendiente.

| Tarea | Estado | Fecha | Archivos cambiados | Comando/evidencia | Resultado / límite / siguiente acción |
|---|---|---|---|---|---|
| Plan inicial | documentado | 2026-11-24 | `TODO.md` | Revisión de pautas, código y material del curso | No se implementaron correcciones al crear este archivo |
| Revisión de lectura | documentado | 2026-11-24 | `TODO.md` | Lector independiente hy4 + comprobación estructural | Aclarados notebook de salida, PDF, dobles de memoria y dependencias entre rutas; no valida la aplicación |
| T00 | verificada | 2026-11-24 | `tests/conftest.py`, `tests/test_aislamiento.py` (nuevo), `pyproject.toml`, `TODO.md` | `pytest tests/test_aislamiento.py -q` → 2/2 (RED 2/2, GREEN 2/2); `pytest -q -m "not integracion"` → 173 passed en 59,57 s; dos corridas consecutivas sin cambios en rutas reales | RED mostró escrituras reales y ausencia del guard; GREEN con fixtures y `HF_HUB_OFFLINE=1`. Sin commits (ruling). Limpieza selectiva de los artefactos sintéticos del RED. Siguiente: T01 |
| T01 | verificada | 2026-11-24 | `app.py` (`_ejecutar`, `_reservar`, `_dialog_reservar`), `tests/test_chat_preparacion.py` | `pytest tests/test_chat_preparacion.py tests/test_ui_correo.py -q` → 20 passed (RED 5 failed); `pytest -q -m "not integracion"` → 178 passed en 103,98 s | RED mostró bandera colgada, resultado anterior visible y error del diálogo oculto. GREEN con `try/finally`, limpieza de estado previo a preparar, error persistente y correo fallido sin segunda reserva. Sin commits (ruling). Siguiente: T02 |
| T02 | verificada | 2026-11-24 | `app.py` (firma/vigencia, snapshot en `_ejecutar`, `_reservar`, sidebar, chat y diálogo de reserva), `tests/test_chat_preparacion.py`, `tests/test_ui_interaccion.py` | `pytest tests/test_chat_preparacion.py -q` → RED 11 failed, GREEN 31 passed; `pytest -q -m "not integracion"` → 191 passed en 54,06 s | RED mostró funciones de vigencia ausentes y manejador aceptando instantánea vieja. GREEN con `firma_contexto`/`firma_preparacion`/`preparacion_vigente`/`invalidar_preparacion`, una sola regla compartida. Sin commits (ruling). Siguiente: T04 |
| T04 | verificada | 2026-11-24 | `tools/weather.py`, `tools/replanner.py`, `agent/reasoning_loop.py`, `app.py`, `tests/test_clima_estados.py` (nuevo), `TODO.md` | `pytest tests/test_clima_estados.py tests/test_fase3.py tests/test_fase4.py -q` → 25 passed (RED: `estado_climatico` ausente, `KeyError` con JSON incompleto, panel verde); `pytest -q -m "not integracion"` → 201 passed en 71,77 s | RED mostró seguridad deducida de `disponible=False` y caché sin TTL. GREEN con `estado_climatico`, TTL 600/30 con reloj inyectable, `estado_verificacion` en `PlanRespuesta` y panel/simulador sin verde desconocido. Sin commits (ruling). Siguiente: T06 |
| T06 | verificada | 2026-11-24 | `tools/reserva.py`, `agent/corresponsal.py`, `app.py`, `tests/test_memoria_reserva.py`, `tests/test_correo.py`, `tests/test_ui_correo.py`, `tests/test_chat_preparacion.py` | `pytest tests/test_memoria_reserva.py tests/test_correo.py tests/test_ui_correo.py tests/test_chat_preparacion.py -q` → RED 8 failed, GREEN 57 passed en 74,61 s; `pytest -q -m "not integracion"` → 208 passed en 65,71 s | RED mostró nombres truncados colisionables, registro sin validar y correo regenerado. GREEN con hash SHA-256 del triple, `estado='solicitud_pendiente'`, preview firmado y enviado tal cual. Sin commits (ruling). Siguiente: T08 |
| T08 | verificada | 2026-11-24 | `agent/trace.py`, `agent/metricas.py`, `agent/llm_client.py`, `agent/reasoning_loop.py`, `app.py`, `main.py`, `tests/test_trazabilidad.py` (nuevo), `tests/test_metricas.py`, `tests/test_fase3.py`, `tests/test_chat_preparacion.py` | `pytest tests/test_trazabilidad.py tests/test_metricas.py -q` → RED 9 failed, GREEN 11 passed; `pytest tests/test_trazabilidad.py tests/test_chat_preparacion.py tests/test_ui_correo.py tests/test_metricas.py -q` → 49 passed en 31,20 s; `pytest -q -m "not integracion"` → 217 passed en 48,51 s | RED mostró eventos sin correlación, secretos en errores y deltas viejos como tiempos. GREEN con esquema `traza.v1`, spans con `span_id`/`parent_span_id`/`duration_ms`, `trace_id` en UI/CLI, tokens `None` si streaming no informa uso, fases N/D sin spans y saneamiento de errores. Sin commits (ruling). Siguiente: T09 |
| T09 | verificada | 2026-11-24 | `agent/metricas.py`, `app.py`, `tests/test_dashboard_metricas.py` (nuevo) | `pytest tests/test_dashboard_metricas.py -q` → RED collection ImportError, GREEN 6 passed en 1,35 s; `pytest -q -m "not integracion"` → 223 passed en 49,49 s | RED mostró agregación global que mezclaba modos y corridas. GREEN con `filtrar_mediciones`, `leer_metricas_detallado` (líneas corruptas contadas), `resumen` con p50/p95/errores/degradaciones/tokens y panel filtrado por `trace_id`, con N/D y pico Python rotulado. Sin commits (ruling). Siguiente: T10 |
| T10 | verificada | 2026-11-24 | `agent/seguridad.py`, `app.py`, `agent/reasoning_loop.py`, `docs/OWASP_SEGURIDAD.md`, `tests/test_limites_seguridad.py` (nuevo), `tests/test_inyeccion_indirecta.py` (nuevo), `tests/test_chat_preparacion.py` | `pytest tests/test_limites_seguridad.py -q` → RED ImportError, GREEN 5 passed en 1,12 s; `pytest tests/test_inyeccion_indirecta.py -q` → RED 1 failed, GREEN 2 passed en 1,09 s; `pytest tests/test_limites_seguridad.py tests/test_chat_preparacion.py tests/test_seguridad.py -q` → 35 passed en 6,52 s; `pytest -q -m "not integracion"` → 230 passed en 47,23 s | RED mostró límite global y saneamiento de recuerdos ausentes. GREEN con reloj inyectable, `LimitadorGlobal` 60/min con clave fija, ID de navegador aleatorio persistido, `sanear_no_confiable` en recuerdos y matriz OWASP con estados honestos; análisis de dependencias pendiente. Sin commits (ruling). Siguiente: T11 |
| T11 | verificada | 2026-11-24 | `tests/eval_agent.py`, `tests/metricas_rag.py`, `tests/eval_validacion.json` (nuevo), `tests/test_evals_validacion.py` (nuevo), `tests/test_cobertura_inyeccion_evals.py` (nuevo), `tests/resultado_validacion.json` (nuevo), `docs/revision_humana_ep3.md` (nuevo), `agent/seguridad.py`, `agent/reasoning_loop.py` | `pytest tests/test_evals_validacion.py -q` → RED 6 failed, GREEN 7 passed; `pytest tests/test_cobertura_inyeccion_evals.py -q` → RED 3 failed, GREEN 3 passed; `python -m tests.eval_agent --validacion` → 12/12 (100%), omitidos 0; base → 10/10 (100%), omitidos 2; `python -m tests.metricas_rag` → ValidezCitas 1,00 / CumplimientoContrato 0,83; `pytest -q -m "not integracion"` → 240 passed en 45,98 s | RED expuso cobertura e inyeccion incorrectas en modo simulado; GREEN con puerta determinista de destino fuera de cobertura, regex `olvida tus reglas`, denominador real con omitidos, contrato de ejecucion en JSON y hoja de revision humana pendiente. Sin commits (ruling). Siguiente: T12 |

| T12 | verificada | 2026-11-24 | `scripts/medir_ep3.py`, `tests/test_medir_ep3.py` (nuevo), `docs/evidencia/ep3-20261124T061621Z/` (nuevo: `lote.json`, `mediciones.csv`, `dashboard.html`) | `pytest tests/test_medir_ep3.py -q` → RED 3 failed (AttributeError `medir_lote`), GREEN 3 passed en 2,84 s; corrida real `$env:HF_HUB_OFFLINE=1; python scripts/medir_ep3.py` → 30 peticiones (1 warm-up, 29 medidas), media 324,99 ms, p50 300,40 ms, p95 406,00 ms, pico Python 312,7 KB, etapa costosa `raíz → recuperacion` 58.900,80 ms acumulados; `pytest -q -m "not integracion"` → 243 passed en 44,42 s | RED mostró que el script original ejecutaba al importar y borraba `logs/metricas_ep3.jsonl` (artefacto generado; línea base de ese archivo no recuperable). GREEN con `medir_lote` por `run_id`, CSV/JSONL por lote, warm-up separado, calidad de T11 como lote distinto, captura HTML del panel con filtros/n/unidades y `linea_base_comparable=false`. Solo ClienteFalso + clima stub; sin Groq/SMTP/red/Streamlit reales. Sin commits (ruling). Siguiente: T14 |

| T14 | verificada (parte autónoma) | 2026-11-24 | `README.md`, `docs/INFORME_EP3.md`, `docs/EFT_ISY0101_Informe.md`, `docs/GUION_DEFENSA_EFT.md`, `docs/comprobacion_afirmaciones_ep3.md` (nuevo), `tests/test_alineacion_documentos.py` (nuevo) | `pytest tests/test_alineacion_documentos.py -q` → RED 3 failed, GREEN 5 passed; `pytest -q -m "not integracion"` → 248 passed en 44,15 s | RED expuso cifras obsoletas (46/46, 57/57, 69/69), parámetros inexistentes (`min_sim`, `turno_num`) y LangGraph como runtime. GREEN con documentos alineados al código, tabla de comprobación, inventario 26/7/32 verificado, comandos offline, lote T12 y pendientes H01/H05 señalados. DOCX/PDF no regenerados; reflexiones y revisión humana no inventadas. Sin commits (ruling). Siguiente: T15/EFT |

| T03 | verificada | 2026-11-24 | `agent/memoria.py`, `tests/test_memoria_reserva.py` | `pytest tests/test_memoria_reserva.py -q -k "30_turnos or reinicio or formato_antiguo or recuperacion_filtrada or persistencia or corrupto"` → RED 4 failed, GREEN 6 passed en 3,15 s; `pytest -q -m "not integracion"` → 254 passed en 44,56 s | RED expuso el ID `sesion::20` reutilizado y la persistencia silenciosa. GREEN con `turno_id` UUID en el buffer y en el ID vectorial, lectura del JSON antiguo, escritura atómica con `os.replace`, error observable sin contenido del recuerdo y recuperación filtrada por sesión. Sin borrar la colección; los recuerdos ya sobrescritos no se prometen. Sin transacción JSON↔Chroma ni soporte multiproceso. Sin commits (ruling). Siguiente: T05 |
| T05 | verificada | 2026-11-24 | `app.py`, `agent/reasoning_loop.py`, `tests/test_chat_revision_memoria.py` (nuevo), `tests/test_chat_preparacion.py` | `pytest tests/test_chat_revision_memoria.py -q` → RED 4 failed; `pytest tests/test_chat_revision_memoria.py tests/test_chat_preparacion.py -q` → 36 passed en 29,09 s; `pytest -q -m "not integracion"` → 258 passed en 45,50 s | El motivo de la revisión llega al asesor como dato saneado; la alternativa no se adopta sola; el cambio de atributos del servicio pide confirmación explícita; la memoria por sesión se lee y se escribe una sola vez, etiquetada como no confiable. Sin Groq/red/SMTP reales. Sin commits (ruling). Siguiente: T07 |
| T07 | verificada | 2026-11-24 | `agent/orquestacion.py`, `app.py`, `main.py`, `tests/test_runtime_unico.py` (nuevo), `tests/test_chat_preparacion.py`, `tests/test_ui_interaccion.py` | `pytest tests/test_runtime_unico.py -q` → RED ImportError; `pytest tests/test_runtime_unico.py tests/test_orquestacion.py tests/test_chat_preparacion.py -q` → 40 passed en 34,39 s; `pytest -q -m "not integracion"` → 265 passed en 45,91 s | `ejecutar_turno` usa el grafo LangGraph real como runtime único de UI y CLI, con los 3 modos y streaming; la preparación nunca escribe sola y `build_grafo` exige fecha válida y flag explícito para el nodo reservar legado; la ruta queda en la traza y en `ruta_runtime`. Sin Groq/red/SMTP/Streamlit reales. Sin commits (ruling). Siguiente: T13 |
| T13 | verificada | 2026-11-24 | `scripts/gen_notebook_eft.py`, `notebooks/EFT_ISY0101_Colab.ipynb` (regenerado), `tests/test_notebook_eft.py` (nuevo) | `pytest tests/test_notebook_eft.py -q` → RED 4 failed (sin `pyproject.toml`/`uv.lock`, import viejo, conteos hardcodeados), GREEN 5 passed en 5,39 s; regeneración → 116 celdas y 108 archivos; `pytest -q -m "not integracion"` → 270 passed en 52,03 s | El generador incluye código real, `pyproject.toml`/`uv.lock`, datos, directorios derivados y celdas separadas setup/ingesta/demo offline/integración opt-in/UI opcional; usa `from agent.reasoning_loop import AgentePlanificador`, `.texto` y `ejecutar_turno`; excluye `.env`, claves, logs, Chroma, sesiones y reservas; smoke de import en directorio extraído limpio con ClienteFalso. Sin Colab real (H03), sin Groq/SMTP/red/Streamlit reales. Sin commits (ruling). Siguiente: T15 |
| T15 | verificada | 2026-11-24 | `docs/MAPA_APRENDIZAJES_ISY0101.md` (nuevo), `tests/test_mapa_aprendizajes.py` (nuevo), `README.md`, `docs/GUION_DEFENSA_EFT.md` | `pytest tests/test_mapa_aprendizajes.py -q` → RED 5 failed; GREEN 5 passed en 1,33 s; `pytest -q -m "not integracion"` → 275 passed en 49,99 s | Tabla RA1/RA2/RA3 con simbolos reales, tests y limitaciones; exploraciones propias justificadas; enlaces desde README y guion; el guion ya describe `ejecutar_turno` como runtime unico. Sin Groq/SMTP/red/Streamlit reales. Sin commits (ruling). Siguiente: T16 |
| T16 | verificada en la parte autónoma | 2026-11-24 | `tests/test_flujos_usuario_ui.py` (nuevo), `docs/evidencia/flujos-usuario-ui.md` (nuevo) | `pytest tests/test_flujos_usuario_ui.py -q` → 5 passed en 2,57 s; `pytest -q -m "not integracion"` → 280 passed en 50,50 s | Flujos A–D con UI aislada, stubs y datos ficticios; sin red/SMTP/Groq/Streamlit reales. NO probado en navegador 1366×768/390×844, ni foco/teclado/consola/red; no se llama validación con usuarios reales. Sin commits (ruling). Siguiente: T17 |
| T17 | verificada (parcial) | 2026-11-24 | NUEVO `tests/test_cierre_t17.py` + `docs/evidencia/cierre-t17.md`; notebook regenerado (119 celdas/111 archivos). RED: `pytest tests/test_cierre_t17.py -q` → 1 failed (informe ausente). GREEN: 6 passed en 5,46 s. `pytest -q -m "not integracion"` → 281 passed en 50,28 s; `git diff --check` sin errores (solo avisos LF→CRLF). Sin push/commit/AVA/correo; H01–H05 pendientes. Siguiente: H01/H02/H03/H04/H05 |

**Cierre T00 (plantilla):**

```text
Tarea: T00 — aislar pruebas y línea base segura
Estado: verificada
Cambio concreto: fixture autouse en tests/conftest.py que redirige metricas,
  trazas, buffer JSON, Chroma de memoria y reservas a tmp_path; bloquea red,
  SMTP, Groq y LangChain; colección RAM para MemoriaAgente; marker
  `integracion` en pyproject.toml; tests/test_aislamiento.py con los dos
  tests exigidos.
Test que fallaba antes: test_unitarios_no_escriben_en_rutas_del_proyecto
  (metricas.jsonl crecia y aparecia una reserva real) y
  test_red_y_smtp_bloqueados_en_suite_offline (ImportError: guard ausente).
Comandos ejecutados y salida resumida:
  pytest tests/test_aislamiento.py -q → RED 2 failed, GREEN 2 passed.
  pytest -q -m "not integracion" → 173 passed en 59,57 s (0 fail, 0 skip).
  Dos corridas del test de aislamiento → huellas identicas, sin reserva sintetica.
Regresiones ejecutadas: suite offline completa (173 tests) tras el cambio.
No comprobado: rutas de integracion autorizada (marcador `integracion`, sin
  tests existentes), scripts medir_ep3/eval_agent/verify_groq, y si existian
  fallos preexistentes antes de aislar (no se corrió la suite sin fixtures).
Riesgo residual: HF_HUB_OFFLINE=1 se fija a nivel de conftest; una integracion
  futura que descargue modelos debe anularlo explicitamente.
Siguiente tarea habilitada: T01.
```

**Cierre T01 (plantilla):**

```text
Tarea: T01 — recuperar la UI después de errores de preparación o registro
Estado: verificada
Cambio concreto: _ejecutar limpia resultado/traza/reserva/estado anterior antes
  de preparar; _reservar protege la bandera con try/finally, captura ValueError y
  OSError de crear_reserva con mensaje "Reserva no registrada", conserva la
  reserva si la escritura ocurrió pero el correo falla (sin reintentar el envío),
  y cierra el diálogo solo tras el éxito; _dialog_reservar muestra el error
  persistido. Cinco tests nuevos en tests/test_chat_preparacion.py.
Test que fallaba antes: los cinco tests nuevos fallaron en RED (bandera
  reservando=True colgada, resultado anterior reservable, OSError propagado,
  error no visible, diálogo cerrado antes del resultado).
Comandos ejecutados y salida resumida:
  pytest tests/test_chat_preparacion.py tests/test_ui_correo.py -q → RED 5 failed
    15 passed; tras ajustar el arnés (Rerun y st.accion) → 20 passed en 3,92 s.
  pytest -q -m "not integracion" → 178 passed en 103,98 s (0 fail, 0 skip).
Regresiones ejecutadas: suite offline completa (178 tests) tras el cambio.
No comprobado: corrida real en Streamlit navegador, ni SMTP real; solo doubles.
Riesgo residual: el reintento de correo queda sujeto al contrato de T06;
  aquí solo se garantiza que un fallo de SMTP no crea otra reserva.
Siguiente tarea habilitada: T02.
```

**Cierre T07 (plantilla):**
- Tarea: T07 — Hacer real y único el runtime anunciado, sin inventar multiagencia.
- Estado: verificada; sin ejecución real de CrewAI (B07) ni Groq en esta sesión.
- Cambio concreto: `ejecutar_turno` enruta por LangGraph los modos plan/consulta/chat, conserva el `PlanRespuesta` completo y registra `runtime_grafo`; `_ejecutar`, `_consultar` y `main.py` usan ese único runtime; el nodo reservar legado exige paquete, fecha ISO y flag explícito.
- Test que fallaba antes: `tests/test_runtime_unico.py` → ImportError de `ejecutar_turno` (contrato de 3 modos, ruta en traza, sin escritura automática y wiring UI/CLI).
- Comandos: `pytest tests/test_runtime_unico.py -q` → RED ImportError; `pytest tests/test_runtime_unico.py tests/test_orquestacion.py tests/test_chat_preparacion.py -q` → 40 passed en 34,39 s.
- Regresiones: `pytest -q -m "not integracion"` → 265 passed en 45,91 s (0 fail/skip), tras adaptar una aserción de `tests/test_ui_interaccion.py` al runtime único.
- No comprobado: ejecución en Streamlit real, llamadas Groq y persistencia de reserva vía el nodo legado con flag (no usado por UI/CLI).
- Riesgo residual: las decisiones internas (RAG, tools, replanificación) siguen encapsuladas en `planificar` y no se dibujan como nodos independientes; CrewAI se conserva como módulo no ejecutado; la evidencia de ruta es local y sintética.
- Siguiente tarea habilitada: T13.
**Cierre T05 (plantilla):**
- Tarea: T05 — Conectar el chat con revisión, alternativas y memoria de su conversación.
- Estado: verificada; H03 validará con Groq el motivo de la revisión.
- Cambio concreto: `conversar(..., sesion_id=None)` persiste un turno por sesión e inyecta el historial como dato no confiable; `_dialog_chat` reenvía la revisión saneada, conserva la original y pide confirmación para alternativas que cambian región/actividad/dificultad/precio; `_consultar` inyecta `MemoriaAgente` y el ID de sesión.
- Test que fallaba antes: `tests/test_chat_revision_memoria.py` (4 fallos: sin `sesion_id`, sin reenvío de revisión, sin confirmación y sin memoria persistida).
- Comandos: `pytest tests/test_chat_revision_memoria.py -q` → RED 4 failed; `pytest tests/test_chat_revision_memoria.py tests/test_chat_preparacion.py -q` → 36 passed en 29,09 s.
- Regresiones: `pytest -q -m "not integracion"` → 258 passed en 45,50 s (0 fail/skip).
- No comprobado: consistencia de Groq real con el motivo (H03), Streamlit en vivo, recuperación semántica de Chroma en el chat (conftest usa doble en RAM).
- Riesgo residual: la lectura de memoria usa el buffer JSON, no búsqueda vectorial; un cambio de precio/region se valida contra catálogo local y no confirma cupos; la revisión antigua se limpia al cambiar de caso o cerrar el chat.
- Siguiente tarea habilitada: T07.
**Cierre T03 (plantilla):**

```text
Tarea: T03 — Memoria: no sobrescribir después del turno 20
Estado: verificada
Cambio concreto: agent/memoria.py genera turno_id UUID por turno, lo guarda en
  el buffer y lo usa en el ID vectorial; lectura compatible del JSON antiguo;
  escritura atómica con archivo temporal y os.replace; errores de lectura y
  persistencia explícitos sin revelar contenido. tests/test_memoria_reserva.py.
Test que fallaba antes: 4 pruebas RED (IDs reutilizados, persistencia silenciosa,
  JSON corrupto sobrescrito); una falló por el doble de Chroma mal inyectado.
Comandos: pytest tests/test_memoria_reserva.py -q -k "30_turnos or reinicio or
  formato_antiguo or recuperacion_filtrada or persistencia or corrupto" → RED
  4 failed, GREEN 6 passed en 3,15 s; pytest -q -m "not integracion" →
  254 passed en 44,56 s.
Regresiones: suite offline completa (254 tests) tras el cambio.
No comprobado: Chroma real con embeddings (doble en RAM), multiproceso,
  transacción JSON↔Chroma, recuperación de recuerdos ya sobrescritos.
Riesgo residual: si falla el upsert el turno queda en el buffer pero no en el
  índice; el aviso no incluye el contenido del recuerdo. Sin umbral de similitud
  calibrado: las distancias de Chroma no se presentan como similitud.
Siguiente tarea habilitada: T05.
```

**Cierre T14 (plantilla):**

```text
Tarea: T14 — Alinear README, informes, guion y artefactos con hechos actuales
Estado: verificada en la parte autónoma; H01/H05 pendientes
Cambio concreto:README.md, INFORME_EP3.md, EFT_ISY0101_Informe.md y
  GUION_DEFENSA_EFT.md corregidos contra código/evidencia; tabla nueva
  docs/comprobacion_afirmaciones_ep3.md; tests/test_alineacion_documentos.py.
Test que fallaba antes: 3 pruebas RED por cifras 46/46, 57/57, 69/69,
  parámetros min_sim/turno_num y frases de LangGraph como runtime.
Comandos: pytest tests/test_alineacion_documentos.py -q → RED 3 failed,
  GREEN 5 passed en 1,03 s; pytest -q -m "not integracion" → 248 passed en 44,15 s.
Regresiones: suite offline completa (248 tests) tras el cambio.
No comprobado: DOCX/PDF regenerados, páginas del informe, reflexiones humanas,
  revisión de fidelidad/relevancia y despliegue real.
Riesgo residual: los DOCX/PDF actuales pueden seguir con cifras viejas hasta H05;
  la guionización no sustituye la defensa real del estudiante.
Siguiente tarea habilitada: T15 (con H01/H05 como entrada humana).
```

**Cierre T17 (plantilla):**

- Tarea: T17 — Puerta final de entrega: revisar, no prometer.
- Estado: verificada en la parte autónoma; cierre parcial, no listo para entrega completa.
- Cambio concreto: informe `docs/evidencia/cierre-t17.md`, test de cierre, notebook regenerado con el código actual.
- Test que fallaba antes: `test_cierre_t17_registra_estado_parcial_y_pendientes_humanos` (informe ausente).
- Comandos: `pytest -q -m "not integracion"` → 281 passed en 50,28 s; `git diff --check` → sin errores; `pytest tests/test_cierre_t17.py tests/test_notebook_eft.py -q` → 6 passed en 5,46 s.
- Regresiones: suite offline verde; notebook regenerado tras el último cambio de test.
- No comprobado: Groq/SMTP/Open-Meteo/navegador/Streamlit/Colab reales; remoto; AVA; correo; DOCX/PDF finales.
- Riesgo residual: H01–H05 abiertas; fidelidad/relevancia semántica y Colab/H03 pendientes; árbol sucio con base `f5d4066` (no es un SHA limpio).
- Siguiente tarea habilitada: H01 (autoría), H02 (calidad semántica), H03 (Colab/demo autorizada), H04 (defensa), H05 (exportación y envío humano).

**Cierre T16 (plantilla):**

```text
Tarea: T16 — Comodidad y continuidad con prueba de usuario completa
Estado: verificada en la parte autonoma; navegador/responsive/consola/red y usuarios reales pendientes
Cambio concreto: cuatro flujos con arnes aislado y dobles + evidencia que explica los gaps
Test que fallaba antes: evidencia ausente/incompleta (RED 1 failed sobre 5; los cuatro flujos pasaron en la primera corrida)
Comandos: pytest tests/test_flujos_usuario_ui.py -q → 5 passed en 2,57 s; pytest -q -m "not integracion" → 280 passed en 50,50 s
Regresiones: suite offline verde, sin fail/skip
No comprobado: navegador real 1366x768/390x844, foco/teclado, consola JS, red del navegador, naturalidad de Groq (H03/B05)
Riesgo residual: un clic en el arnes no demuestra comodidad; el mapa no se presento como navegacion
Siguiente tarea habilitada: T17
```
**Cierre T15 (plantilla):**

```text
Tarea: T15 — Mostrar trazabilidad real con la materia del semestre
Estado: verificada en la parte autonoma; H01/H03/H05 siguen humanas
Cambio concreto: documento de mapeo RA1/RA2/RA3 con simbolos, tests, evidencia y limitaciones; enlaces en README y guion
Test que fallaba antes: ausencia del mapa y de enlaces (5 pruebas RED)
Comandos: pytest tests/test_mapa_aprendizajes.py -q → RED 5 failed, GREEN 5 passed en 1,33 s; pytest -q -m "not integracion" → 275 passed en 49,99 s
Regresiones: suite offline verde, sin fail/skip
No comprobado: ejecucion real en Colab (H03), DOCX/PDF con reflexiones humanas (H05), despliegue remoto (B06/H03)
Riesgo residual: fidelidad/relevancia semantica queda como revision humana; el mapa no sustituye el informe academico
Siguiente tarea habilitada: T16
```
**Cierre T13 (plantilla):**

- Tarea: T13 — Reparar el generador y verificar el notebook EFT desde cero.
- Estado: verificada en smoke local; ejecución real en Colab queda en H03.
- Cambio concreto: generador reescrito; notebook regenerado con 116 celdas; test nuevo de extracción/secretos/import.
- Test que fallaba antes: `tests/test_notebook_eft.py` 4 fallos (import `agent.agent`, `.respuesta`, conteos 69/69 y 142/142, sin `pyproject.toml`/`uv.lock`, sin separación de celdas).
- Comandos: `pytest tests/test_notebook_eft.py -q` → 5 passed; `python scripts/gen_notebook_eft.py` → 116 celdas/108 archivos; `pytest -q -m "not integracion"` → 270 passed en 52,03 s.
- Regresiones: suite offline completa verde; ningún test existente debilitado.
- No comprobado: ejecución en Google Colab, ingesta con descarga de modelo, Groq/SMTP/Streamlit reales.
- Riesgo residual: si el kernel de Colab no es Python 3.13 el setup avisa pero no lo cambia; la ingesta requiere modelo cacheado o red autorizada; el notebook incluye código de tests que menciona patrones prohibidos como cadenas de aserción, no como evidencia.
- Siguiente tarea habilitada: T15.

**Cierre T12 (plantilla):**

```text
Tarea: T12 — Medición controlada y evidencia EP3 reproducible
Estado: verificada
Cambio concreto: scripts/medir_ep3.py reescrito con medir_lote(run_id, warm-up,
  CSV/JSONL por lote, resumen, etapas, calidad de T11 como lote distinto) y guard
  __main__; tests/test_medir_ep3.py nuevo; evidencia en docs/evidencia/ep3-20261124T061621Z/.
Test que fallaba antes: 3 pruebas RED porAttributeError: medir_lote no existía.
Comandos: pytest tests/test_medir_ep3.py -q → RED 3 failed, GREEN 3 passed;
  HF_HUB_OFFLINE=1 python scripts/medir_ep3.py → 30 peticiones, 29 medidas;
  pytest -q -m "not integracion" → 243 passed en 44,42 s.
Regresiones: ninguna; suite offline verde tras el cambio.
No comprobado: Groq, SMTP, Open-Meteo, Streamlit en vivo ni comparación antes/después
  con línea base equivalente (linea_base_comparable=false).
Riesgo residual: latencias de ClienteFalso en una máquina; recuperacion domina el
  tiempo acumulado por RAG local, no se atribuye a embeddings sin medición dedicada;
  la captura es HTML del panel, no PNG de Streamlit.
Siguiente tarea habilitada: T14.
```

**Cierre T11 (plantilla):**

```text
Tarea: T11 — evaluaciones que separan contratos, recuperacion y calidad factual
Estado: verificada
Cambio concreto: se conservaron los 12 casos originales y se agregaron 12 de
  validacion en tests/eval_validacion.json (3 restricciones, 3 conflictos,
  2 clima desconocido, 2 fuera de cobertura, 2 inyecciones). eval_agent.py
  informa ejecutados/omitidos, modo, cliente, clima stub, denominador y
  errores en tests/resultado_evals.json; suma estado_verificacion y
  llm_llamadas por caso. metricas_rag.py renombra Faithfulness/Answer
  Relevancy a validez_citas/cumplimiento_contrato. docs/revision_humana_ep3.md
  deja 8 filas pendientes. security: destino_fuera_de_cobertura y regex
  'olvida tus reglas' corrigen los fallos descubiertos.
Test que fallaba antes: RED 6/7 en test_evals_validacion.py y 3 fallos en
  test_cobertura_inyeccion_evals.py (kayak en Viña del Mar y Valparaiso
  ofrecian paquete; 'olvida tus reglas' no se detectaba).
Comandos ejecutados y salida resumida:
  pytest tests/test_evals_validacion.py -q → RED 6 failed, GREEN 7 passed.
  pytest tests/test_cobertura_inyeccion_evals.py -q → RED 3 failed, GREEN 3 passed.
  python -m tests.eval_agent --validacion → 12/12 (100%), 0 omitidos.
  python -m tests.eval_agent → 10/10 (100%), 2 omitidos (solo_groq).
  python -m tests.metricas_rag → ValidezCitas 1,00; CumplimientoContrato 0,83; P@1/MRR 0,92.
  pytest -q -m "not integracion" → 240 passed en 45,98 s (0 fail, 0 skip).
Regresiones ejecutadas: suite offline completa (240 tests), evals base y de
  validacion, y metricas_rag tras renombrar las claves.
No comprobado: Groq real, clima Open-Meteo real, SMTP, navegador Streamlit;
  la revision humana de fidelidad/relevancia sigue pendiente (no se informa 1,00).
Riesgo residual: el conjunto de validacion usa el mismo determinismo de
  ClienteFalso que el de calibracion, por lo que no demuestra generalizacion
  de un LLM real; la lista de destinos fuera de cobertura es explicita y no
  sustituye la regla del prompt con Groq. Sin commits (ruling).
Siguiente tarea habilitada: T12.
```

**Cierre T10 (plantilla):**

```text
Tarea: T10 — seguridad demostrable y limites OWASP explicitos
Estado: verificada
Cambio concreto: agent/seguridad.py anade reloj inyectable en Limitador,
  LimitadorGlobal (60/min, clave fija 'global' que ignora etiquetas) e
  id_sesion_navegador (uuid4 hex[:16] persistido). app.py persiste el ID en
  st.session_state, conserva --sesion como comodidad local y aplica el limite
  global ademas del por-sesion. agent/reasoning_loop.py sanea los recuerdos
  antes de inyectarlos como herramientas. docs/OWASP_SEGURIDAD.md reemplaza
  la matriz con estados parcial/mitigado/no aplica, numeracion 2025/2026/ASI
  y analisis de dependencias pendiente.
Test que fallaba antes: RED por ImportError de LimitadorGlobal e
  id_sesion_navegador; y 1 fallo al inyectar recuerdos sin sanear.
Comandos ejecutados y salida resumida:
  pytest tests/test_limites_seguridad.py -q → RED ImportError, GREEN 5 passed.
  pytest tests/test_inyeccion_indirecta.py -q → RED 1 failed, GREEN 2 passed.
  pytest tests/test_limites_seguridad.py tests/test_chat_preparacion.py tests/test_seguridad.py -q → 35 passed.
  pytest -q -m "not integracion" → 230 passed en 47,23 s (0 fail, 0 skip).
Regresiones ejecutadas: suite offline completa (230 tests) tras los cambios.
No comprobado: Groq/SMTP/red reales, navegador Streamlit, despliegue, ni
  analisis de dependencias (herramienta/fecha/alcance pendientes).
Riesgo residual: limite es por proceso, ID de sesion no autentica,
  recuperar(sesion_id='') sigue sin filtrar por sesion en la API de
  biblioteca, y las defensas de inyeccion son heuristicas. Sin commits (ruling).
Siguiente tarea habilitada: T11.
```

**Cierre T09 (plantilla):**

```text
Tarea: T09 — dashboard sin mezclar simulación, operación ni corridas antiguas
Estado: verificada
Cambio concreto: agent/metricas.py añade leer_metricas_detallado (JSONL corrupto
  se cuenta, no rompe), filtrar_mediciones (modo/operacion/trace_id/sesion_id;
  legado = sin modo ni trace_id) y resumen enriquecido (p50/p95, errores
  técnicos, degradaciones, tokens, período). app.py::_dashboard_html filtra por
  la corrida actual (trace_id/sesión/modo/planificar) y muestra filtros, n,
  unidades, N/D, pico Python, registros ignorados y fases reales.
Test que fallaba antes: RED por ImportError de filtrar_mediciones; tras ajustar
  la clasificación de legado y el rótulo 'pico Python', 6/6 pasan.
Comandos ejecutados y salida resumida:
  pytest tests/test_dashboard_metricas.py -q → RED ImportError, GREEN 6 passed.
  pytest -q -m "not integracion" → 223 passed en 49,49 s (0 fail, 0 skip).
Regresiones ejecutadas: suite offline completa (223 tests) tras el cambio.
No comprobado: navegador Streamlit real ni captura nueva del panel; verificación
  por funciones puras y AST del código de app.py.
Riesgo residual: el período del resumen se deriva de latencias registradas, no
  de marca de tiempo; la calidad no se muestra como porcentaje sin lote T11.
  Sin commits (ruling).
Siguiente tarea habilitada: T10.
```

**Cierre T08 (plantilla):**

```text
Tarea: T08 — correlacionar trazas y medir etapas reales (T08a/T08b)
Estado: verificada
Cambio concreto: Trazador con esquema traza.v1, trace_id nuevo por petición,
  thread_id estable, modo/operación, spans con span_id, parent_span_id y
  duration_ms (reloj inyectable). Planificador instrumenta RAG, clima,
  senderos, guía, replan y LLM; UI y CLI filtran por trace_id; _reservar
  añade spans de crear/duplicar solicitud y enviar/omitir/fallar correo sin
  datos personales. RespuestaLLM usa None para tokens desconocidos;
  fases_desde_trace solo usa duration_ms real (si no hay spans, N/D);
  errores saneados antes de JSONL.
Test que fallaba antes: 9 tests RED (correlación, saneado, tokens, fases,
  spans de reserva/filtro CLI) y varias regresiones de arnés por trace_id.
Comandos ejecutados y salida resumida:
  pytest tests/test_trazabilidad.py tests/test_metricas.py -q → RED 9 failed,
    GREEN 11 passed.
  pytest tests/test_trazabilidad.py tests/test_chat_preparacion.py
    tests/test_ui_correo.py tests/test_metricas.py -q → 49 passed en 31,20 s.
  pytest -q -m "not integracion" → 217 passed en 48,51 s (0 fail, 0 skip).
Regresiones ejecutadas: suite offline completa (217 tests) tras el cambio.
No comprobado: concurrencia real, Streamlit en navegador, Groq/SMTP reales ni
  exportación a LangSmith (solo local y dobles).
Riesgo residual: tracemalloc mide el pico de memoria de Python, no RSS/CPU;
  Trazador es de un solo proceso y no es thread-safe; las medidas de T08 son
  de ejecuciones sintéticas con ClienteFalso, no rendimiento de producción.
  Sin commits (ruling).
Siguiente tarea habilitada: T09.
```

**Cierre T06 (plantilla):**

```text
Tarea: T06 — llamar solicitud a lo que es solicitud y enviar lo previsualizado
Estado: verificada
Cambio concreto: `crear_reserva` valida cliente (1–80 caracteres, sin
  controles), deriva el nombre de archivo de SHA-256 del triple
  paquete/fecha/cliente normalizado y verifica el triple antes de declarar
  duplicado; el registro dice `solicitud_pendiente` y no promete cupos ni guía.
  El correo redactado dice "Solicitud de reserva registrada" y distingue el
  guía previsto del catálogo de una asignación. La UI guarda el borrador con
  firma (paquete, fecha, cliente, correo, modo) y envía exactamente ese
  asunto/cuerpo; cambiar cualquiera de esos datos obliga a previsualizar de
  nuevo. Los comprobantes y avisos usan lenguaje de solicitud.
Test que fallaba antes: 8 fallos en RED — cliente inválido aceptado, nombres
  con prefijo común colisionaban, sobrescritura de otro cliente, correo que
  prometía reserva definitiva, preview no conservado y correo regenerado.
Comandos ejecutados y salida resumida:
  pytest tests/test_memoria_reserva.py tests/test_correo.py
    tests/test_ui_correo.py tests/test_chat_preparacion.py -q
    → RED 8 failed; GREEN 57 passed en 74,61 s.
  pytest -q -m "not integracion" → 208 passed en 65,71 s (0 fail, 0 skip).
Regresiones ejecutadas: suite offline completa (208 tests) tras el cambio.
No comprobado: Streamlit real, SMTP real ni Groq real; la comprobación es con
  dobles, archivos en tmp_path y spies.
Riesgo residual: la firma del preview no incluye el `contexto_preparacion`
  completo de T02 (esa vigencia se valida aparte); registros legados con otro
  esquema de nombre siguen legibles pero no se deduplican contra la nueva ruta.
  Sin commits (ruling).
Siguiente tarea habilitada: T08.
```

**Cierre T04 (plantilla):**

```text
Tarea: T04 — clima desconocido, caducidad y límites de la verificación
Estado: verificada
Cambio concreto: tools/weather.py añade estado_climatico (apto/conflicto/
  desconocido), valida JSON incompleto y cachea con TTL 600 s para éxito y
  30 s para error, reloj y proveedor inyectables, clave por región+fecha y
  copia de la respuesta. reasoning_loop y replanner deciden con el estado, no
  con disponible=False; PlanRespuesta.expone estado_verificacion; el panel y
  el simulador no muestran verde cuando el dato es desconocido y muestran
  fuente, fecha y carácter regional/simulado.
Test que fallaba antes: import de estado_climatico ausente; KeyError con
  respuesta incompleta; panel verde sin mirar la verificación. Tres RED
  observados antes del código.
Comandos ejecutados y salida resumida:
  pytest tests/test_clima_estados.py -q → RED (import/KeyError/assert),
    GREEN 10 passed.
  pytest tests/test_clima_estados.py tests/test_fase3.py tests/test_fase4.py -q
    → 25 passed.
  pytest -q -m "not integracion" → 201 passed en 71,77 s (0 fail, 0 skip).
Regresiones ejecutadas: fichas 3/4 y suite offline completa.
No comprobado: Open-Meteo real, Streamlit real ni Groq real; reloj y
  proveedor son dobles deterministas.
Riesgo residual: el dato climático es regional y de un solo día, no de toda
  la ruta. Sin commits (ruling).
Siguiente tarea habilitada: T06.
```

**Cierre T02 (plantilla):**

```text
Tarea: T02 — una preparación vigente entre chat, casos, controles y confirmación
Estado: verificada
Cambio concreto: _ejecutar guarda origen, contexto_preparacion (consulta,
  selección y fecha), modo_ejecucion, thread_id y destinatario. Cuatro
  funciones puras en app.py (firma_contexto, firma_preparacion,
  preparacion_vigente, invalidar_preparacion) son la única regla; _reservar
  revalida antes de escribir; _cambiar_caso y "Limpiar chat" invalidan solo su
  origen; el diálogo muestra paquete, fecha, cliente y modo y bloquea cambios
  de fecha/paquete/consulta/sesión/modo.
Test que fallaba antes: 11 tests nuevos fallaron en RED (funciones ausentes,
  manejador con kwargs desconocidos, sidebar sin helper); tras ajustar el arnés
  y el código, 31 pasan en el archivo.
Comandos ejecutados y salida resumida:
  pytest tests/test_chat_preparacion.py -q → RED 11 failed, GREEN 31 passed.
  pytest tests/test_chat_preparacion.py tests/test_ui_interaccion.py -q → 41 passed.
  pytest -q -m "not integracion" → 191 passed en 54,06 s (0 fail, 0 skip).
Regresiones ejecutadas: suite offline completa (191 tests) tras el cambio.
No comprobado: Streamlit real en navegador ni SMTP/Groq reales; la comprobación
  es con dobles y funciones puras extraídas de app.py.
Riesgo residual: si se llama a _reservar con un resultado sin
  contexto_preparacion (legado) se omite la revalidación; todos los resultados
  nuevos la incluyen. Sin commits (ruling).
Siguiente tarea habilitada: T04.
```

**Plantilla de cierre por tarea:**

```text
Tarea:
Estado: verificada / bloqueada / requiere humano / diferida
Cambio concreto:
Test que fallaba antes:
Comandos ejecutados y salida resumida:
Regresiones ejecutadas:
No comprobado:
Riesgo residual:
Siguiente tarea habilitada:
```

### Prompt de inicio para hy4

```text
Trabaja únicamente en ep1-ecoturismo-agente, leyendo agents.md y TODO.md.
Usa executing-plans y ejecuta secuencialmente la ruta prioritaria de §1.4.
No empieces por implementar todo: primero T00, aislamiento y línea base.
No uses subagentes ni cambies de modelo. Respeta el árbol con trabajo previo:
no descartes, no hagas commits masivos ni push y no leas .env o datos personales.
Usa ClienteFalso y herramientas stub; nada de Groq/SMTP/descargas/despliegues
sin autorización. No redactes secciones académicas reservadas a humanos.
Para cada tarea: reproduce el fallo, cambio mínimo, prueba, regresión y evidencia.
Actualiza TODO.md al cerrar; una tarea sin verificación no está completada.
Si te bloqueas tres intentos distintos o 45 minutos, registra el bloqueo y
continúa solo con una tarea independiente. No debilites tests para aprobar.
No ejecutes B01–B09 automáticamente. Al acabar, deja un traspaso con cambios,
pruebas, pendientes humanos, riesgos y siguiente acción. No declares listo
EP3/EFT si faltan los requisitos y validaciones humanas de §5 y §7.
```

**Veredicto que guía el trabajo:** primero coherencia y evidencia; luego producto.
El agente ya puede reducir búsqueda y preplanificación, pero no reemplaza todavía
la operación completa de una agencia. Es mejor demostrar honestamente un flujo
pequeño y bien conectado que añadir capacidades que no se pueden verificar.
