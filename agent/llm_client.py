"""Interfaz intercambiable de LLM (D1): ClienteGroq por defecto, ClienteFalso para dev/tests sin cuota."""
import os
import json
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env", override=True)

MODELO_DEFECTO = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MODELO_RAPIDO = os.getenv("GROQ_MODEL_FAST", "openai/gpt-oss-20b")


@dataclass
class RespuestaLLM:
    texto: str
    modelo: str
    tokens_entrada: int | None = None
    tokens_salida: int | None = None


class ClienteLLM:
    def completar(self, sistema: str, usuario: str, on_chunk=None) -> RespuestaLLM:
        raise NotImplementedError


class ClienteGroq(ClienteLLM):
    """Groq via SDK crudo; reasoning_effort='low' (convencion del curso para gpt-oss)."""

    def __init__(self, modelo: str = "", usar_modelo_rapido: bool = False):
        self.modelo = modelo or (MODELO_RAPIDO if usar_modelo_rapido else MODELO_DEFECTO)
        self._cliente = None

    def _obtener_cliente(self):
        if self._cliente is None:
            from groq import Groq

            self._cliente = Groq()
        return self._cliente

    def completar(self, sistema: str, usuario: str, on_chunk=None) -> RespuestaLLM:
        kwargs = {}
        if on_chunk is not None:
            kwargs["stream"] = True
        r = self._obtener_cliente().chat.completions.create(
            model=self.modelo,
            messages=[
                {"role": "system", "content": sistema},
                {"role": "user", "content": usuario},
            ],
            temperature=0.2,
            max_completion_tokens=1024,
            reasoning_effort="low",
            **kwargs,
        )
        texto = ""
        if on_chunk is not None:
            for evento in r:
                delta = evento.choices[0].delta.content
                if delta:
                    texto += delta
                    on_chunk(delta)
        else:
            texto = r.choices[0].message.content
        uso = getattr(r, "usage", None)
        return RespuestaLLM(
            texto=texto.strip(),
            modelo=self.modelo,
            tokens_entrada=uso.prompt_tokens if uso else None,
            tokens_salida=uso.completion_tokens if uso else None,
        )


class ClienteFalso(ClienteLLM):
    """Determinista: cita los fragmentos [F#] y herramientas [T#] del prompt. Sin red, sin cuota."""

    def __init__(self, modelo: str = "cliente-falso"):
        self.modelo = modelo

    def completar(self, sistema: str, usuario: str, on_chunk=None) -> RespuestaLLM:
        from agent.prompts import SISTEMA_ALCANCE, SISTEMA_ASESOR

        marcadores = re.findall(r"\[(?:F|T)\d+\]", usuario)
        unicos = sorted(set(marcadores), key=lambda m: (m[1], int(m[2:-1])))
        if sistema == SISTEMA_ALCANCE:
            if "Tipo de turno: fuera_de_dominio" in usuario:
                texto = "Le ayudo con ecoturismo en el sur de Chile: kayak, trekking, ciclismo o fauna. ¿Qué tipo de paseo le interesa?"
            elif re.search(r"\bgracias\b", usuario, re.IGNORECASE):
                texto = "¡Con mucho gusto! Si necesita algo más para su paseo, aquí estoy."
            elif re.search(r"\b(chao|adiós|adios|hasta luego|nos vemos)\b", usuario, re.IGNORECASE):
                texto = "¡Hasta luego! Que disfrute su paseo."
            else:
                texto = "¡Hola! Puedo orientarle sobre paseos por el sur de Chile. ¿Qué le gustaría hacer?"
            texto = "(respuesta simulada) " + texto
        elif sistema == SISTEMA_ASESOR:
            texto = json.dumps({"texto": (
                "(respuesta simulada) Puedo orientarle sobre paseos del catálogo: "
                "kayak, caminatas y observación de fauna. "
                "¿Busca algo tranquilo o una experiencia más activa?"
            ), "paquete_id": None, "fecha": None}, ensure_ascii=False)
        elif unicos:
            texto = (
                "(respuesta simulada) Itinerario propuesto a partir del contexto recuperado: "
                f"recomiendo la alternativa descrita en {unicos[0]}. {' '.join(unicos)}"
            )
        else:
            texto = "(respuesta simulada) No tengo informacion suficiente en la base de conocimiento interna."
        if on_chunk is not None:
            for palabra in texto.split(" "):
                on_chunk(palabra + " ")
        return RespuestaLLM(texto=texto, modelo=self.modelo)


class ClienteLangChain(ClienteLLM):
    """Mismo contrato, via langchain-groq (lazy import; tracing LangSmith si hay key)."""

    def __init__(self, modelo: str = "", usar_modelo_rapido: bool = False):
        self.modelo = modelo or (MODELO_RAPIDO if usar_modelo_rapido else MODELO_DEFECTO)

    def completar(self, sistema: str, usuario: str, on_chunk=None) -> RespuestaLLM:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_groq import ChatGroq

        try:
            from agent.observabilidad import init_langsmith
            init_langsmith()
        except ImportError:
            pass
        chat = ChatGroq(model=self.modelo, temperature=0.2, max_tokens=1024, streaming=on_chunk is not None)
        if on_chunk is not None:
            texto = ""
            for trozo in chat.stream([SystemMessage(content=sistema), HumanMessage(content=usuario)]):
                parte = str(trozo.content)
                if parte:
                    texto += parte
                    on_chunk(parte)
        else:
            r = chat.invoke([SystemMessage(content=sistema), HumanMessage(content=usuario)])
            texto = str(r.content)
        return RespuestaLLM(texto=texto.strip(), modelo=self.modelo)
