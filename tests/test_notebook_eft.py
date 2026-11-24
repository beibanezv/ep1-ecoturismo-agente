"""El notebook EFT se genera desde el codigo real y no filtra estado personal."""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
GENERADOR = RAIZ / "scripts" / "gen_notebook_eft.py"


def _generar(tmp_path, monkeypatch):
    import scripts.gen_notebook_eft as gen

    destino = tmp_path / "EFT.ipynb"
    monkeypatch.setattr(gen, "SALIDA", destino)
    gen.main()
    return json.loads(destino.read_text(encoding="utf-8"))


def _fuente(celda):
    return "".join(celda["source"])


def _writefiles(notebook):
    archivos = {}
    for celda in notebook["cells"]:
        fuente = _fuente(celda)
        if not fuente.startswith("%%writefile "):
            continue
        cabecera, _, contenido = fuente.partition("\n")
        archivos[cabecera.split(maxsplit=1)[1]] = contenido
    return archivos


def test_extraccion_coincide_con_el_origen_y_esta_completa(tmp_path, monkeypatch):
    notebook = _generar(tmp_path, monkeypatch)
    archivos = _writefiles(notebook)
    for rel in (
        "agent/asesor.py", "agent/orquestacion.py", "agent/reasoning_loop.py",
        "tools/alternativas_chat.py", "app.py", "main.py", "pyproject.toml",
    ):
        assert rel in archivos, rel
        assert archivos[rel] == (RAIZ / rel).read_text(encoding="utf-8"), rel


def test_import_del_agente_en_el_entorno_extraido(tmp_path, monkeypatch):
    notebook = _generar(tmp_path, monkeypatch)
    extraido = tmp_path / "content"
    for rel, contenido in _writefiles(notebook).items():
        destino = extraido / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido, encoding="utf-8")
    entorno = dict(os.environ, HF_HUB_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
    entorno.pop("GOOGLE_API_KEY", None)
    proc = subprocess.run(
        [sys.executable, "-c", "from agent.reasoning_loop import AgentePlanificador; print(AgentePlanificador.__name__)"],
        cwd=extraido, env=entorno, capture_output=True, text=True, timeout=90,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    assert "AgentePlanificador" in proc.stdout


def test_sin_secretos_estado_real_ni_conteos_hardcodeados(tmp_path, monkeypatch):
    notebook = _generar(tmp_path, monkeypatch)
    texto = "\n".join(
        _fuente(c) for c in notebook["cells"]
        if not _fuente(c).startswith("%%writefile tests/")
    )
    archivos = _writefiles(notebook)
    for patron in (
        "from agent.agent import", "r.respuesta", "69/69", "142/142", "nohup",
        ".env\n", "data/reservas/PAQ",
    ):
        assert patron not in texto, patron
    for rel in archivos:
        assert not rel.startswith(("logs/", "chroma_db/", "memoria/", "data/reservas/")), rel
        assert not rel.endswith(".env"), rel


def test_separacion_setup_demo_integracion_y_ui(tmp_path, monkeypatch):
    notebook = _generar(tmp_path, monkeypatch)
    textos = [_fuente(c) for c in notebook["cells"]]
    assert any("SETUP (con red)" in t for t in textos)
    assert any("DEMO OFFLINE" in t for t in textos)
    assert any("INTEGRACION OPT-IN" in t for t in textos)
    assert any("UI OPCIONAL" in t for t in textos)
    assert any("3.13" in t for t in textos)
    assert "uv.lock" in _writefiles(notebook)


def test_directorios_del_setup_cubren_todos_los_archivos(tmp_path, monkeypatch):
    notebook = _generar(tmp_path, monkeypatch)
    setup = next(
        _fuente(c) for c in notebook["cells"]
        if _fuente(c).startswith("# SETUP (con red)")
    )
    codigo = "\n".join(
        linea for linea in setup.splitlines()
        if not linea.startswith(("%", "!", "#"))
    )
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        arbol = ast.parse(codigo)
    dirs = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and "/" in nodo.value:
            dirs.add(nodo.value.removeprefix("/content/"))
    for rel in _writefiles(notebook):
        padre = str(Path(rel).parent)
        assert padre in dirs or padre == ".", (rel, padre)
