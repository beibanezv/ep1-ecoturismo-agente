"""Genera el notebook de Colab del EFT con el código fuente del proyecto.

Uso: .venv\\Scripts\\python.exe scripts/gen_notebook_eft.py
Salida: notebooks/EFT_ISY0101_Colab.ipynb
"""

from __future__ import annotations

import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "notebooks" / "EFT_ISY0101_Colab.ipynb"

EXCLUIR_DIRS = {".venv", ".git", "__pycache__", "logs", "chroma_db", "reservas", "memoria", "notebooks"}
EXCLUIR_ARCHIVOS = {"_tmp_inventario.py", ".env"}
EXTENSIONES = {".py", ".json", ".toml", ".lock"}
GENERADOS = {"docs", "memoria", "logs", "data/reservas", "data/internal/paquetes", "data/external"}


def archivos() -> list[Path]:
    encontrados: list[Path] = []
    for raiz_actual, dirs, files in os.walk(RAIZ):
        dirs[:] = [d for d in dirs if d not in EXCLUIR_DIRS]
        for nombre in files:
            ruta = Path(raiz_actual) / nombre
            rel = ruta.relative_to(RAIZ)
            if rel.suffix not in EXTENSIONES or nombre in EXCLUIR_ARCHIVOS:
                continue
            if rel.parts[0] in {"docs", "evidencia"} or rel.as_posix().startswith("tests/resultado_"):
                continue
            if rel.name.endswith(".key") or rel.name.endswith(".pem"):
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


def _directorios(rutas: list[Path]) -> list[str]:
    dirs = {str(r.parent) for r in rutas if str(r.parent) != "."} | GENERADOS
    return sorted(dirs)


def main() -> None:
    rutas = archivos()
    dirs = _directorios(rutas)
    lista_dirs = "\n".join(f"    '/content/{d}'," for d in dirs)
    celdas: list[dict] = [
        celda(
            """# EFT ISY0101 — Mesa de Viaje (ecoturismo sur de Chile)

Notebook autocontenido: contiene **todo el código** del agente (`agent/`, `tools/`,
`ingestion/`, `main.py`, `app.py`, `scripts/`, `tests/`), `pyproject.toml`, `uv.lock`
y los datos del corpus. Las celdas `%%writefile` reconstruyen el proyecto en Colab.
La ejecución real en Colab y sus limitaciones se documentan en H03; un smoke local
no se presenta como prueba en Colab.

> Declaración de IA: este notebook fue asistido por IA para redacción y apoyo técnico.
> Las conclusiones, justificaciones y reflexiones personales son de autoría exclusiva
> de los estudiantes (ver `docs/EFT_ISY0101_Informe.md`).
""",
            "markdown",
            "intro",
        ),
        celda(
            f"""# SETUP (con red): dependencias y directorios
# El entorno del proyecto es Python 3.13. Instalar paquetes no cambia la version
# del kernel de Colab: si el kernel no es 3.13, use un entorno 3.13 gestionado.
import sys, pathlib
if sys.version_info < (3, 13):
    print('AVISO: se requiere Python 3.13; use un entorno gestionado 3.13.')
%pip install -q langchain-groq python-dotenv chromadb sentence-transformers streamlit langgraph
raiz = pathlib.Path('/content')
for nombre in [
{lista_dirs}
]:
    (raiz / nombre).mkdir(parents=True, exist_ok=True)
print('Directorios listos en', raiz)
""",
            "code",
            "setup",
        ),
    ]

    for i, rel in enumerate(rutas):
        texto = (RAIZ / rel).read_text(encoding="utf-8")
        if not texto.endswith("\n"):
            texto += "\n"
        celdas.append(celda(f"%%writefile {rel.as_posix()}\n{texto}", id_=f"src{i:03d}"))

    celdas += [
        celda(
            """# INGESTA (usa el modelo local cacheado; requiere red solo si no esta descargado)
!cd /content && python -m ingestion.ingest
""",
            "code",
            "ingesta",
        ),
        celda(
            """# DEMO OFFLINE: ClienteFalso, sin Groq ni red
import sys
sys.path.insert(0, '/content')
from agent.llm_client import ClienteFalso
from agent.reasoning_loop import AgentePlanificador
from agent.orquestacion import ejecutar_turno
from agent.trace import Trazador
from tools.weather import pronostico_determinista

agente = AgentePlanificador(llm=ClienteFalso(), trazador=Trazador(),
                            proveedor_clima=pronostico_determinista)
casos = [
    ('kayak suave para principiantes en Chiloe', '2026-12-08'),
    ('observacion de ballenas en el corcovado con guia biologo', '2027-01-09'),
]
for consulta, fecha in casos:
    r = ejecutar_turno(agente, consulta, fecha=fecha, modo='plan')
    print('CONSULTA:', consulta)
    print('  paquete:', r.paquete_id, '| conflicto:', r.conflicto,
          '| replanificado:', r.replanificado)
    print('  detalle:', r.detalle_conflicto)
    print('  ruta runtime:', getattr(r, 'ruta_runtime', []))
    print('  respuesta:', r.texto[:180].replace('\\n', ' '))
""",
            "code",
            "demo",
        ),
        celda(
            """# INTEGRACION OPT-IN: solo con GROQ_API_KEY configurada por el ejecutor
import os
if os.getenv('GROQ_API_KEY'):
    from agent.llm_client import ClienteLangChain
    from agent.reasoning_loop import AgentePlanificador
    from agent.orquestacion import ejecutar_turno
    real = AgentePlanificador(llm=ClienteLangChain())
    r = ejecutar_turno(real, 'kayak suave para principiantes en Chiloe', fecha='2026-12-08')
    print(r.texto[:180])
else:
    print('Sin GROQ_API_KEY: se omite la integracion con Groq.')
""",
            "code",
            "integracion",
        ),
        celda(
            """# MEDICION EP3 (lote determinista; resultados se obtienen al ejecutar esta celda)
!cd /content && python scripts/medir_ep3.py
import csv
from pathlib import Path
ruta = Path('/content/logs/metricas_ep3.csv')
if ruta.exists():
    with ruta.open(encoding='utf-8') as fh:
        filas = list(csv.DictReader(fh))
    print('Filas medidas:', len(filas))
    for fila in filas[:3]:
        print(fila)
else:
    print('Sin mediciones: ejecute primero scripts/medir_ep3.py')
""",
            "code",
            "metricas",
        ),
        celda(
            """# UI OPCIONAL
# Para abrir la Mesa de Viaje de forma manual, ejecute en una celda separada:
#   %cd /content && streamlit run app.py --server.port 8502 --server.headless true
# No es condicion del demo basico ni se inicia como proceso persistente.
""",
            "markdown",
            "ui",
        ),
        celda(
            """## Evidencia adicional

- Informe PDF: `docs/EFT_ISY0101_Informe.pdf`
- Guion de defensa: `docs/GUION_DEFENSA_EFT.md`
- Pruebas y evaluaciones: el resultado se obtiene al ejecutar
  `python -m pytest -q -m "not integracion"` y `python -m tests.eval_agent`.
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
    print(f"Generado {SALIDA} con {len(celdas)} celdas y {len(rutas)} archivos")


if __name__ == "__main__":
    main()
