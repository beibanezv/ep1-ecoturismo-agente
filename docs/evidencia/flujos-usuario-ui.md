# Evidencia de flujos de usuario (UI aislada, datos ficticios)

Fecha: 2026-11-24. Comando: `& ".venv\Scripts\python.exe" -m pytest tests/test_flujos_usuario_ui.py -q`.

Se ejecutan las funciones reales de `app.py` en un arnés con `st` y agentes
stub; `tools.reserva.crear_reserva` y `buscar_opciones` se sustituyen por dobles.
No se inició Streamlit, no se usó Groq, SMTP, Open-Meteo ni red; no se tocó el
servidor del usuario en 8502. Los IDs, nombres, correos y fechas son ficticios.

| Flujo | Recorrido comprobado | Resultado |
|---|---|---|
| Flujo A | Sin conocer IDs: pedir opciones → elegir PAQ-019 → fecha → preparar → registrar solicitud con doble | El borrador, la preparación y la solicitud usan el mismo paquete y la misma fecha; el doble recibe `PAQ-019` / `2027-01-30`. |
| Flujo B | Conflicto `guia no disponible` → preguntar motivo → revisión pasa a `conversar` → elegir otra fecha → reverificar | El motivo llega en `revisacion`, la alternativa se conserva y la verificación se repite con la nueva fecha. |
| Flujo C | Clima desconocido y fallo de escritura simulados | El panel muestra `VERIFICACIÓN PENDIENTE`; la escritura fallida limpia la bandera, no deja reserva y explica el error. |
| Flujo D | Cambiar fecha, paquete, sesión o modo con resultado anterior | `preparacion_vigente` devuelve falso; la solicitud antigua no se reutiliza. |

Resolución: las comprobaciones son de lógica y estado de la UI en el arnés.
**No se probó en navegador real** a 1366×768 ni a 390×844; por tanto no hay
evidencia de foco en diálogo, teclado, controles tapados, desbordamiento ni
lectura del estado sin depender del color. Tampoco se inspeccionaron consola JS,
red del navegador ni capturas de pantalla: un clic despachado por el arnés no
demuestra comodidad ni ausencia de errores en un navegador.

Hipótesis UX (no validación con clientes reales): conviene que el modo
determinista siga visible y que el resumen repita paquete y fecha antes de la
confirmación. La naturalidad del chat con Groq se comprueba en H03 y con
usuarios reales en B05; el mapa aproximado se muestra como referencia, no como
navegación.
