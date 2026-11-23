# Despliegue en AWS lab

Checklist mínimo para publicar la demo en la instancia del laboratorio.

1. **Preparar la instancia.** Conectar por SSH y clonar/copiar el repo. Instalar
   Python 3.13 y `uv`, o usar el `requirements.txt` del proyecto con `pip`.
2. **Dependencias y corpus.**
   ```bash
   uv sync
   uv run python -m ingestion.ingest
   ```
   La ingesta crea `chroma_db/`. No subir esa carpeta al repositorio.
3. **Variables de entorno.** Crear `.env` solo en la instancia:
   ```bash
   GROQ_API_KEY=...
   SMTP_USER=...
   SMTP_PASS=...
   ```
   Nunca subir `.env` a GitHub. Para la defensa usar el toggle determinista:
   no consulta Open-Meteo ni envía correo.
4. **Ejecutar Streamlit.**
   ```bash
   nohup uv run streamlit run app.py --server.port 8501 --server.headless true \
     --browser.gatherUsageStats false > streamlit.log 2>&1 &
   ```
5. **Health check.** Streamlit expone `http://<IP>:8501/_stcore/health`.
   Abrir el puerto 8501 en el security group solo desde la IP del docente.
6. **Verificación.** `curl http://<IP>:8501/_stcore/health` debe responder `ok`.
   Probar los dos casos del guion con el modo determinista activo.
7. **Monitoreo.** El panel de observabilidad de la app lee `logs/metricas.jsonl`
   y `logs/trace.jsonl`; revisarlos tras la demo para capturar evidencia.
8. **LangSmith opcional.** Ya está integrado en `agent/observabilidad.py`:
   `init_langsmith()` y `traceable()` funcionan sin clave. Si quieres trazas
   externas, agrega `LANGSMITH_API_KEY` al `.env` de la instancia.
9. **Sin FastAPI.** El health check de Streamlit cubre la supervisión; agregar
   otro servicio solo duplicaría superficie y costos en el lab.

Nota: los avisos `ModuleNotFoundError: torchvision` del watcher de Streamlit son
inofensivos; no detienen la aplicación.
