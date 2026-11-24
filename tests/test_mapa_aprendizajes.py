"""El mapa de aprendizajes apunta a codigo y evidencia que existen de verdad."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MAPA = RAIZ / "docs" / "MAPA_APRENDIZAJES_ISY0101.md"


def _mapa():
    return MAPA.read_text(encoding="utf-8")


def test_mapa_cubre_los_tres_resultados_de_aprendizaje():
    texto = _mapa()
    for fila in ("RA1/IL1.1", "RA1/IL1.3", "RA1/IL1.4", "RA2/IL2.1",
                 "RA2/IL2.2", "RA2/IL2.4", "RA3/IL3.1", "RA3/IL3.2",
                 "RA3/IL3.3", "RA3/IL3.5"):
        assert fila in texto, fila


def test_simbolos_y_evidencia_son_reales():
    texto = _mapa()
    for simbolo in (
        "agent/llm_client.py", "agent/prompts.py", "ingestion/ingest.py",
        "agent/retriever.py", "agent/orquestacion.py", "ejecutar_turno",
        "agent/memoria.py", "agent/trace.py", "agent/metricas.py",
        "agent/seguridad.py", "tests/test_trazabilidad.py",
        "tests/test_notebook_eft.py", "tests/eval_validacion.json",
    ):
        assert simbolo in texto, simbolo
        if "/" in simbolo:
            assert (RAIZ / simbolo.split("::")[0]).exists(), simbolo


def test_estados_no_afirman_todo_implementado():
    texto = _mapa()
    assert "demostrado" in texto and "parcial" in texto and "pendiente" in texto
    assert "50%" in texto and "no exige" in texto
    assert "100% OWASP" not in texto


def test_exploraciones_propias_y_lecturas_existen():
    texto = _mapa()
    for idea in ("Chroma", "FAISS", "Streamlit", "Open-Meteo", "H01"):
        assert idea in texto, idea
    curso = RAIZ.parent / "Ingenieria-de-Soluciones-con-IA"
    for rel in (
        "RA1/IL1.3/README.md", "RA2/IL2.1/5-criterio-frameworks.md",
        "RA2/IL2.4/0-arquitectura-ra2.md", "RA3/0-puente-ra2.md",
        "RA3/IL3.2/README.md", "RA3/IL3.5/mapa-owasp-2026.md",
    ):
        assert rel in texto, rel
        assert (curso / rel).is_file(), rel


def test_readme_y_guion_enlazan_el_mapa():
    for rel in ("README.md", "docs/GUION_DEFENSA_EFT.md"):
        assert "docs/MAPA_APRENDIZAJES_ISY0101.md" in (RAIZ / rel).read_text(encoding="utf-8")
