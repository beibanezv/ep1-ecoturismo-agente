"""Genera el notebook de Colab del EFT con todo el código fuente del proyecto.

Uso: .venv\\Scripts\\python.exe scripts/gen_notebook_eft.py
Salida: notebooks/EFT_ISY0101_Colab.ipynb
"""

from __future__ import annotations

import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "notebooks" / "EFT_ISY0101_Colab.ipynb"

EXCLUIR_DIRS = {".venv", ".git", "__pycache__", "logs", "chroma_db", "reservas"}
EXCLUIR_ARCHIVOS = {"_tmp_inventario.py"}
EXTENSIONES = {".py", ".json"}


def archivos() -> list[Path]:
    encontrados: list[Path] = []
    for raiz_actual, dirs, files in os.walk(RAIZ):
        dirs[:] = [d for d in dirs if d not in EXCLUIR_DIRS and d != "notebooks"]
        for nombre in files:
            ruta = Path(raiz_actual) / nombre
            if ruta.suffix not in EXTENSIONES or nombre in EXCLUIR_ARCHIVOS:
                continue
            rel = ruta.relative_to(RAIZ)
            if rel.parts[0] in {"docs", "evidencia"}:
                continue
            encontrados.append(rel)
    return sorted(encontrados)


def celda(fuente: str, tipo: str = "code", id_: str = "c") -> dict:
    return {
        "cell_type": tipo,
        "id": id_,
        "metadata": {},
        "source": fuente.splitlines(keepends=True),
        **({"execution_count": None, "outputs": []} if tipo == "code" else {}),
    }


def main() -> None:
    celdas: list[dict] = [
        celda(
            """# EFT ISY0101 — Mesa de Viaje (ecoturismo sur de Chile)

Notebook autocontenido: contiene **todo el código** del agente (`agent/`, `tools/`,
`ingestion/`, `main.py`, `app.py`, `scripts/`, `tests/`) y los datos del corpus.
Celdas `%%writefile` reconstruyen el proyecto en Colab; las celdas finales ejecutan
la ingesta, una demo determinista, las métricas EP3 y el panel de observabilidad.

> Declaración de IA: este notebook fue asistido por IA para redacción y apoyo técnico.
> Las conclusiones, justificaciones y reflexiones personales son de autoría exclusiva
> de los estudiantes (ver `docs/EFT_ISY0101_Informe.md`).
""",
            "markdown",
            "intro",
        ),
        celda(
            """%pip install -q langchain-groq python-dotenv chromadb sentence-transformers streamlit
import os, pathlib
raiz = pathlib.Path('/content')
for nombre in ['agent', 'tools', 'ingestion', 'tests', 'scripts',
               'data/internal/paquetes', 'data/external']:
    (raiz / nombre).mkdir(parents=True, exist_ok=True)
print('Directorios listos en', raiz)
""",
            "code",
            "setup",
        ),
    ]

    for i, rel in enumerate(archivos()):
        texto = (RAIZ / rel).read_text(encoding="utf-8")
        if not texto.endswith("\n"):
            texto += "\n"
        celdas.append(
            celda(f"%%writefile {rel.as_posix()}\n{texto}", id_=f"src{i:03d}")
        )

    celdas += [
        celda(
            """!cd /content && python -m ingestion.ingest
""",
            "code",
            "ingesta",
        ),
        celda(
            """import sys
sys.path.insert(0, '/content')
from agent.llm_client import ClienteFalso
from agent.agent import AgentePlanificador
from agent.trace import Trazador
from tools.weather import pronostico_determinista

agente = AgentePlanificador(llm=ClienteFalso(), trazador=Trazador(),
                            proveedor_clima=pronostico_determinista)
casos = [
    ('kayak suave para principiantes en Chiloe', '2026-12-08'),
    ('observacion de ballenas en el corcovado con guia biologo', '2027-01-09'),
]
for consulta, fecha in casos:
    r = agente.planificar(consulta, fecha)
    print('CONSULTA:', consulta)
    print('  paquete:', r.paquete_id, '| conflicto:', r.conflicto,
          '| replanificado:', r.replanificado)
    print('  detalle:', r.detalle_conflicto)
    print('  respuesta:', r.respuesta[:180].replace('\\n', ' '))
""",
            "code",
            "demo",
        ),
        celda(
            """!cd /content && python scripts/medir_ep3.py
import pandas as pd
print(pd.read_csv('/content/docs/metricas_ep3.csv').describe())
""",
            "code",
            "metricas",
        ),
        celda(
            """# Panel de observabilidad (Streamlit) en Colab
!cd /content && nohup streamlit run app.py --server.port 8501 --server.headless true > /tmp/streamlit.log 2>&1 &
from google.colab import output
output.serve_kernel_port_as_window(8501)
""",
            "code",
            "panel",
        ),
        celda(
            """## Evidencia adicional

- Informe PDF: `docs/EFT_ISY0101_Informe.pdf`
- Guion de defensa: `docs/GUION_DEFENSA_EFT.md`
- 46/46 pruebas: `!cd /content && python -m pytest -q`
- 12/12 evaluaciones: `!cd /content && python -m tests.eval_agent`
""",
            "markdown",
            "evidencia",
        ),
    ]

    notebook = {
        "cells": celdas,
        "metadata": {
            "colab": {"provenance": []},
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(notebook, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Generado {SALIDA} con {len(celdas)} celdas y {len(archivos())} archivos")


if __name__ == "__main__":
    main()
