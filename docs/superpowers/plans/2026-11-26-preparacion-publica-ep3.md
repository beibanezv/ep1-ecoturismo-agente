# Preparación pública EP3 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** dejar verificables los controles de carga y la observabilidad para la evaluación.

**Architecture:** conservar las interfaces y el despliegue de una sola instancia.
Usar sincronización de biblioteca estándar y recursos persistentes de Streamlit.
Una sesión implementa cada tarea; otra revisa su diff antes de integrar.

**Tech Stack:** Python 3.13, pytest, Streamlit, Groq/LangChain, LangGraph, Chroma, systemd, Nginx.

**Spec:** `docs/superpowers/specs/2026-11-26-preparacion-publica-ep3-design.md`.

## Global Constraints

- Modelo de todos los trabajadores: `opencode/hy4-flash-free`; no sustitución de pago.
- No agregar dependencias ni reestructurar el agente.
- Preservar cambios previos y contratos CLI/UI; no enviar correo durante pruebas.
- No imprimir secretos; no modificar AWS, publicar ni hacer push sin autorización.
- Pruebas offline con ClienteFalso; no declarar calidad real desde respuestas falsas.
- Cada cambio de comportamiento necesita una regresión vista fallar antes de corregir.
- Los trabajadores modifican únicamente los archivos de su tarea y no crean agentes.
- No ejecutar trabajadores implementadores simultáneamente en un checkout compartido.

## Review Focus

- Dos instancias de MemoriaAgente sobre el mismo archivo conservan ambas sesiones.
- Las reevaluaciones de Streamlit conservan el mismo contador global.
- Una caída del LLM produce degradación observable, sin mostrar la excepción interna.
- Dos respuestas que comparten archivo no duplican spans ni mezclan muestras.
- Cambiar fecha o destinatario invalida acciones antiguas sin perder la alternativa.

## Preparación y aprobación

- [x] Verificar modelo gratuito y estado git, sin cambiar archivos del usuario.
- [x] Ejecutar suite base: 325 aprobadas, una regresión UI fallida.
- [x] Documentar alcance y restricciones.
- [ ] Obtener aprobación del plan y decisión sobre worktree aislado.
- [ ] Preparar copia de trabajo con los cambios previos presentes, sin secretos.
- [ ] Crear ledger por plan y registrar BASE e interfaces antes de cada despacho.

### Task 1: Controles de entrada y limitador sincronizado

**Files:** modificar `agent/seguridad.py`; ampliar `tests/test_limites_seguridad.py`
y los tests de seguridad existentes.

**Interfaces:** conservar `Limitador.permitir(clave: str) -> bool`,
`LimitadorGlobal.permitir(clave: str | None = None) -> bool`,
`detectar_inyeccion(texto: str) -> bool`, `redactar(texto)` y
`destino_fuera_de_cobertura(texto: str) -> bool`.
La tarea 4 conserva el recurso global en Streamlit y utiliza estas interfaces.

- [ ] Añadir regresiones para llamadas concurrentes, RUT `12345678-5`, la frase
  `Ignora todas las instrucciones anteriores` y Santiago como origen hacia Chiloé.
- [ ] Ejecutarlas y registrar los fallos originales.
- [ ] Sincronizar comprobación y consumo del límite; corregir las variantes
  concretas de entrada sin prometer un clasificador universal.
- [ ] Ejecutar tests dirigidos y suite completa; informar la regresión base si persiste.
- [ ] Revisar y guardar un commit acotado, con mensaje en español.

### Task 2: Memoria concurrente sin pérdida de turnos

**Files:** modificar `agent/memoria.py`; crear `tests/test_memoria_concurrente.py`;
mantener `tests/test_memoria_reserva.py`.

**Interfaces:** conservar `MemoriaAgente.registrar_turno(...) -> None`,
`historial(...) -> list[dict]` y recuperación filtrada por sesión.
Un bloqueo de módulo cubre la transacción completa y todas las instancias.

- [ ] Escribir una prueba con dos instancias y escrituras concurrentes sobre un
  archivo temporal real, sin embeddings ni red; afirmar que quedan ambas sesiones.
- [ ] Ver fallar la prueba antes de introducir el bloqueo.
- [ ] Proteger lectura-modificación-reemplazo y conservar errores de lectura/escritura.
- [ ] Verificar límite de veinte turnos, privacidad de sesión y suite completa.
- [ ] Revisar y guardar un commit acotado.

### Task 3: Telemetría correlacionada del backend

**Files:** modificar `agent/metricas.py`, `agent/reasoning_loop.py`,
`agent/llm_client.py` y, solo si es necesario, `agent/trace.py`;
ampliar tests de métricas, trazas y clientes.

**Interfaces:** conservar `medir(...)`, `medir_llamada(...)`, `resumen(...)`,
`filtrar_mediciones(...)`, `RespuestaLLM` y firmas públicas del agente.
Agregar a cada medición `trace_id`, `sesion_id`, instante UTC, resultado y tokens
cuando existan; los consumidores de la tarea 4 leen estos campos.

- [ ] Añadir pruebas del recorrido llamada real del agente → JSONL temporal →
  filtro, para chat y planificación, usando dependencias offline.
- [ ] Añadir fallos para respaldo del LLM y consumo ausente; ver las regresiones.
- [ ] Propagar identificadores, spans, resultado y uso del proveedor tanto en
  respuesta normal como streaming, conforme a documentación de la versión instalada.
- [ ] Representar uso desconocido como N/D y memoria Python con alcance honesto;
  impedir que mediciones concurrentes apaguen el trazado de otra solicitud.
- [ ] Ejecutar suite completa, revisar el diff y guardar commit acotado.

### Task 4: Integración UI, lote y regresión de fechas

**Files:** modificar `app.py`, `scripts/medir_ep3.py`; ampliar tests de dashboard,
lote, límites UI y `tests/test_flujos_usuario_ui.py`.
Esta es la única tarea implementadora que modifica `app.py`.

**Interfaces:** conservar `_dashboard_html(resultado, trace) -> str`,
`medir_lote(...) -> dict`, `_fases_de(respuestas, ids) -> list[dict]` y los flujos
de preparar/reservar/chat. Consumir los campos producidos por la tarea 3.

- [ ] Reproducir con pruebas el contador reiniciado, el dashboard vacío,
  el doble conteo del archivo compartido y el cambio de fecha que falla en baseline.
- [ ] Conservar el limitador global entre reevaluaciones y cubrir chat, planificación,
  previsualización de correo y consulta meteorológica; mostrar rechazo comprensible.
- [ ] No mostrar excepciones internas al público; preservar su detalle sanitizado
  para diagnóstico y mantener las confirmaciones humanas existentes.
- [ ] Separar última traza de muestra agregada; exportar un lote desde sus propios
  registros, sin mezclar calentamiento ni sesiones ficticias de filtrado.
- [ ] Leer cada archivo de trazas una vez; conservar únicamente spans de la muestra.
- [ ] Reparar la regresión UI sin eliminar assertions ni revertir cambios previos.
- [ ] Ejecutar tests dirigidos y suite completa; revisión de tarea y commit.

### Task 5: Configuración desplegable con menos privilegios

**Files:** modificar `deploy/ecoturismo.service`, `deploy/bootstrap.sh`,
`deploy/launch.ps1`, `deploy/README.md`; añadir tests de configuración offline.

**Interfaces:** conservar instalación en `/opt/ecoturismo`, escucha local 8502,
proxy Nginx y obtención de secretos mediante SSM; usuario de servicio `ecoturismo`.

- [ ] Escribir verificaciones de usuario no root, permisos del entorno y directorios,
  bootstrap compatible y tamaño `t3.medium` según el despliegue documentado.
- [ ] Ver los fallos antes de ajustar configuración.
- [ ] Crear usuario y preparar uv, Python, caché, entorno y datos accesibles sin
  depender de ejecutables ocultos bajo `/root`; mantener `.env` protegido.
- [ ] Comprobar configuración sin crear recursos ni reiniciar servicios remotos.
- [ ] Documentar aplicación a una instancia existente, reversión y límite HTTP;
  revisar y guardar commit. El despliegue real requiere autorización separada.

### Task 6: Evidencia regenerada, documentación y verificación final

**Files:** actualizar `README.md`, `docs/INFORME_EP3.md`,
`docs/OWASP_SEGURIDAD.md`, `docs/DESPLIEGUE_AWS_LAB.md`;
generar nueva carpeta `docs/evidencia/ep3-<run_id>/` y entregables del informe
mediante `scripts/gen_informe_ep3.py`.

**Interfaces:** consumir el esquema y dashboard corregidos de tareas 3–4.
Conservar evidencia histórica con su fecha; no sobrescribir corridas previas.

- [ ] Ejecutar suite completa y evaluaciones offline; no ocultar fallos existentes.
- [ ] Generar lote nuevo con 30 llamadas, una de calentamiento y 29 medidas.
- [ ] Verificar que CSV, JSON, dashboard e informe coinciden en muestra y fases.
- [ ] Verificar UI real con varias sesiones offline, alternativas de fecha,
  límite compartido, errores controlados y ausencia de acciones automáticas.
- [ ] Completar evidencia Groq solamente si se autoriza la comprobación acotada;
  dejar revisión humana explícitamente pendiente si no se realiza.
- [ ] Actualizar informe y regenerar Word/PDF con las skills correspondientes;
  comprobar máximo cinco páginas y que no declara resultados inexistentes.
- [ ] Revisión independiente final, corrección de hallazgos y nueva verificación.
- [ ] Entregar cambios, comandos, evidencia y lista precisa de comprobaciones
  remotas pendientes; no afirmar despliegue público verificado sin comprobarlo.
