"""La puerta final deja evidencia escrita y no promete entregas humanas."""
from pathlib import Path
import re

RAIZ = Path(__file__).resolve().parents[1]
INFORME = RAIZ / "docs" / "evidencia" / "cierre-t17.md"


def test_cierre_t17_registra_estado_parcial_y_pendientes_humanos():
    texto = INFORME.read_text(encoding="utf-8").lower()
    assert "cierre parcial; no listo para entrega completa" in texto
    assert re.search(r"\b\d+ passed\b", texto), "el cierre debe registrar un total de suite"
    evidencia = (
        RAIZ / "docs" / "evidencia" / "validacion-final-ep3-eft.md"
    ).read_text(encoding="utf-8")
    assert re.search(r"Total de la suite offline: \*\*\d+ passed\*\*", evidencia), (
        "falta el total vigente en la evidencia final"
    )
    assert "git diff --check" in texto
    for pendiente in ("h01", "h02", "h03", "h04", "h05", "h05"):
        assert pendiente in texto
    for prohibido in ("no se hizo push", "no se envió a ava", "no se envió correo"):
        assert prohibido in texto
    assert "colab" in texto and "streamlit" in texto
