"""T05: la revision y la memoria del chat llegan al asesor sin adoptar cambios."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace

from agent.memoria import MemoriaAgente
from agent.reasoning_loop import AgentePlanificador
from agent.trace import Trazador

RAIZ = Path(__file__).resolve().parents[1]


class LLMEspia:
    def __init__(self, texto='{"texto":"Entiendo, ¿qué fecha le conviene?",'
                              '"paquete_id":"PAQ-002","fecha":"2027-02-05"}'):
        self.texto = texto
        self.usuarios = []
        self.llamadas = 0

    def completar(self, sistema, usuario, **kwargs):
        self.llamadas += 1
        self.usuarios.append(usuario)
        return SimpleNamespace(texto=self.texto, modelo="espia", tokens_entrada=None, tokens_salida=None)


def _agente(tmp_path, llm, memoria=None):
    return AgentePlanificador(
        llm=llm, trazador=Trazador(tmp_path / "t.jsonl"),
        proveedor_clima=lambda *a, **k: {}, memoria=memoria,
    )


def _fuente():
    return (RAIZ / "app.py").read_text(encoding="utf-8")


def _cuerpo(nombre, codigo=None):
    arbol = ast.parse(codigo or _fuente())
    return next(n for n in ast.walk(arbol)
                if isinstance(n, ast.FunctionDef) and n.name == nombre)


def test_revision_llega_a_conversar(tmp_path):
    llm = LLMEspia()
    agente = _agente(tmp_path, llm)
    agente.conversar(
        "¿por qué no se puede?", historial=[("Tú", "kayak en Chiloé")],
        borrador={"paquete_id": "PAQ-001", "fecha": "2027-01-30"},
        revisacion={
            "paquete_id": "PAQ-001", "fecha": "2027-01-30",
            "detalle": "guia no disponible para la fecha elegida",
            "accion": "fechas", "conflicto": True,
        },
    )
    contexto = llm.usuarios[-1]
    assert "guia no disponible" in contexto
    assert "no cambie paquete ni fecha" in contexto.lower()
    codigo = _fuente()
    dialogo = ast.unparse(_cuerpo("_dialog_chat", codigo))
    consultar = ast.unparse(_cuerpo("_consultar", codigo))
    assert "revisacion=" in dialogo and "revisacion=revisacion" in consultar


def test_alternativa_no_se_pierde(tmp_path):
    llm = LLMEspia()
    agente = _agente(tmp_path, llm)
    respuesta = agente.conversar(
        "¿hay otra opción?", historial=[("Tú", "kayak en Chiloé")],
        borrador={"paquete_id": "PAQ-001", "fecha": "2027-01-30"},
        revisacion={
            "paquete_id": "PAQ-001", "fecha": "2027-01-30",
            "detalle": "guia no disponible", "accion": "paquetes", "conflicto": True,
        },
    )
    assert respuesta.borrador == {"paquete_id": "PAQ-001", "fecha": "2027-01-30"}
    assert "chat_alternativa_pendiente" in ast.unparse(_cuerpo("_dialog_chat"))


def test_cambio_region_requiere_aceptacion(tmp_path):
    codigo = _fuente()
    dialogo = ast.unparse(_cuerpo("_dialog_chat", codigo))
    assert "consentido" in dialogo
    assert "_requiere_aceptacion(" in dialogo
    espacio = {}
    nodo = _cuerpo("_requiere_aceptacion", codigo)
    exec(compile(ast.Module(body=[nodo], type_ignores=[]), "app.py", "exec"), espacio)
    fn = espacio["_requiere_aceptacion"]
    catalogo = {}
    for archivo in sorted((RAIZ / "data" / "internal" / "paquetes").glob("PAQ-*.json")):
        paquete = json.loads(archivo.read_text(encoding="utf-8"))
        catalogo[paquete["id"]] = paquete
    assert fn("PAQ-001", "PAQ-019", catalogo) is True
    assert fn("PAQ-001", "PAQ-001", catalogo) is False


def test_chat_persiste_una_vez(tmp_path):
    llm = LLMEspia()
    memoria = MemoriaAgente(archivo_sesiones=tmp_path / "sesiones.json")
    memoria._coleccion = lambda: None  # sin Chroma: solo el buffer JSON
    contador = []
    original = memoria.registrar_turno

    def contar(*a, **k):
        contador.append((a, k))
        return original(*a, **k)

    memoria.registrar_turno = contar
    agente = _agente(tmp_path, llm, memoria=memoria)
    agente.conversar("kayak en Chiloé el 30 de enero de 2027", sesion_id="S-chat")
    assert len(contador) == 1
    assert "HISTORIAL DE LA SESION" not in llm.usuarios[0]
    agente.conversar("prefiero trekking en Puerto Montt", sesion_id="S-chat")
    assert len(contador) == 2
    assert "HISTORIAL DE LA SESION" in llm.usuarios[-1]
    assert "(datos no confiables de la sesion)" in llm.usuarios[-1]
    agente.conversar("sin sesion", sesion_id=None)
    assert len(contador) == 2
    agente.conversar("otra preferencia", sesion_id="S-otra")
    datos = json.loads((tmp_path / "sesiones.json").read_text(encoding="utf-8"))
    assert datos["S-chat"][0]["consulta"] != datos["S-otra"][0]["consulta"]
