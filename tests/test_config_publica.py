import config_publica


def test_publico_por_defecto_es_false(monkeypatch):
    monkeypatch.delenv("ECOTURISMO_PUBLICO", raising=False)
    assert config_publica.es_publica() is False


def test_publico_con_variable(monkeypatch):
    monkeypatch.setenv("ECOTURISMO_PUBLICO", "true")
    assert config_publica.es_publica() is True
