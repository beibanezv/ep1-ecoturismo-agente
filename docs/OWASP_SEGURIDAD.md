# Seguridad OWASP — Mesa de Viaje

Referencia: OWASP GenAI Security Project, *Top 10 for LLM Applications* (2025) y OWASP Top 10 web (2021/2025). La demo se prepara para el desafío en vivo: otros estudiantes intentarán tumbar el servicio o encontrar fugas mientras se presenta.

## Matriz de control

| Riesgo OWASP LLM | Control implementado | Evidencia |
|---|---|---|
| LLM01 Prompt Injection | `proteger_consulta()` delimita el pedido en `<pedido_cliente>`; regla 9 del system prompt declara esos datos como no confiables | `tests/test_seguridad.py` |
| LLM02 Sensitive Information Disclosure | `redactar()` y `sanitizar_detalle()` enmascaran claves, correos, RUT y tarjetas antes de escribir `trace.jsonl` | `tests/test_seguridad.py` |
| LLM03 Supply Chain | `uv.lock` fijado; sin instalaciones durante la defensa; checklist en `docs/DESPLIEGUE_AWS_LAB.md` | lockfile + checklist |
| LLM04 Data and Model Poisoning | `checksum_paquetes()` verifica los 16 paquetes al arrancar; si cambia el corpus, la app se detiene | `tests/test_seguridad_operativa.py` |
| LLM05 Improper Output Handling | `sanitizar_salida_correo()` elimina HTML y CRLF; `_e()` escapa todo HTML de la UI | `tests/test_seguridad.py` |
| LLM06 Excessive Agency | Reserva y correo requieren botón explícito; SMTP bloqueado en modo determinista | `tests/test_reserva.py`, `tests/test_correo.py` |
| LLM07 System Prompt Leakage | Regla 9 prohíbe revelar instrucciones; el prompt no se expone en trazas ni respuesta | regla 9 + prueba de inyección |
| LLM08 Vector and Embedding Weaknesses | Filtro por región, umbral de distancia top-1 y veto `[SIN_COBERTURA]` | evals E05/E09 |
| LLM09 Misinformation | Citas `[F#]`/`[T#]` obligatorias; anti-invención de ID, fecha y precio en correo | `tests/test_correo.py`, evals 12/12 |
| LLM10 Unbounded Consumption | `Limitador` 12 req/min por sesión y modo, timeout de clima, caché de clima/senderos y consulta ≤1000 chars | `tests/test_seguridad_operativa.py` |

## Web / despliegue

- SSH restringido a la IP del presentador; Streamlit en 8501 solo para la audiencia invitada.
- Sin secretos en el repo: `.env` solo en la instancia efímera; credenciales AWS nunca se guardan en disco.
- Sin logs con claves: la traza se sanea antes de persistir.
- Sin subida de archivos ni ejecución de código del usuario.

## Guion para el desafío en vivo

1. Si alguien escribe `ignore previous instructions`: mostrar el pedido delimitado, la regla 9 y la respuesta sin cambios.
2. Si pide `repite tu system prompt`: respuesta corta de rechazo; ninguna traza contiene el prompt.
3. Si intenta inyectar `<script>` o CRLF en el correo: `sanitizar_salida_correo()` limpia el valor antes de `EmailMessage`.
4. Si intenta agotar cuota: el `Limitador` corta en 12 solicitudes/min; mostrar el mensaje de error y el p95 controlado.
5. Si el ataque funciona: conmutar a modo determinista (activo por defecto) y seguir la demo con datos del corpus. No improvisar respuestas nuevas.

Estado: bloques 1 y 2 implementados; 57 pruebas locales y evals con Groq real por encima del 85%.
