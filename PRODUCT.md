# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- Primary: estudiante presentando la defensa EFT ante el docente (10 min, demo en vivo + dashboard de métricas).
- Secondary: docente evaluador que debe entender en segundos qué hace el agente y por qué es confiable.
- User goal: demostrar un agente de ecoturismo real, verificable y trazable, con apariencia de producto listo para una agencia real.

## Product Purpose

Mostrar y operar un asistente de itinerarios del sur de Chile: recibe una consulta, recupera paquetes con RAG, valida herramientas externas (clima, senderos, guías), propone un plan o una alternativa, y permite registrar una reserva con trazabilidad. El éxito es que la demo se entienda y se pueda defender técnicamente sin perder claridad visual.

## Positioning

No es un chatbot genérico: cada recomendación queda verificada por herramientas y citas; el modo determinista permite una demo reproducible sin red ni Groq. La interfaz debe hacer visible esa confianza sin abrumar.

## Operating Context

- Demo local con Streamlit (`app.py`, puerto 8501/8510) y despliegue previsto en AWS Lab.
- Defensa EFT: 10 minutos por estudiante, simulacro de reunión ejecutiva, demo del prototipo y del dashboard de métricas.
- Modos: determinista (ClienteFalso + clima fijo, sin correo) y Groq real (`openai/gpt-oss-120b`).
- Corpus: 26 paquetes, 32 senderos, memoria corto/largo plazo, trazas en `logs/trace.jsonl` y métricas en `logs/metricas.jsonl`.

## Capabilities and Constraints

- Intocable: lógica del agente, RAG, métricas, dataset de evals y honestidad de los datos.
- Supuesto confirmado por defecto (usuario indeciso): no inventar clima, disponibilidad ni reservas fuera del modo determinista.
- Rework visual permitido: frontend, distribución de información, animación suave de paneles y features de presentación (comparativa ANTES/DESPUÉS, voucher descargable, chat multi-turno reversible).
- Restricción de producto: menos información en pantalla; controles técnicos al sidebar; la vista principal debe leerse como producto real, no como panel de debug.
- Pendiente de decisión: LangSmith y FastAPI (investigar, no asumir); AWS Lab se despliega mañana, no hoy.

## Evidence on Hand

- `docs/INFORME_EP3.md`, `docs/EP3_ISY0101_Informe.pdf` (5 páginas) y `docs/dashboard_ep3.png`.
- `docs/EFT_ISY0101_Informe.md/.docx/.pdf`, `docs/GUION_DEFENSA_EFT.md`.
- `docs/evidencia-evals-groq.txt` (12/12 con Groq real, 10/10 determinista).
- `notebooks/EFT_ISY0101_Colab.ipynb` con todo el código.
- No hay testimoniales, clientes reales ni métricas de negocio: no fabricarlos.

## Product Principles

1. Claridad antes que exhaustividad: lo técnico se revela bajo demanda.
2. Verificabilidad visible: citas y herramientas se muestran como prueba, no como ruido.
3. Honestidad del dato: el modo determinista se etiqueta y nunca simula datos reales.
4. Demo reproducible: la misma entrada produce la misma salida en modo determinista.
5. La estética debe servir a la defensa: producto creíble, no panel de laboratorio.

## Accessibility & Inclusion

- Contraste ≥4.5:1, estados hover/disabled/loading/error y foco visible en controles de la demo.
