# Despliegue AWS de la Mesa de Viaje — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publicar la Mesa de Viaje completa de `ep1-ecoturismo-agente` en una URL HTTP pública sobre EC2, con Groq real, secretos en SSM y sin observabilidad expuesta.

**Architecture:** EC2 AL2023 con `LabInstanceProfile` (SSM, sin SSH), nginx en :80 haciendo proxy a Streamlit en 127.0.0.1:8502, código entregado como zip privado desde S3, clave de Groq en SSM SecureString. Dos cambios mínimos en `app.py` gatan el modo público.

**Tech Stack:** Python 3.13 + uv, Streamlit, nginx, systemd, AWS CLI 2.35 (EC2/S3/SSM), PowerShell en Windows.

**Spec:** `docs/superpowers/specs/2026-11-24-aws-deploy-ecoturismo-design.md`

## Global Constraints

- Cuenta AWS `339732724175`, región `us-east-1`, VPC `vpc-07ba9bd007f9d8c33`.
- AMI `ami-004d1eaf8eaa0107d` (AL2023 x86_64), tipo `t3.small`, perfil `LabInstanceProfile`.
- IMDSv2 `HttpTokens=required`, `HttpPutResponseHopLimit=1`; EBS cifrado, 20 GiB gp3.
- Security group: solo TCP 80 desde `0.0.0.0/0`; egress abierto. Sin SSH.
- Parámetro SSM: `/ecoturismo/prod/groq-api-key` (SecureString). Nunca imprimir su valor.
- Credenciales AWS solo como variables de entorno de la sesión; jamás en archivos ni commits.
- El zip excluye `.git`, `.venv`, `.env`, `chroma_db/`, `memoria/`, `logs/`, `data/reservas/`, `__pycache__`, `tests/` y `docs/`.
- HTTP sin TLS es riesgo aceptado (CloudFront/ACM denegados en VocLabs).
- Commits simples en español; no subir `.env`, `deploy/estado.json` ni claves.

## Review Focus

1. **Clave de Groq filtrada en repo, zip o logs** → Task 2: `deploy/pack.py --check` falla si aparece `.env`; Task 3: verificar permisos 600 y que el log de bootstrap no contenga la clave.
2. **URL pública abre en modo determinista** → Task 1: test de `es_publica()`; Task 3: comprobar en navegador que no aparece "Modo determinista" activo y que hay respuesta real de Groq.
3. **Panel de observabilidad (`Herramientas de evaluación`, `Ver métricas y trazas`, `pulso`) visible para cualquiera** → Task 1: test de flag público; Task 3: `Invoke-WebRequest` y revisión visual del sidebar.
4. **La instancia no puede leer el SecureString con `LabRole`** → Task 3: verificar `/var/log/ecoturismo-bootstrap.log` y health check; si falla, corregir el nombre del parámetro antes de dar la URL por buena.
5. **El rate limit de nginx rompe el protocolo WebSocket de Streamlit** → Task 3: secuencia real de clics en navegador (preparar → ver fuentes → reservar → consultar clima → chat) sin errores 429.

---

### Task 1: Modo público en `app.py`

**Files:**
- Create: `config_publica.py`
- Modify: `app.py:18-20` (import), `app.py:1125-1152` (sidebar), `app.py:1616-1620` (drawer)
- Test: `tests/test_config_publica.py`

**Interfaces:**
- Consumes: `os.getenv` (stdlib), `load_dotenv` ya ejecutado en `app.py:19`.
- Produces: `es_publica() -> bool`; en la app, `fake=False`, `sesion=""` y los botones de evaluación en `False` cuando `ECOTURISMO_PUBLICO=true`.

- [ ] **Step 1: Write the failing test**

```python
import config_publica


def test_publico_por_defecto_es_false(monkeypatch):
    monkeypatch.delenv("ECOTURISMO_PUBLICO", raising=False)
    assert config_publica.es_publica() is False


def test_publico_con_variable(monkeypatch):
    monkeypatch.setenv("ECOTURISMO_PUBLICO", "true")
    assert config_publica.es_publica() is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_config_publica.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'config_publica'`

- [ ] **Step 3: Implement `es_publica() -> bool` in `config_publica.py`**

```python
import os


def es_publica() -> bool:
    """La build desplegada oculta evaluación y usa Groq real."""
    return os.getenv("ECOTURISMO_PUBLICO", "false").lower() == "true"
```

- [ ] **Step 4: Wire it into `app.py`**

Antes de `with st.sidebar:` (línea 1125), definir los valores por defecto:

```python
publica = es_publica()
fake = False if publica else None
sesion = "publico" if publica else None
ver_metricas = comparar_clima = consultar_sin_verificar = False
```

Envolver el bloque `with st.expander("Herramientas de evaluación")` (1138-1152) en `if not publica:`, manteniendo las asignaciones existentes dentro. Cambiar `value=True` del toggle (1143) por `value=not publica`. Envolver también en `if not publica:` el botón "Ver fuentes y comprobaciones" (1189-1192), que abre el drawer `lectura`. Las ramas `pulso` y `lectura` de `app.py:1617-1620` quedan inalcanzables en público; no hace falta borrarlas.

- [ ] **Step 5: Run tests**

Run: `uv run pytest tests/test_config_publica.py -v`
Expected: PASS (2 tests)

- [ ] **Step 6: Commit**

```bash
git add config_publica.py app.py tests/test_config_publica.py
git commit -m "agrega modo publico sin evaluacion y con groq real"
```

---

### Task 2: Artefactos de despliegue

**Files:**
- Create: `deploy/pack.py`, `deploy/bootstrap.sh`, `deploy/nginx.conf`, `deploy/ecoturismo.service`, `deploy/launch.ps1`, `deploy/teardown.ps1`, `deploy/README.md`
- Modify: `.gitignore` (añadir `deploy/estado.json`, `deploy/app.zip`)
- Test: `python deploy/pack.py --check`

**Interfaces:**
- Consumes: `es_publica()` se activa con `ECOTURISMO_PUBLICO=true` en `.env` de la instancia.
- Produces: `deploy/app.zip`; `deploy/estado.json` con `{instance_id, sg_id, bucket, public_ip}` para teardown.

- [ ] **Step 1: Write `deploy/pack.py`**

Script Python con `zipfile` que empaqueta solo `app.py`, `main.py`, `config_publica.py`, `agent/`, `tools/`, `data/`, `ingestion/`, `scripts/`, `pyproject.toml`, `uv.lock`, `.streamlit/`, `deploy/`, omitiendo recursivamente `data/reservas/`, `__pycache__` y `*.pyc`. Con `--check` imprime la cantidad de archivos y falla con `AssertionError` si algún nombre incluye `.env`, `.venv`, `chroma_db`, `memoria`, `logs`, `tests` o `reservas`. Sin `--check`, escribe `deploy/app.zip`.

- [ ] **Step 2: Write `deploy/bootstrap.sh`**

Bash para AL2023 (se ejecuta como root desde user-data): `dnf install -y nginx unzip curl`; instalar uv desde `https://astral.sh/uv/install.sh`; `uv python install 3.13`; descargar `s3://$ECOTURISMO_BUCKET/ecoturismo-app.zip` con `AWS_REGION=us-east-1`; descomprimir en `/opt/ecoturismo`; escribir `/opt/ecoturismo/.env` con `GROQ_API_KEY=$(aws ssm get-parameter --name /ecoturismo/prod/groq-api-key --with-decryption --query Parameter.Value --output text)` y las líneas `ECOTURISMO_PUBLICO=true` y `EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`; `chmod 600 .env`; `uv sync`; `uv run python -m ingestion.ingest`; instalar unidad systemd y config nginx; `systemctl enable --now ecoturismo nginx`. **No usar `set -x`** para no imprimir la clave; sí `set -euo pipefail` y logging a `/var/log/ecoturismo-bootstrap.log`.

- [ ] **Step 3: Write `deploy/nginx.conf` y `deploy/ecoturismo.service`**

nginx: `limit_req_zone` a 120r/m con `burst=60 nodelay`; `listen 80 default_server`; `server_tokens off`; proxy a `127.0.0.1:8502` con `Upgrade`/`Connection` para WebSocket y `proxy_read_timeout 300s`; headers `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
systemd: `WorkingDirectory=/opt/ecoturismo`, `EnvironmentFile=/opt/ecoturismo/.env`, `ExecStart=/opt/ecoturismo/.venv/bin/streamlit run app.py --server.port=8502 --server.address=127.0.0.1 --browser.gatherUsageStats=false`, `Restart=always`.

- [ ] **Step 4: Write `deploy/launch.ps1`**

Lee credenciales del entorno de la sesión (no las guarda). Crea bucket S3 privado con cifrado AES256 y bloqueo de acceso público; ejecuta `python deploy/pack.py`; sube el zip; crea el SecureString leyendo `GROQ_API_KEY` de `.env` local sin imprimirlo; crea SG `ecoturismo-publica` con ingress TCP 80; construye user-data `export ECOTURISMO_BUCKET=...` + contenido de `bootstrap.sh`, lo codifica en base64; lanza la instancia sin key pair con `--iam-instance-profile Name=LabInstanceProfile`, `--metadata-options '{"HttpTokens":"required","HttpPutResponseHopLimit":1}'` y tag `Name=ecoturismo-demo`; espera `instance-running`; guarda `deploy/estado.json` e imprime solo la IP pública.

- [ ] **Step 5: Write `deploy/teardown.ps1` y `deploy/README.md`**

Teardown: lee `deploy/estado.json`, pide confirmación, termina la instancia, espera `instance-terminated`, borra reglas y SG, vacía y borra el bucket, borra el parámetro SSM y elimina `estado.json`.
README: prerrequisitos, comandos de launch/verificación/teardown, advertencia HTTP, regla de no commitear secretos.

- [ ] **Step 6: Run the self-check**

Run: `python deploy/pack.py --check`
Expected: PASS — imprime un número de archivos > 0 y no falla ninguna aserción.

- [ ] **Step 7: Commit**

```bash
git add deploy .gitignore
git commit -m "agrega artefactos de despliegue en ec2"
```

---

### Task 3: Despliegue y verificación en AWS

**Files:** ninguno (solo ejecución; `deploy/estado.json` queda local sin commitear)

**Interfaces:**
- Consumes: `deploy/launch.ps1`, `deploy/bootstrap.sh`, parámetro SSM creado en Task 2.
- Produces: IP pública de la Mesa de Viaje y `deploy/estado.json`.

- [ ] **Step 1: Suite local completa**

Run: `uv run pytest -q`
Expected: todos los tests PASAN (incluye los 2 nuevos).

- [ ] **Step 2: Ejecutar despliegue**

Run: `powershell -File deploy\launch.ps1` con las credenciales AWS ya exportadas en el entorno de la sesión.
Expected: imprime una IP pública y crea `deploy/estado.json`.

- [ ] **Step 3: Verificar arranque por SSM**

Run: `aws ssm send-command --instance-ids <id> --document-name AWS-RunShellScript --parameters 'commands=["systemctl is-active ecoturismo nginx","stat -c %a /opt/ecoturismo/.env","curl -fsS http://127.0.0.1:8502/_stcore/health","tail -n 20 /var/log/ecoturismo-bootstrap.log"]'`
Expected: servicios `active`, permisos `600`, health `ok`, log sin la clave de Groq ni errores.

- [ ] **Step 4: Verificar HTTP público**

Run: `Invoke-WebRequest http://<ip>/ -UseBasicParsing`
Expected: `StatusCode 200` y el HTML contiene "Mesa de Viaje".

- [ ] **Step 5: Verificar recorrido completo en navegador**

Usar Playwright sobre `http://<ip>/`: elegir caso Patagonia, Preparar itinerario, Ver fuentes, Revisar solicitud/Reservar, Consultar clima y enviar un mensaje por chat.
Expected: sin 429, sin "Limite de solicitudes", respuesta real de Groq, sin botón "Ver métricas y trazas" en el sidebar.

- [ ] **Step 6: Entregar la URL**

Run: imprimir la IP y un recordatorio de que el apagado se hace con `deploy/teardown.ps1`.
Expected: URL pública funcionando para la presentación.
