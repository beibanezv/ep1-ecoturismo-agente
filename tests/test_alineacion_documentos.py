"""Comprobación de que los documentos describen el estado real del prototipo."""

from pathlib import Path
import re

RAIZ = Path(__file__).resolve().parents[1]
DOCUMENTOS = (
    RAIZ / "README.md",
    RAIZ / "docs" / "INFORME_EP3.md",
    RAIZ / "docs" / "EFT_ISY0101_Informe.md",
    RAIZ / "docs" / "GUION_DEFENSA_EFT.md",
)

AFIRMACIONES_OBSOLETAS = (
    r"\b46/46\b",
    r"\b57/57\b",
    r"\b69/69\b",
    r"\b142/142\b",
    r"\bmin_sim\s*=\s*0\.55\b",
    r"\bturno_num\b",
)

RUNTIME_FALSO = (
    "orquestación con LangGraph",
    "orquestación LangGraph",
    "LangGraph define el grafo",
    "LangGraph aporta los nodos",
    "UI → LangGraph",
    "LangGraph para la reserva condicional",
    "el grafo LangGraph tiene",
    "LangGraph se prefirió",
)


def test_documentos_no_repiten_cifras_ni_parametros_obsoletos():
    for ruta in DOCUMENTOS:
        texto = ruta.read_text(encoding="utf-8")
        for patron in AFIRMACIONES_OBSOLETAS:
            assert not re.search(patron, texto), f"{ruta.name}: afirmación obsoleta {patron}"


def test_documentos_no_presentan_langgraph_como_runtime_real():
    for ruta in DOCUMENTOS:
        texto = ruta.read_text(encoding="utf-8").casefold()
        for frase in RUNTIME_FALSO:
            assert frase.casefold() not in texto, f"{ruta.name}: dice '{frase}'"


def test_documentos_citan_inventario_y_comandos_reales():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    for fragmento in (
        "26 paquetes",
        "7 guías",
        "32 senderos",
        "dato simulado",
        'pytest -q -m "not integracion"',
        "--server.port 8502",
        "--falso",
    ):
        assert fragmento in readme, f"README.md: falta '{fragmento}'"

    eft = (RAIZ / "docs" / "EFT_ISY0101_Informe.md").read_text(encoding="utf-8")
    for fragmento in ("26 paquetes", "7 guías", "32 senderos"):
        assert fragmento in eft, f"EFT_ISY0101_Informe.md: falta '{fragmento}'"


def test_existe_tabla_de_comprobacion_y_pendientes_humanos():
    texto = (RAIZ / "docs" / "comprobacion_afirmaciones_ep3.md").read_text(
        encoding="utf-8"
    )
    for fragmento in ("verificado", "parcial", "pendiente"):
        assert fragmento in texto
    assert "H01" in texto and "H05" in texto
    # La cifra se coteja con la evidencia final; fijarla aquí la deja obsoleta.
    evidencia = (
        RAIZ / "docs" / "evidencia" / "validacion-final-ep3-eft.md"
    ).read_text(encoding="utf-8")
    total = re.search(r"Total de la suite offline: \*\*(\d+) passed\*\*", evidencia)
    assert total, "falta el total vigente en la evidencia final"
    assert f"{total.group(1)}/{total.group(1)}" in texto, (
        "la tabla de comprobación debe citar el total de la suite vigente"
    )


def test_documentos_no_cierran_reflexiones_ni_revision_humana():
    eft = (RAIZ / "docs" / "EFT_ISY0101_Informe.md").read_text(encoding="utf-8")
    assert "[NOMBRE: escribir aquí" in eft

    revision = (RAIZ / "docs" / "revision_humana_ep3.md").read_text(encoding="utf-8")
    assert revision.count("pendiente") >= 8
    assert "1,00 de fidelidad" not in revision
