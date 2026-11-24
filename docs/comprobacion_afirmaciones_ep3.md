# Comprobación de afirmaciones — EP3/EFT

Verificación contra código y evidencia local, no entre documentos que se copian.
Fecha: 2026-11-24. Sin Groq, SMTP, Open-Meteo ni Streamlit en vivo.

| Afirmación | Evidencia real | Estado |
|---|---|---|
| Runtime de UI/CLI | `app.py` y `main.py` llaman a `AgentePlanificador.planificar()` | verificado |
| LangGraph / CrewAI | `agent/orquestacion.py` expone `build_grafo`/`crear_crew`; no hay `kickoff` ni grafo en UI/CLI | verificado, módulos no ejecutados |
| Memoria | buffer JSON de 20 turnos + Chroma por sesión; ID del vector aún se deriva de la ventana | parcial (T03 pendiente) |
| Umbral `min_sim` | no existe en `agent/memoria.py` | afirmación retirada |
| Herramientas | clima (Open-Meteo real / stub), senderos simulados, roster, RAG, reserva local, correo con falla suave | verificado con dobles |
| Correo | borrador previsualizado y enviado tal cual; es solicitud, no confirma cupos | verificado con spy, sin SMTP real |
| Suite | `pytest -q -m "not integracion"` → 286/286 (2026-11-24, determinista; histórico 247/247) | verificado en esta sesión (evidencia: `docs/evidencia/validacion-final-ep3-eft.md`) |
| Evaluaciones | base 10/10 (2 `solo_groq` fuera del denominador); validación 12/12 con `ClienteFalso` | verificado; no es Groq real |
| Calidad factual | fidelidad/relevancia sin revisar | pendiente (`revision_humana_ep3.md`) |
| Métricas | lote `ep3-20261124T061621Z`: 29 medidas, p50 300,40 ms, p95 406,00 ms, pico Python 312,7 KB | verificado; sin línea base comparable |
| Trazas | `traza.v1`, spans con `duration_ms`, filtro por `trace_id` en UI/CLI; reserva y correo con spans | verificado con datos sintéticos |
| Datos | 26 paquetes, 7 guías, 32 senderos simulados | verificado por inventario local |
| Límites | 12/min por sesión, 60/min global, ID de navegador aleatorio (no autenticación) | verificado con reloj inyectable |
| Entregables Word/PDF | DOCX/PDF actuales no regenerados tras la edición | pendiente H05 |
| Reflexiones personales | texto humano pendiente en el informe EFT | pendiente H01 |
