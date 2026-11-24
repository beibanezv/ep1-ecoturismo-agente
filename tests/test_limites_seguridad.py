"""Límites globales y sesión de navegador: controles demostrables, no identidad."""
import pytest

from agent.seguridad import Limitador, LimitadorGlobal, id_sesion_navegador


class Reloj:
    def __init__(self, ahora=100.0):
        self.ahora = ahora

    def __call__(self):
        return self.ahora


def test_reloj_inyectable_en_limitador_por_clave():
    reloj = Reloj()
    limite = Limitador(limite=2, ventana=60, reloj=reloj)
    assert limite.permitir("S1:planificar")
    assert limite.permitir("S1:planificar")
    assert not limite.permitir("S1:planificar")
    reloj.ahora += 60
    assert limite.permitir("S1:planificar")


def test_limite_global_60_no_depende_de_la_etiqueta():
    reloj = Reloj()
    global_limite = LimitadorGlobal(reloj=reloj)
    for _ in range(60):
        assert global_limite.permitir("global")
    assert not global_limite.permitir("global")
    reloj.ahora += 60
    assert global_limite.permitir("global")


def test_rotar_100_etiquetas_no_burla_el_limite_global():
    reloj = Reloj()
    por_clave = Limitador(limite=100, reloj=reloj)
    global_limite = LimitadorGlobal(reloj=reloj)
    for numero in range(100):
        assert por_clave.permitir(f"rotada-{numero}:planificar")
    for numero in range(60):
        assert global_limite.permitir(f"rotada-{numero}:planificar")
    assert not global_limite.permitir("rotada-nueva:consultar")


def test_id_de_navegador_se_persiste_y_es_aleatorio():
    estado = {}
    primero = id_sesion_navegador(estado)
    assert len(primero) == 16
    assert id_sesion_navegador(estado) == primero
    otro = {}
    assert id_sesion_navegador(otro) != primero


def test_etiqueta_cli_no_es_identidad_del_navegador():
    uno = {"sesion_cli": "demo"}
    dos = {"sesion_cli": "demo"}
    assert id_sesion_navegador(uno) != id_sesion_navegador(dos)
