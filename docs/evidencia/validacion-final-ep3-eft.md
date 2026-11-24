# Validación independiente final — EP3 / EFT (2026-11-24)

Sesión nueva e independiente de quien implementó el TODO. Un trabajador,
secuencial, sin subagentes ni modelos pagos. Veredicto: **pase de validación
autónoma con observaciones; NO equivale a entrega lista**.

Total de la suite offline: **286 passed** (2026-11-24, modo determinista;
histórico 243/243 y 281/282). Cifra vigente para los documentos y el notebook.

## 0. Alcance y estado del árbol

- Rama `feature/mas-paquetes`, base `f5d4066`. Árbol real, deliberadamente
  sucio (44 tracked modificados + untracked: `agent/asesor.py`,
  `tools/alternativas_chat.py`, PAQ-017..026, ~30 tests nuevos, `docs/evidencia/`,
  `.planning/`, `TODO.md`). **No se creó checkout de HEAD**: habría omitido los
  cambios sin seguimiento.
- **No ejecuté** reset, clean, stash, revert, commit, merge, push, compras,
  despliegue, publicación, AVA ni correo externo. No leí ni mostré `.env`,
  claves, sesiones, reservas reales ni cuerpos de correo reales.
- Prioridad EP3 (pauta 24/11/2026 23:59 UTC-3) antes que EFT. **No empecé
  B01–B09**. No asumí estado de AVA.
- Skills usadas: revisión, TDD, verificación-before-completion, navegador,
  PDF y DOCX.

## 1. Revisión antes de editar

Comprobaciones locales defensivas y funcionales; sin explotación ni pruebas
ofensivas; sin auditoría panorámica repetida.

| # | Hallazgo | Ruta / impacto | Evidencia | Severidad |
|---|---|---|---|---|
| F1 | **Bloqueante real**: `resultado["trace"]` llega como `str` a `Trazador`, que hacía `self.archivo.parent.mkdir(...)` → `AttributeError: 'str' object has no attribute 'parent'` al registrar reserva. Los tests no lo veían porque `test_chat_preparacion.py` inyecta `"Trazador": lambda: None` y sus resultados no traen `"trace"`. | `app.py:1354` → `app.py:832` → `agent/trace.py:29`. Impacto: la reserva fallaba en la UI real. | Reproducido en navegador; RED con test nuevo; ver §2. | **Bloqueante — corregido** |
| F2 | Inconsistencia de cifras de suite: documentos citan `243/243` (`docs/INFORME_EP3.md:11,46,181`; `docs/EFT_ISY0101_Informe.md:106`; `docs/GUION_DEFENSA_EFT.md:53,86`; `TODO.md:1390,1578`) y `247/247` (`docs/comprobacion_afirmaciones_ep3.md:14`; `tests/test_alineacion_documentos.py:71` exige el literal `247/247`; notebook `notebooks/EFT_ISY0101_Colab.ipynb:8032`). Suite real al cierre: **282**. | Artefacto EP3 / afirmaciones evaluativas. | `pytest -q -m "not integracion"` → 282 passed. | **Alta para entrega** — decisión humana (no cambié el test para pasar) |
| F3 | Filtro de destino por substring en `destino_fuera_de_cobertura()` (`viña del mar`, `vina del mar`, `valparaiso`, `santiago`). Una consulta legítima que mencione esos destinos como comparación/contexto, o un guía llamado Santiago, puede rechazarse. | `agent/seguridad.py:96-105`. Impacto: falso rechazo; contrapartida: es la puerta anti-alucinación verificada en navegador. | Caso Viña en navegador: rechazo correcto con `paquete_id=null` y `Reservar` deshabilitado. | Media — no cambiar sin humano (decisión sensible no inferible) |
| F4 | Si la firma de `correo_previsualizado` no coincide al registrar, se regenera el borrador y se envía sin volver a mostrar la vista previa. | `app.py:863-875`. Impacto: matiz de consentimiento; la vista previa mostrada pudo no ser la enviada. | Lectura de código + prueba en navegador con firma coincidente (sí coincidió). | Media — documentar, no cambiar sin humano |
| F5 | Cambiar la fecha del sidebar + Enter no invalida visiblemente la propuesta: `_dialog_reservar` fuerza `fecha = resultado["fecha"]`. | `app.py:1311`. Impacto: la reserva usa la fecha preparada, no la editada en el sidebar. | Observado en navegador (2027-01-09 preparada vs 2027-02-10 escrita). Los tests sí cubren invalidación por sesión/modo. | Media — documentar, no cambiar sin humano |
| F6 | Cambios de expectativa revisados: `test_consulta.py`/`test_dominio.py` pasan `llm.llamadas == 0` → `== 1` (contrato D11 documentado: redirección con 1 LLM, sin tools; se sigue verificando ausencia de `herramienta` y `respuesta_final`); `test_fase3.py` acepta `"span"` además de `"recuperacion"` (instrumentación); `test_metricas.py` usa solo `duration_ms` de spans reales (endurecimiento); `metricas_rag.py` renombra `faithfulness`→`validez_citas` y `answer_relevancy`→`cumplimiento_contrato`; `eval_agent.py` añade aserciones y denominador explícito. | Varios tests. | Diff leído comparando con la versión previa. | **No es debilitamiento** — sin acción |
| F7 | """Clima desconocido/Alternativas con consentimiento/Vista previa ausente o caducada/fallo recuperable/idempotencia/runtime LangGraph real/trazas""" — comprobado funcionalmente, ver §3 y §4. El runtime LangGraph real quedó cubierto por la suite offline (`test_orquestacion`); no se corrió un grafo con Groq (ver §5). | — | — | Informativo |

## 2. Corrección mínima (TDD RED→GREEN)

Único bloqueante confirmado (F1). **Un** cambio de producción:

- `agent/trace.py:28`: `self.archivo = Path(archivo) if archivo else (DIR_LOGS / "trace.jsonl")`.
- Test nuevo: `tests/test_aislamiento.py::test_trazador_acepta_ruta_como_texto`
  (usa `Trazador(str(ruta))`, verifica `.archivo == Path(ruta)` y creación del archivo).
- RED observado con el mismo `AttributeError`. GREEN: 1 passed. Regresión
  offline completa: **282 passed**. Sin frameworks nuevos, sin cambiar
  expectativas existentes, sin pulido adicional.

## 3. Navegador real (instancia propia, aislada)

- Copia temporal en `C:\Users\ibane\AppData\Local\Temp\opencode\ep3-val browser 20261124`
  (app.py, agent/, tools/, data/, ingestion/, chroma_db/; `logs/`, `memoria/` y
  `data/reservas/` vacíos; **sin `.env`**). Streamlit en `127.0.0.1:8513`,
  `headless`, `--browser.gatherUsageStats false`. Health 200. **Puerto 8502
  (instancia del usuario) no tocado**.
- Flujo completo: propuesta → verificación → alternativa → consentimiento →
  vista previa → solicitud, con `Modo determinista` y sesión sintética
  `val-ep3-20261124`:
  - Ballenas: `PROPUESTA LISTA`, replan `PAQ-005 → PAQ-003` por
    `guia no disponible: Ignacio Bahamonde sin agenda para 2027-01-09`; tabla
    ANTES→DESPUÉS, D1/D2, citas (`trail_status.json (simulada)`,
    `guias_roster.json (interno)`, `determinista (sin red)`, memoria marcada
    `(no confiable)`) y mapa con D1/D2.
  - Reserva: «Vista previa; no se envía ningún correo al mostrarla.» →
    «Registrar reserva» → «Solicitud registrada: PAQ-003 · 2027-01-09 ·
    sin-nombre», comprobante y aviso «correo no enviado (sin red)». Segundo
    registro → «solicitud ya existente: correo no reenviado» (**idempotencia**).
    Sin `AttributeError` tras el fix.
  - Rechazo: «Viña · Rechazo» → `SIN ALTERNATIVA VIABLE` / `RECHAZADO ·
    cobertura sur de Chile`, evento `fuera_de_cobertura`, texto público sin
    marcador, `Reservar` deshabilitado (**no se reserva un rechazo**).
  - Recuperación: «Alerce · Pto. Montt» → `PROPUESTA LISTA`, PAQ-010,
    `VERIFICACIÓN PENDIENTE` (clima desconocido, sin inventar), sin conflicto
    falso.
  - `Pulso`: filtros con `determinista · planificar · sesión
    val-ep3-20261124 · traza c38b68b7b9344c3590cdf501e7c47dfa`, fases
    recuperación 86 ms / replanificación 94 ms / llm 32 ms, 2 turnos de
    memoria, eventos con el mismo `trace_id`. `CORRIDAS (N)=0` es esperado: se
    borró `metricas.jsonl` en la copia; el lote real está en
    `docs/evidencia/ep3-20261124T061621Z/dashboard.html`.
  - Escritorio/móvil/teclado: 390×844 sin desbordamiento, sidebar colapsado,
    Tab/Enter abren el diálogo, Escape lo cierra.
  - Consola final: 0 errores, 0 warnings. Red: health/host-config y teselas
    `basemaps.cartocdn.com` en 200, sin 4xx/5xx, sin llamadas a Groq ni
    Open-Meteo en determinista. Dependencia visual: `st.map` carga teselas
    Carto.
- AppTest **no** se usó como sustituto del navegador. SMTP solo simulado; no
  hubo correo externo. Cerré mis pestañas y detuve mi listener (PID 21856 en
  8513); puerto 8513 cerrado.

## 4. Validaciones externas acotadas

- **Open-Meteo** (solo lectura, coordenadas sintéticas `-41.47/-72.94`,
  `timeout=12`, CA `certifi`, sin API key): HTTP 200; fechas
  `2026-11-24/25`, máximas `13.8/16.8`. `curl.exe` con CA de Windows también 200.
- **Groq**: credencial local detectada solo como booleano (valor nunca impreso
  ni leído directamente). **1** intento HTTP en `openai/gpt-oss-20b`, prompt
  sintético, `max_tokens=16`, `timeout=20`, sin reintentos → **HTTP 403**.
  Regla del encargo: ante auth/429 se detiene la vía. No se probó 120b, no se
  enviaron datos personales. TLS verificado con `certifi` (no se desactivó).
- **Colab**: la pestaña pidió «Iniciar sesión» → detenido sin eludir login; no
  se subió, compartió ni publicó nada. La extracción/ejecución local del
  notebook **no** equivale a Colab.
- Sin AVA, sin correo a docente, sin SafeAssign.

## 5. Entregables locales

- **Candidato EP3** (nombre distinto, no sobreescribe el previo):
  `docs/evidencia/candidato-ep3-validacion/EP3_Informe_candidato.docx` y
  `.pdf`, generados desde `docs/INFORME_EP3.md` con
  `scripts/gen_informe_ep3.py` + `soffice --headless --convert-to pdf`.
  **5 páginas**, 11.671 caracteres extraídos, 3 figuras/tablas/referencias;
  renderizado con `pypdfium2` (`herramienta-pagina-01..05.png`,
  `contacto-5-paginas.png`) e inspeccionado visualmente: legible, sin cortes.
  Este candidato v1 conservaba la cifra stale `243/243` (F2); fue corregido en
  el candidato v2 descrito en el §9, sin sobreescribir el informe previo.
- **Métricas** (modo/denominador/run explícitos): lote
  `docs/evidencia/ep3-20261124T061621Z/` (`lote.json`, `mediciones.csv`,
  `dashboard.html`) — 30 peticiones / 29 medidas, media 324,99 ms, p50 300,40,
  p95 406,00, pico Python 312,7 KB, etapa costosa `raíz→recuperacion`,
  versión de código `f5d4066`, modo determinista (ClienteFalso + clima stub).
  `tests/resultado_validacion.json`: 12/12, 0 omitidos, simulado.
  `tests/resultado_evals.json`: 10/10 ejecutados, 2 omitidos `solo_groq`.
- **Trazas** separando simulación y real: `agent/trace.py` con `trace_id` por
  petición, `thread_id` por conversación, `span_id` por etapa y saneamiento de
  secretos/PII. Evidencia de simulación en el lote; la corrida con Groq real
  no se pudo reproducir (403), por lo que **no hay evidencia nueva de LLM real**.
- **Notebook EFT**: `scripts/gen_notebook_eft.py` genera 118 celdas / 110
  archivos; `test_notebook_eft.py` 5/5 verifica que el código extraído coincide
  byte a byte con el origen, importa en un entorno limpio y no filtra secretos
  ni estado real. No se regeneró ni publicó el notebook.
- **H02**: tabla mecánica `docs/evidencia/H02_tabla_hechos_cotejables.md` con
  8 filas (V01,V02,V03,V04,V05,V07,V09,V11): consulta, hecho verificable,
  fuente, comprobación determinista; **fidelidad y relevancia quedan
  pendientes**. No redacté conclusiones, justificaciones técnicas ni
  reflexiones del EFT; no inventé integrantes ni certifiqué autoría.
- Mapa RA: RA1 → RAG/ingesta/`metricas_rag.py`; RA2 → tools, verificación y
  replanificación (`INFORME_EP3.md`, `docs/OWASP_SEGURIDAD.md`); RA3 →
  trazabilidad, métricas, dashboard y seguridad. Detalle en
  `docs/MAPA_APRENDIZAJES_ISY0101.md`.

## 6. Cierre y comandos

```
.venv\Scripts\python.exe -m pytest -q -m "not integracion"   → 286 passed in 57.92s (exit 0)
.venv\Scripts\python.exe -m pytest -q tests/test_notebook_eft.py → 5 passed in 6.67s (exit 0)
git diff --check                                             → exit 0 (solo warnings LF→CRLF)
```
Suites anteriores: 281 passed (76,18 s, cierre T17) y 282 passed (53,46 s,
tras el fix de `agent/trace.py`). Subconjunto UI previo: 23 passed. Los cambios
en el árbol fueron: el fix de `agent/trace.py`, los tests `test_aislamiento.py`
y `test_chat_preparacion.py`, las firmas de `app.py` (F4/F5), las cifras en
documentos y los tests de consistencia (F2), más esta evidencia y el candidato
v2. El resto del árbol sucio se preservó sin reset, clean ni commit.

**No corrí**: Groq con 120b, ninguna corrida real con LLM, Colab, SMTP real,
AVA/SafeAssign/correo, B01–B09, despliegue ni publicación. No pude verificar
cuota de Groq (403 impide consultarla), por eso la vía se detuvo en 1 intento.

## 7. Aceptación (sin confiar en casillas anteriores)

- **T14** — parcial: H01 (autoría/criterio propio) y H05 (entrega) siguen
  pendientes. No hay firma humana nueva.
- **T16** —(parcial): navegador, responsive, consola y red **sí verificados
  ahora** en instancia propia; siguen pendientes B05/usuarios reales y H03
  (servicios externos con credencial válida).
- **T17** — parcial: cierre reproducible verificado y F2 resuelto (§9); siguen
  pendientes H01–H05.
- **EP3**: validación autónoma terminada, candidato v2 legible de 5 páginas y
  cifras consistentes; **no listo para entrega** hasta completar H01/H02/H05.
- **EFT**: preparación mecánica terminada (notebook, H02, mapeo RA, borradores
  señalados); **no listo** — H03 (Colab/Groq/SMTP) y H04 (defensa) exigen
  intervención humana, y está prohibido que yo redacte sus reflexiones.

## 8. Acciones humanas indispensables

1. **F2 — resuelto en el §9**: la cifra vigente (286) se tomó de la suite real
   y se coteja contra esta evidencia; no queda decisión pendiente sobre números.
2. **H01/H02**: completar autoría/criterio propio y las 8 celdas de juicio en
   `docs/revision_humana_ep3.md` usando la tabla de hechos cotejables.
3. **H03**: credencial Groq válida (o aclarar el 403), runtime Colab con login
   propio y SMTP real si se desea evidencia de envío.
4. **H04/H05**: defensa oral individual y entrega en AVA + correo al docente
   (no ejecutados por diseño).
5. **F3**: decidir si el filtro de destino (`agent/seguridad.py:96-105`) debe
   distinguir menciones contextuales de destinos reales; F4 y F5 quedaron
   resueltos en el §9.

**Trabajo autónomo terminado ≠ entrega lista.**

## 9. Cierre automatizado F2/F4/F5 (segundo dispatch, 2026-11-24)

- **F2 (cifras)**: la suite real pasó de la cifra histórica a **286 passed**.
  Se corrigieron `docs/INFORME_EP3.md` (líneas 11, 46, 181),
  `docs/EFT_ISY0101_Informe.md:106`, `docs/GUION_DEFENSA_EFT.md:53,86` y
  `docs/comprobacion_afirmaciones_ep3.md:14`, conservando el histórico como
  dato fechado y no como cifra vigente. Los tests que fijaban literales
  obsoletos (`tests/test_alineacion_documentos.py`,
  `tests/test_cierre_t17.py`) ahora leen el total desde esta evidencia, con
  `Total de la suite offline: **N passed**` como única fuente; no se bajó
  ninguna expectativa. El notebook se regeneró con
  `scripts/gen_notebook_eft.py` (119 celdas / 111 archivos) y ya no contiene
  los literales `247/247` ni `281 passed`.
- **F4 (consentimiento de correo)**: RED→GREEN con
  `tests/test_chat_preparacion.py::test_sin_vista_previa_vigente_no_se_envia_correo`
  (2 parámetros: preview ausente y preview con firma desactualizada) y
  `test_envia_exactamente_el_correo_previsualizado` (regresión). Antes, si la
  firma no coincidía, `app.py::_reservar` regeneraba y enviaba un borrador sin
  volver a mostrarlo. Ahora **sin preview vigente no hay envío**: se registra
  la solicitud, se avisa con `st.info` y se conserva el identificador. La firma
  incluye `trace_id`, así una preparación nueva caduca el preview anterior.
  El test de fallo SMTP se ajustó para preparar primero la vista previa; sigue
  cubriendo el error de envío.
- **F5 (invalidación por fecha)**: RED→GREEN con
  `test_editar_fecha_del_caso_invalida_la_preparacion` y el guardián
  `test_chat_conserva_su_fecha_ante_cambio_del_sidebar`. `_dialog_reservar`
  ya no sobreescribe la fecha del sidebar con la preparada: en un **caso**,
  editar la fecha invalida la preparación y bloquea la reserva; en el **chat**,
  se conserva la fecha propia del borrador. La fecha preparada sigue siendo la
  que se reserva y la que aparece en el correo.
- **Candidato EP3 v2**: `docs/evidencia/candidato-ep3-validacion/EP3_Informe_candidato_v2.docx`
  y `.pdf` (no sobreescribe el candidato v1 ni el informe previo). Generado
  desde `INFORME_EP3.md` con `scripts/gen_informe_ep3.py` + soffice; **5
  páginas**, 11.840 caracteres, 3 figuras; renderizado con `pypdfium2`
  (`v2-pagina-01..05.png`, `v2-contacto.png`) e inspeccionado visualmente.
  Mantiene menciones fechadas al histórico `243/243`, no como cifra vigente.
- **F3 queda documentado/diferido**: es una decisión de producto sensible
  (destinos mencionados como contexto) y no se cambió sin intervención humana.
- Sin Groq nuevo (403 previo), sin Colab, sin SMTP externo, sin AVA/correo,
  sin commits ni publicación. El árbol sucio se preservó.
