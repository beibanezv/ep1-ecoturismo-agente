"""Tests operativos del endurecimiento OWASP (bloque 2)."""
from pathlib import Path

from agent.seguridad import Limitador, checksum_paquetes, verificar_corpus

RAIZ = Path(__file__).resolve().parents[1]


def test_limitador_bloquea_despues_del_limite():
    lim = Limitador(limite=2, ventana=60)
    assert lim.permitir("ana:planificar") is True
    assert lim.permitir("ana:planificar") is True
    assert lim.permitir("ana:planificar") is False
    assert lim.permitir("otro:planificar") is True


def test_checksum_detecta_modificacion(tmp_path):
    archivo = tmp_path / "PAQ-999.json"
    archivo.write_text('{"id":"PAQ-999"}', encoding="utf-8")
    esperado = checksum_paquetes(tmp_path)
    assert verificar_corpus(tmp_path, esperado) is True
    archivo.write_text('{"id":"PAQ-999","precio_clp":1}', encoding="utf-8")
    assert verificar_corpus(tmp_path, esperado) is False


def test_corpus_real_estable():
    esperado = (RAIZ / "data/internal/.checksum_paquetes").read_text().strip()
    assert verificar_corpus(RAIZ / "data/internal/paquetes", esperado) is True
