"""Empaqueta el código para EC2 sin secretos ni artefactos locales."""
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "deploy" / "app.zip"
INCLUIR = [
    "app.py", "main.py", "config_publica.py", "pyproject.toml", "uv.lock",
    "agent", "tools", "data", "ingestion", "scripts", ".streamlit", "deploy",
]
PROHIBIDOS = {
    ".env", ".venv", "chroma_db", "memoria", "logs", "tests", "reservas",
    "__pycache__", "app.zip", "estado.json",
}


def archivos():
    for nombre in INCLUIR:
        ruta = RAIZ / nombre
        if ruta.is_file():
            yield ruta
        elif ruta.is_dir():
            for archivo in sorted(ruta.rglob("*")):
                if not archivo.is_file():
                    continue
                partes = archivo.relative_to(RAIZ).parts
                if PROHIBIDOS.intersection(partes) or archivo.suffix == ".pyc":
                    continue
                yield archivo


def main():
    rutas = list(archivos())
    nombres = [r.relative_to(RAIZ).as_posix() for r in rutas]
    assert nombres, "no hay archivos para empaquetar"
    for nombre in nombres:
        assert not PROHIBIDOS.intersection(nombre.split("/")), nombre
        assert not nombre.endswith(".pyc"), nombre
    print(f"{len(nombres)} archivos verificados")
    if "--check" in sys.argv:
        return
    with zipfile.ZipFile(DESTINO, "w", zipfile.ZIP_DEFLATED) as archivo_zip:
        for ruta, nombre in zip(rutas, nombres):
            archivo_zip.write(ruta, nombre)
    print(f"escrito {DESTINO}")


if __name__ == "__main__":
    main()
