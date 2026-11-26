# Preparación de EP3 y prueba pública

## Objetivo y alcance

Corregir los fallos encontrados en la auditoría del 25 de noviembre para una
demostración con varios compañeros simultáneos. Mantener el agente, catálogo,
LangGraph, Streamlit y confirmaciones existentes. No agregar funciones turísticas,
dependencias ni infraestructura nueva.

El usuario pidió implementar lo necesario mediante sesiones OpenCode con
HY4 Flash Free. Modelo verificado: `opencode/hy4-flash-free`, coste declarado cero.
El controlador revisa e integra; los trabajadores no crean otros agentes.

## Resultados exigidos

1. Límites por sesión y global persistentes entre reevaluaciones de Streamlit,
   sincronizados entre hilos y aplicados a las acciones costosas.
2. Dos sesiones concurrentes no pierden turnos al actualizar el JSON compartido.
3. Cada interacción de planificación y chat tiene identificadores correlacionados
   entre respuesta, traza y medición, sin registrar consultas crudas en métricas.
4. Tokens desconocidos se muestran como N/D. Bloqueos, degradaciones y errores
   técnicos no se confunden. La memoria Python no se presenta como RSS por usuario.
5. El dashboard agrega una muestra explícita, no solamente la última petición.
   Un lote de 30 llamadas, con una de calentamiento, muestra 29 medidas.
6. Los spans de un archivo compartido se cuentan una sola vez.
7. Se cubren las variantes básicas de inyección y RUT descritas en la auditoría;
   mencionar Santiago como origen no invalida un destino cubierto.
8. La configuración desplegable no ejecuta la aplicación como root y el bootstrap
   prepara un entorno legible y ejecutable por el usuario del servicio.
9. README, informe y evidencia distinguen ejecución determinista y Groq real.
   No inventar revisiones humanas, pruebas de carga, HTTPS ni verificaciones AWS.
10. Reparar la regresión de cambio de fecha encontrada en la suite base, conservando
    el comportamiento de preparación y confirmación explícita del usuario.

## Restricciones y seguridad

- Preservar todos los cambios previos del usuario, incluidos sus tests sin commit.
- No hacer reset, checkout de archivos, borrados amplios, push ni despliegue remoto.
- No modificar recursos AWS ni usar credenciales del laboratorio sin autorización.
- No imprimir, copiar a informes o entregar a trabajadores `.env` ni secretos.
- Desarrollo y pruebas con ClienteFalso y clima simulado; Groq real solamente para
  una verificación final acotada y autorizada, nunca para carga masiva.
- Reservas y correo siguen requiriendo confirmación; nunca enviar SMTP en pruebas.
- El panel público no revela registros, conversaciones ni métricas de otros usuarios.
- HTTP, si el laboratorio lo obliga, queda documentado como limitación y solo se
  usan datos ficticios. No afirmar que un regex elimina toda inyección.

## Fuera de alcance

Kubernetes, Redis, una nueva arquitectura multiagente, nuevos destinos, migración
de base de datos y telemetría comercial obligatoria. La evaluación humana pendiente
no puede darse por realizada mediante resultados deterministas.

## Estado inicial comprobado

Rama `feature/mas-paquetes`, diez commits por delante de su remoto.
Cambios previos: `agent/asesor.py`, `app.py`, `tests/test_asesor.py`,
`tests/test_chat_preparacion.py`, `tests/test_fechas_ui.py` y el archivo nuevo
`tests/test_asesor_fecha_unica.py`.

Suite base: 325 aprobadas y una fallida:
`tests/test_flujos_usuario_ui.py::test_flujo_b_conflicto_motivo_alternativa_y_reverificacion`.
El botón esperado no provoca `Rerun`. No se ha revertido ni corregido todavía.

La URL documentada y su endpoint de salud agotaron el tiempo de espera desde el
entorno de auditoría. El estado efectivo del servidor no está confirmado.
