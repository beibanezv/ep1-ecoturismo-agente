# Cierre T17 — puerta final de entrega (revisión, no promesa)

**Fecha:** 2026-11-24 · **Veredicto:** **cierre parcial; no listo para entrega completa**.
Razón: quedan tareas humanas (H01–H05), ejecución real en Colab (H03), revisión humana
de fidelidad/relevancia (H02) y exportación/envió (H05). Esta revisión no sustituye
esa evidencia.

## 1. Comandos ejecutados en esta sesión

| Comando | Resultado |
|---|---|
| `& ".venv\Scripts\python.exe" -m pytest -q -m "not integracion"` | 281 passed en 50,28 s; 0 failed, 0 skipped |
| `git diff --check` | sin errores de whitespace; solo avisos LF→CRLF del working tree |
| `& ".venv\Scripts\python.exe" scripts/gen_notebook_eft.py` | 118 celdas, 110 archivos embebidos |
| `pytest tests/test_notebook_eft.py -q` | 5 passed; import verificado en directorio extraído limpio con `HF_HUB_OFFLINE=1` |
| `pytest tests/test_cierre_t17.py -q` | RED por archivo ausente → GREEN tras crear este informe |

No se ejecutaron Groq, SMTP, Open-Meteo real, navegador/Streamlit, Colab, AVA ni correo.
No se hizo push ni merge. No se envió a AVA. No se envió correo. No se hizo commit. El remoto **no** se comprobó:
que haya archivos locales nuevos no implica que esté actualizado (H05).

## 2. Estado del árbol

Rama `feature/mas-paquetes`, commit base `f5d4066` con árbol sucio preservado:
43 archivos modificados y múltiples archivos nuevos (código, datos PAQ-017..026,
tests, informes y evidencia). No se limpió, hizo stash ni reinició nada; los cambios
ajenos al trabajo de esta sesión se conservaron. El diff no contiene claves ni datos
reales: las coincidencias de correo en el diff son fixtures sintéticas
(`example.com`, `ejemplo.cl`). El notebook embebido excluye `.env`, claves, logs,
índices Chroma, sesiones, reservas y resultados generados.

El mismo código se evalúa en repo, demo y notebook: el generador embebe los archivos
reales y el test de extracción los compara contra el origen. Esto verifica el código;
**no** verifica que Colab haya ejecutado las celdas.

## 3. Revisión §5 (criterio por criterio)

### EP3

| Criterio | Estado honesto |
|---|---|
| IE1 precisión/consistencia | Parcial: 12/12 validación y 10/10 base con `ClienteFalso`, denominadores y omitidos explícitos; no mide consistencia de Groq real (H02) |
| IE2 latencia/recursos | Parcial: lote de 30 peticiones, p50/p95 y pico Python rotulado; una máquina y sin línea base comparable |
| IE3 logs/cuellos | Parcial: traza `traza.v1` con spans y `trace_id`; el análisis de etapas es del lote determinista |
| IE4 patrones/anomalías | Parcial: casos de error/degradación y clima desconocido; frío/caliente del modelo real no medido |
| IE5 dashboard | Parcial: panel con filtros, n, unidades y HTML de evidencia; sin navegador real (H03/B05) |
| IE6 seguridad | Parcial: límites, saneamiento y pruebas negativas; OWASP marcado como mitigación en este escenario, no cumplimiento total (H01) |
| IE7 mejoras | Parcial: backlog priorizado ligado a evidencia del lote |
| IE8 informe visual | Pendiente: borradores MD actualizados; DOCX/PDF sin regenerar (H05) |
| IE9 lenguaje técnico | Parcial: afirmaciones falsas retiradas; APA y firma humana pendientes (H01/H05) |

### EFT

| Criterio | Estado honesto |
|---|---|
| IE1 prompts | Parcial: contratos y pruebas de inyección con stub; validación con Groq en H03 |
| IE2 RAG interno/externo | Parcial: corpus interno y tools climáticas con dobles; Open-Meteo real no corrido aquí |
| IE3 arquitectura | Parcial: runtime único LangGraph conectado en UI y CLI; CrewAI opt-in no ejecutado |
| IE4 justificación | Pendiente: autoría humana (H01) |
| IE5 consulta/escritura/razonamiento | Parcial: solicitud explícita,replanificación y trazas con dobles |
| IE6 memoria | Parcial: buffer, vectorial, >20 turnos y chat persistente con stubs; Groq real en H03 |
| IE7 planificación | Parcial: conflicto, alternativa, consentimiento y estado de solicitud |
| IE8 documentación | Parcial: runtime real documentado; decisiones internas siguen encapsuladas en `planificar` |
| IE9 precisión/latencia | Parcial: lotes correctamente nombrados; fidelidad/relevancia semántica pendiente (H02) |
| IE10 análisis de logs | Parcial: trazas correlacionadas del lote local |
| IE11 seguridad | Parcial: evidencia negativa y riesgos residuales documentados |
| IE12 mejoras | Parcial: prioridades ligadas a resultados del lote T12 |
| IE13–IE15 defensa | Pendiente: H04 (explicación, demo y preguntas personales) |

No se marca ningún criterio como «máxima nota»: una tarea terminada no equivale a
criterio cubierto.

## 4. Fallos abiertos, pruebas no ejecutadas y riesgos

- Sin ejecución real de Groq, SMTP, Open-Meteo, navegador/Streamlit ni Colab; H03 debe
  decidir qué se autoriza y registrar sus resultados.
- Sin DOCX/PDF finales ni reflexiones personales: H05.
- Sin análisis humano de fidelidad/relevancia ni firma de autoría: H01/H02.
- Sin validación de teclado/accesibilidad, consola/red ni responsive real: B05/H03.
- `ClienteFalso` es reproducible; eso no demuestra consistencia de un LLM real.
- El lote T12 mide una sola máquina y `recuperacion` domina sin atribución dedicada.
- Persistencia JSON↔Chroma no transaccional ni multiproceso (riesgo T03).
- Sin línea base comparable, el informe no afirma mejora porcentual.

## 5. Siguiente acción humana

1. H01 revisar autoría/declaración y H02 revisar calidad semántica con criterios explícitos.
2. H03 ejecutar Colab y, si se autoriza, la demo con Groq real; registrar límites.
3. H04 ensayar defensa personal y H05 regenerar/exportar DOCX/PDF, verificar remoto y
   enviar AVA + correo docente **bajo autorización humana**.
