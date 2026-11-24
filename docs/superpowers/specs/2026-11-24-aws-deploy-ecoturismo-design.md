# Despliegue AWS del agente de ecoturismo — diseño

**Fecha:** 2026-11-24
**Estado:** propuesto, pendiente de aprobación

## 1. Intención

Poner la versión actual de `ep1-ecoturismo-agente` en AWS como una URL pública
donde compañeros y profesor usen la **Mesa de Viaje completa** durante la
presentación: Preparar itinerario, Reservar, Consultar clima y el chat guiado.
El profesor y cualquier asistente pueden intentar romperlo, así que el
despliegue debe ser seguro por diseño. Observabilidad (grafo, trazas, tests,
evals) queda fuera del alcance público y la ve solo el dueño.

## 2. Objetivos / no objetivos / anti-objetivos

**Objetivos**
- URL HTTP pública estable durante la presentación.
- Mesa de Viaje completa con Groq real (no modo `--falso`), con RAG, memoria,
  tools de consulta y escritura, y puertas de dominio/cobertura intactas.
- Secretos fuera del repo, de los logs y del user-data.
- Superficie de ataque mínima: un solo puerto expuesto, sin SSH, sin paneles
  de observabilidad públicos.

**No objetivos**
- TLS/dominio propio (no hay dominio; CloudFront y ACM no están disponibles en
  este laboratorio).
- Observabilidad pública, correo saliente, LangSmith, CrewAI en producción.
- Reescribir el agente. Se admiten cambios de una línea en `app.py` para fijar
  Groq real por defecto y ocultar los controles de observabilidad al público.

**Anti-objetivos (harían fallar el despliegue aunque arranque)**
- Subir `.env`, `.venv`, `chroma_db/`, `memoria/`, `logs/` o `data/reservas/`.
- Exponer `--pasos`, tests, evals, notebook o archivos del repo por HTTP.
- Dejar la clave de Groq en el user-data, en un commit o en un log.

## 3. Restricciones descubiertas (recon real)

- Credenciales: rol asumido `voclabs`, cuenta `339732724175`, región
  `us-east-1`, sesión temporal (caduca; habrá que refrescarla si se sigue
  trabajando después).
- VPC default `vpc-07ba9bd007f9d8c33`, subnets con IP pública automática.
- EC2: `RunInstances` permitido (verificado con `--dry-run`).
- Perfil de instancia `LabInstanceProfile` → rol `LabRole`, que tiene
  `AmazonSSMManagedInstanceCore`: da Session Manager y lectura de Parameter
  Store sin abrir SSH.
- SSM `PutParameter`/`DeleteParameter` permitidos.
- `iam:GetRole`, CloudFront y App Runner **denegados**; no se crearán roles ni
  se usará TLS administrado.
- AMI x86_64 elegida: AL2023 `ami-004d1eaf8eaa0107d`; instancia `t3.small`
  (2 GiB, suficiente para embeddings + Chroma + Streamlit).
- Repo local en rama `feature/mas-paquetes`, limpio; la clave de Groq sí está
  en `.env` local (56 chars). La fuente a desplegar será el árbol local
  empaquetado, no GitHub, para no depender de qué esté pusheado.

## 4. Decisiones de implementación (decisiones del autor, no acordadas)

1. **Servicio:** EC2 con Amazon Linux 2023, no contenedores ni servicios
   administrados. Es lo único permitido y es lo más pequeño que funciona.
2. **Acceso:** sin regla SSH entrante. Administración por SSM Session Manager.
   Security group: solo TCP 80 desde `0.0.0.0/0` y todo egress saliente.
3. **Secretos:** yo creo el SecureString `/ecoturismo/prod/groq-api-key` desde
   el `.env` local con un solo `put-parameter` (sin imprimir la clave). El
   user-data solo lo lee con `aws ssm get-parameter --with-decryption` y escribe
   `.env` con `chmod 600`; no se imprime ni se guarda fuera de la instancia.
   SMTP y LangSmith quedan apagados (sin claves).
4. **Entrega del código:** zip del árbol local excluyendo `.git`, `.venv`,
   `.env`, `chroma_db/`, `memoria/`, `logs/`, `data/reservas/`, `__pycache__` y
   tests. Se sube a un bucket S3 privado con cifrado, la instancia lo descarga
   en el boot. El bucket se borra al finalizar.
5. **Arranque:** user-data instala uv + Python 3.13, `uv sync`, corre la ingesta
   para reconstruir Chroma (30 docs), levanta Streamlit en `127.0.0.1:8502`
   mediante systemd y nginx en :80 con proxy de WebSocket, `server_tokens off`,
   headers de seguridad y rate limiting por IP.
6. **IMDSv2 obligatorio** (`HttpTokens=required`, hop limit 1) y EBS cifrado.
7. **Límites:** el app ya limita 12 req/min por sesión+acción y 60/min globales
   por proceso (`agent/seguridad.py`). nginx solo corta inundaciones
   (120 req/min, burst 60) para no romper el protocolo de Streamlit. `t3.small`
   alcanza para unas diez personas conversando.
8. **Modo real:** el toggle `Modo determinista` nace en `value=True` en
   `app.py:1141`; se cambia el default a `false` controlado por variable de
   entorno para que la URL pública use Groq sin que el visitante haga nada.
9. **Observabilidad oculta:** los botones/drawers `Ver métricas y trazas`,
   `pulso` y `lectura` se ocultan en la build pública. El dueño ve trazas y
   métricas en su copia local y por SSM, no desde la URL pública.
   Sí se exponen Preparar, Reservar y Consultar clima; `crear_reserva()` sigue
   escribiendo en `data/reservas/` de la instancia. Con diez personas el riesgo
   de colisión de nombres de archivo es bajo y se acepta para la demo; SMTP
   sigue apagado, así que no sale correo.
10. **Verificación:** health check local, `Invoke-WebRequest` a la IP pública,
   y una conversación real por navegador con Groq (pocas llamadas) para
   confirmar que responde y que rechaza temas fuera de cobertura.
11. **Apagado:** script `deploy/teardown.sh` documentado (terminar instancia,
   borrar parámetro SSM, SG y bucket).

## 5. Lo que queda al constructor

- Escribir `deploy/bootstrap.sh`, `deploy/nginx.conf`, `deploy/systemd` y
  `deploy/README.md` (sin secretos).
- Ejecutar el despliegue con las credenciales en variables de entorno de la
  sesión, nunca en archivos committeados.
- Dejar la URL pública y un breve instructivo de uso en el chat.

## 6. Riesgos conocidos

- Sin TLS: el tráfico viaja en HTTP. No se puede resolver con los servicios
  permitidos; alternativa externa (túnel Cloudflare) queda como opción si el
  dueño la pide.
- La cuota gratuita de Groq es diaria; para una presentación alcanza.
- La sesión AWS caduca: reprovisionar después requiere credenciales nuevas.
- VocLabs puede apagar recursos al cerrar el lab; la instancia debe
  verificarse justo antes de la presentación.
