# Posibles bugs detectados — revisión estática

**Fecha:** 2026-11-05
**Alcance:** lectura de `agent/`, `tools/`, `app.py`, `main.py`, `tests/`, `data/` y documentación.
**Estado:** pendiente de revisión. No se corrigió nada.
**Nota:** no se ejecutó `pytest`; los hallazgos son por lectura de código y datos.
**Estado 2026-11-23:** inventario histórico; varios puntos ya fueron corregidos y
verificados en `tests/test_mustfix_2026.py` y `tests/test_should_nice_2026.py`.
Para el estado actual, ver `README.md` y `docs/OWASP_SEGURIDAD.md`.

---

## P0 — pueden romper la demo o dejar datos inconsistentes

### 1. El “modo determinista” no es determinista ni offline

- **Dónde:** `agent/reasoning_loop.py:81`, `app.py:412-413`, `main.py:60-66`, `app.py:509-511`.
- **Qué pasa:** `AgentePlanificador` usa `pronostico` real de Open-Meteo por defecto. El flag `--falso` y el toggle “Modo determinista” solo cambian el cliente LLM; el clima sigue consultándose por red y puede cambiar la decisión (replanificar o no).
- **Además:** en la app, aunque el toggle esté activo, si hay correo y `SMTP_USER`/`SMTP_PASS` configurados, `enviar_correo` envía un correo real. El modo “determinista” no bloquea el envío.
- **Reproducir:** ejecutar `main.py ... --falso --fecha` con una fecha dentro del rango de Open-Meteo y observar la llamada de red; o preparar un itinerario con el toggle activo, completar el correo y registrar la reserva.
- **Impacto:** demo no reproducible, dependencia de red y posibilidad de enviar correos no deseados.

### 2. La reserva puede usar una fecha distinta a la planificada

- **Dónde:** `app.py:753` (pasa el campo `fecha` actual), `app.py:503`, `tools/reserva.py:17-24`.
- **Qué pasa:** el resultado de `planificar` no guarda la fecha usada. Si el usuario cambia el campo “Fecha del viaje” después de preparar el itinerario, `_reservar` registra la nueva fecha.
- **Además:** `crear_reserva` solo valida el formato ISO; no revalida temporada, guía, clima ni senderos.
- **Reproducir:** preparar para `2026-12-08`, cambiar la fecha a `2027-01-09` y pulsar “Registrar reserva”.
- **Impacto:** reserva creada para una fecha que nunca fue validada por el agente.

### 3. El Corresponsal puede lanzar una excepción después de escribir la reserva

- **Dónde:** `agent/corresponsal.py:84-87`, `app.py:507-511`.
- **Qué pasa:** la validación solo comprueba que `ASUNTO:` exista en cualquier parte del texto. Si el LLM devuelve primero el cuerpo y luego el asunto, `asunto.split("ASUNTO:", 1)[1]` lanza `IndexError`.
- **Además:** `app._reservar` no captura esa excepción y la reserva ya fue escrita por `crear_reserva`.
- **Reproducir:** usar un LLM/stub que responda `"Hola Ana...\nASUNTO: Confirmación..."`.
- **Impacto:** el archivo de reserva queda creado, pero la UI falla y no muestra confirmación.

### 4. El envío de correo puede romper el flujo por configuración inválida

- **Dónde:** `tools/correo.py:29`.
- **Qué pasa:** `int(os.getenv("SMTP_PORT", "465"))` está fuera del `try`. Un valor no numérico en `SMTP_PORT` lanza `ValueError` que `app._reservar` no captura.
- **Impacto:** tras registrar la reserva, la app falla con excepción cruda en vez de avisar que el correo no partió.

### 5. La validación anti-invención del correo es incompleta

- **Dónde:** `agent/corresponsal.py:97-100`.
- **Qué pasa:** los IDs `PAQ-\d+` se buscan solo en el cuerpo. Un asunto con otro paquete (`ASUNTO: Reserva PAQ-999`) no se detecta si el cuerpo menciona el paquete correcto.
- **Además:** solo se exige que aparezcan cliente, fecha y paquete en el cuerpo; el LLM podría inventar precios, fechas adicionales o condiciones sin que la validación lo detecte.
- **Impacto:** el correo puede salir con datos inventados o inconsistentes.

### 6. La memoria de largo plazo se estanca a los 20 turnos

- **Dónde:** `agent/memoria.py:151-169`.
- **Qué pasa:** `n` se calcula con `historial(..., ultimos=MAX_TURNOS_SESION)`, que está capado a 20. Desde el turno 21, `n` siempre vale 20 y `upsert(f"{sesion_id}::20")` sobrescribe el mismo registro.
- **Reproducir:** registrar más de 20 turnos en una misma sesión e inspeccionar los IDs de la colección `memoria`.
- **Impacto:** la memoria de largo plazo deja de crecer y pierde el turno 20 en cada turno nuevo. Si se borra `memoria/sesiones.json` sin limpiar Chroma, los IDs reinician en 1 y sobrescriben memoria anterior.

### 7. La negativa del LLM no se respeta en la rama de replanificación

- **Dónde:** `agent/reasoning_loop.py:322-339` frente a `reasoning_loop.py:369-375`.
- **Qué pasa:** el chequeo de `[SIN_COBERTURA]` y de `FRASE_SIN_DATOS` solo existe en la rama normal. Si el LLM se niega durante una replanificación exitosa, `_responder` devuelve igual el paquete alternativo.
- **Impacto:** la respuesta puede decir que no hay datos, pero `PlanRespuesta.paquete_id` queda con el paquete alternativo y la UI habilita la reserva.

### 8. Estado contradictorio cuando el LLM veta el top-1 en modo plan

- **Dónde:** `agent/reasoning_loop.py:369-401`, `app.py:210-217`.
- **Qué pasa:** cuando se detecta el marcador o la frase de no datos, `paquete_id` pasa a `None`, pero `detalle_conflicto` sigue siendo `"sin conflictos"`. La app muestra “SIN ALTERNATIVA VIABLE” con “sin conflictos”.
- **Impacto:** la UI y el estado del agente no distinguen entre cobertura, falta de datos y conflicto real.

### 9. Chroma obsoleto puede devolver un paquete inexistente

- **Dónde:** `agent/reasoning_loop.py:240-243`, `agent/reasoning_loop.py:291`, `agent/reasoning_loop.py:393-401`.
- **Qué pasa:** si `_cargar_paquete(paquete_id)` devuelve `None`, `paquete_id` conserva el ID recuperado y `conflictos` queda vacío. Se retorna un paquete que no existe como si no tuviera conflictos.
- **Reproducir:** renombrar o borrar un JSON de paquete sin volver a ejecutar la ingesta.
- **Impacto:** la app muestra “SIN ALTERNATIVA VIABLE”, pero mantiene habilitado “Registrar reserva”; al pulsarlo falla con “paquete inexistente”.

---

## P1 — riesgos para la próxima evaluación o para la calidad del agente

### 10. Tests dependientes de la fecha y de la red

- **Dónde:** `tests/test_fase3.py:28-34`, `tests/test_dominio.py:46-52`, `tests/test_memoria_reserva.py:35-52`, `tests/test_orquestacion.py:33-46`.
- **Qué pasa:** usan el proveedor real de clima con fechas de diciembre. Si se ejecutan dentro de la ventana de ~16 días de Open-Meteo y el clima es adverso, el agente replanifica y las aserciones sobre `PAQ-001` pueden fallar.
- **Además:** sin red, cada consulta puede esperar hasta 15 s antes de devolver “clima no disponible”.
- **Impacto:** suite lenta y potencialmente intermitente según la fecha de ejecución.

### 11. Los tests escriben artefactos reales

- **Dónde:** `tests/test_memoria_reserva.py:70-73`, `tests/test_orquestacion.py:48-61`.
- **Qué pasa:** `crear_reserva` escribe en `data/reservas/` real, no en `tmp_path`. Los tests de memoria usan `chroma_db/` real y limpian solo IDs `T_*`.
- **Impacto:** contaminación de la demo, dependencia del orden de ejecución y basura entre corridas.

### 12. El grafo LangGraph puede reservar sin fecha

- **Dónde:** `agent/orquestacion.py:62-72`, `agent/orquestacion.py:74-77`.
- **Qué pasa:** `decide_reserva` no exige fecha; `nodo_reservar` llama `crear_reserva(..., estado.get("fecha") or "")`, que lanza `ValueError` con fecha vacía.
- **Reproducir:** `grafo.invoke({"consulta": "...", "reservar": True, "paquete_id": "PAQ-001"})` sin `fecha`.
- **Impacto:** el grafo falla en el nodo de reserva en vez de devolver un estado de error controlado.

### 13. La app no captura fallos al construir el agente

- **Dónde:** `app.py:412-413`, `app.py:459-460`.
- **Qué pasa:** `AgentePlanificador(...)`, que construye `Recuperador` y carga la colección Chroma, se ejecuta antes del `try`. Si falta `chroma_db`, el modelo de embeddings o la colección, Streamlit muestra una excepción cruda.
- **Impacto:** en una instalación nueva o con `chroma_db` corrupto, la app no muestra el error amable que sí tiene `Recuperador`.

### 14. Las regiones nuevas saltan la validación de clima en silencio

- **Dónde:** `tools/weather.py:21-23`, `tools/weather.py:59-61`, `tools/replanner.py:96-102`.
- **Qué pasa:** una región sin coordenadas devuelve `disponible=False`; `es_conflicto_climatico` lo interpreta como “sin conflicto”. El paquete se considera viable sin haber validado el clima.
- **Impacto:** si se agregan paquetes en una región nueva y no se actualiza `COORDENADAS_REGION`, la validación se omite sin aviso.

### 15. La reserva y el correo no quedan en la traza

- **Dónde:** `app.py:497-512`, `main.py:82-92`, `agent/orquestacion.py:62-72`.
- **Qué pasa:** `crear_reserva` y `enviar_correo` se llaman fuera del `Trazador`; `trace.jsonl` no registra la tool de escritura ni el envío.
- **Impacto:** la evidencia de trazabilidad no cubre todo el flujo de reserva, aunque el encargo pide registrar cada tool llamada.

### 16. La memoria no se usa para reformular la búsqueda de follow-ups

- **Dónde:** `agent/reasoning_loop.py:178`, `agent/reasoning_loop.py:298-304`.
- **Qué pasa:** la recuperación inicial y la reconsulta del replanificador usan la consulta cruda; el historial de la sesión se agrega al prompt después (`reasoning_loop.py:205`).
- **Impacto:** consultas como “algo similar pero más barato” no aprovechan el paquete anterior para recuperar; el top-1 puede cambiar a un paquete no relacionado.

### 17. La recuperación de memoria no tiene umbral de relevancia

- **Dónde:** `agent/memoria.py:173-198`.
- **Qué pasa:** `recuperar()` devuelve siempre los `k=2` recuerdos más cercanos de la sesión, sin filtrar por distancia.
- **Impacto:** recuerdos de turnos no relacionados se inyectan como herramientas `[T#]` y pueden contaminar el prompt o las citas.

### 18. El modo consulta no ejecuta tools de clima, sendero ni guía

- **Dónde:** `agent/reasoning_loop.py:206-238`.
- **Qué pasa:** la rama `modo="consulta"` solo usa RAG y memoria; no llama a `pronostico`, `estado_sendero` ni `consultar_guia`.
- **Impacto:** preguntas como “¿está abierto el sendero Base Torres?” no consultan la fuente externa, aunque el prompt mencione tools disponibles.

### 19. La app envía siempre una fecha por defecto

- **Dónde:** `app.py:666-667`, `app.py:418-423`, `app.py:465-470`, `agent/reasoning_loop.py:126`.
- **Qué pasa:** `CASO_BALLENAS` precarga `fecha="2027-01-09"`; el campo se envía siempre como “Fecha del viaje”, incluso en consultas generales.
- **Impacto:** una pregunta sin fecha queda sesgada a esa fecha y puede activar validaciones de temporada, guía y clima que el usuario no pidió.

### 20. Documentación e informe desactualizados

- **Dónde:** `README.md:38`, `README.md:60`, `README.md:63`, `agents.md:65`, `scripts/gen_informe_ep2.py:59`, `scripts/gen_informe_ep2.py:318`, `app.py:397`.
- **Qué pasa:** el repo tiene 12 paquetes y 17 senderos, pero README habla de 9 paquetes y 14 senderos; el generador del informe dice “nueve paquetes” y “24 fragmentos”; `agents.md` mantiene 14 senderos.
- **Impacto:** el informe, las figuras y la demo pueden no coincidir con el corpus actual.

---

## P2 — menores, mantenibilidad y robustez

- `ingest.py:104-114` no guarda `id` en la metadata; `retriever.py:56` devuelve siempre `Fragmento.id == "?"`.
- `main.py:69`: si `logs/trace.jsonl` existe vacío, `lineas_previas` vale 1 y `--pasos` omite el primer evento de la corrida.
- Cada corrida crea un `Trazador` nuevo (`app.py:413`, `main.py:66`) pero escribe al mismo archivo: los números de paso se reinician y se repiten entre corridas.
- `agent/orquestacion.py:113-114`: `ToolSendero._run` llama `describir_estado(None)` si el sendero no existe; `tools/trail_status.py:28` lanza `TypeError`.
- `tools/reserva.py:40`: misma combinación paquete/fecha/cliente sobrescribe la reserva anterior; clientes distintos pueden colisionar después de sanitizar el nombre.
- `ClienteLangChain` no fija `reasoning_effort="low"` ni devuelve tokens de uso, a diferencia de `ClienteGroq` (`agent/llm_client.py:53-56` frente a `113`).
- `ClienteGroq` en modo streaming no recupera `usage`; los tokens de entrada/salida quedan en 0 (`agent/llm_client.py:59-72`).
- `app.py` usa la sesión compartida `demo-ep2` y un `trace.jsonl` global: dos usuarios simultáneos comparten memoria y traza.
- `tools/correo.py` no carga `.env`; hoy funciona porque `app.py` lo carga antes, pero un uso desde CLI/script no leería `SMTP_*`.
- `agent/reasoning_loop.py` no valida `modo`: cualquier valor distinto de `"consulta"` cae silenciosamente en modo plan.
- El chequeo de `FRASE_SIN_DATOS` puede dar falso positivo si el LLM cita la regla 3 del prompt sin rechazar realmente la recomendación.
- `REGEX_CITAS` (`agent/reasoning_loop.py:38`) solo reconoce `[F1]`/`[T1]`; variantes como `[F1, F2]`, `[F 1]` o corchetes CJK no normalizados pueden perder citas.
- `app._consultar` guarda su traza en la misma clave `trace` y no limpia `resultado`; el panel de trazabilidad puede mezclar una consulta nueva con una propuesta anterior (`app.py:480-487`).
- `MemoriaAgente._coleccion` (`agent/memoria.py:66-81`) captura cualquier excepción y desactiva la memoria de largo plazo sin avisar; un fallo de embeddings o de Chroma pasa inadvertido.
- `_cargar_sesiones`/`_guardar_sesiones` (`agent/memoria.py:38-51`) hacen lectura-modificación-escritura sin bloqueo ni escritura atómica; dos procesos/usuarios pueden perder turnos.
- `tools/reserva.py` no valida que el `paquete_id` recibido no contenga separadores de ruta; hoy los IDs vienen del corpus, pero una llamada directa podría escapar del directorio esperado.
- `tests/test_fase3.py` y otros tests usan `chroma_db/` real; si se ejecutan en paralelo o con la app abierta, pueden competir por la colección.
- `scripts/gen_informe_ep2.py:318` y las figuras generadas conservan “9 paquetes / 24 fragmentos”; si se regenera el informe con el corpus actual, el texto seguirá siendo incorrecto.
- `README.md` dice que la suite son 37 pruebas; conviene confirmar el conteo después de agregar casos nuevos.

---

## Verificación sugerida al revisar

1. Ejecutar `uv run python -m pytest -q` y confirmar el conteo real.
2. Repetir los casos de `tests/eval_dataset.json` con `uv run python -m tests.eval_agent`.
3. Probar el flujo de reserva con una fecha distinta a la planificada.
4. Probar el Corresponsal con una respuesta donde `ASUNTO:` no esté en la primera línea.
5. Registrar 21 turnos en una misma sesión e inspeccionar los IDs de memoria.
6. Simular Chroma obsoleto renombrando un JSON de paquete después de la ingesta.
7. Probar `--falso` y el toggle determinista sin red y con SMTP configurado.
