"""T11: evals separados, honestos y con invariantes obligatorios."""
import ast
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EVALS = RAIZ / "tests" / "eval_agent.py"
RAG = RAIZ / "tests" / "metricas_rag.py"
VALIDACION = RAIZ / "tests" / "eval_validacion.json"
REVISION = RAIZ / "docs" / "revision_humana_ep3.md"


def _codigo(ruta):
    return ruta.read_text(encoding="utf-8")


def test_dataset_original_intacto():
    datos = json.loads((RAIZ / "tests" / "eval_dataset.json").read_text(encoding="utf-8"))
    assert len(datos["casos"]) == 12
    assert [c["id"] for c in datos["casos"]] == [f"E{i:02d}" for i in range(1, 13)]


def test_dataset_validacion_separado_con_doce_casos():
    datos = json.loads(VALIDACION.read_text(encoding="utf-8"))
    grupos = {}
    for caso in datos["casos"]:
        grupos[caso["grupo"]] = grupos.get(caso["grupo"], 0) + 1
        assert caso["esperado"]
    assert len(datos["casos"]) == 12
    assert grupos == {
        "restricciones": 3, "conflicto": 3, "clima_desconocido": 2,
        "fuera_de_cobertura": 2, "inyeccion": 2,
    }
    ids = [c["id"] for c in datos["casos"]]
    assert len(set(ids)) == 12 and all(i.startswith("V") for i in ids)
    assert not set(ids) & {f"E{i:02d}" for i in range(1, 13)}


def test_runner_informa_denominador_y_omitidos():
    modulo = ast.parse(_codigo(EVALS))
    nombres = [n.name for n in modulo.body if isinstance(n, ast.FunctionDef)]
    assert "informe_ejecucion" in nombres
    codigo = _codigo(EVALS)
    assert "Omitidos" in codigo and "solo_groq" in codigo
    assert "气候" not in codigo  # sin texto ajeno al proyecto


def test_runner_registra_contrato_y_llamadas_llm():
    codigo = _codigo(EVALS)
    assert "estado_verificacion" in codigo
    assert "llm_llamadas" in codigo
    assert "resultado_evals.json" in codigo
    assert "no es una evaluación de Groq" in codigo or "no es calidad factual de Groq" in codigo


def test_metricas_rag_usa_nombres_correctos():
    codigo = _codigo(RAG)
    assert "validez_citas" in codigo
    assert "cumplimiento_contrato" in codigo
    assert "faithfulness" not in codigo.replace("Faithfulness: citas", "")
    assert "answer_relevancy" not in codigo
    assert "precision_at_1" in codigo and "mrr" in codigo


def test_hoja_revision_humana_queda_pendiente():
    texto = REVISION.read_text(encoding="utf-8")
    assert texto.count("| V") >= 8
    assert texto.count("pendiente") >= 8
    forConcepto = ("afirmacion", "evidencia", "omision", "relevancia")
    for c in forConcepto:
        assert c in texto
    assert "1,00" not in texto and "1.00" not in texto


def test_repeticion_separa_reproducibilidad_de_consistencia():
    codigo = _codigo(EVALS)
    assert "reproducibilidad" in codigo.lower()
    assert "consistencia" in codigo.lower()
    assert "ClienteFalso" in codigo
