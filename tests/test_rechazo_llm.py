"""El veto de la regla 3 no debe anular un paquete que el propio texto recomienda."""
from agent.prompts import FRASE_SIN_DATOS
from agent.reasoning_loop import _rechazo_del_texto


def test_cita_del_paquete_no_es_veto():
    texto = f"{FRASE_SIN_DATOS}; sin embargo PAQ‑001 cumple la temporada"
    assert _rechazo_del_texto(texto, "PAQ-001") is False


def test_veto_real_sin_paquete_si_es_veto():
    texto = f"{FRASE_SIN_DATOS}: solo PAQ-007 esta fuera de temporada"
    assert _rechazo_del_texto(texto, None) is True


def test_marcador_de_cobertura_siempre_veta():
    texto = "[SIN_COBERTURA]: no cubrimos esa zona"
    assert _rechazo_del_texto(texto, "PAQ-001") is True
