from datetime import date

from tools.alternativas_chat import extraer_fecha


def test_extrae_fecha_en_espanol_con_anio():
    assert extraer_fecha("quiero para el 1 de diciembre de 2026") == "2026-12-01"
    assert extraer_fecha("te estoy diciendo que quiero para 1 de diciembre de 2026") == "2026-12-01"


def test_extrae_iso_y_barra():
    assert extraer_fecha("para el 2026-12-01") == "2026-12-01"
    assert extraer_fecha("para el 01/12/2026") == "2026-12-01"


def test_sin_anio_usa_el_anio_de_referencia():
    assert extraer_fecha("el 9 de enero", hoy=date(2026, 11, 24)) == "2026-01-09"
    assert extraer_fecha("el 9 de enero", hoy=date(2027, 11, 24)) == "2027-01-09"


def test_no_confunde_mes_solo_con_fecha():
    assert extraer_fecha("¿qué fechas tienes en diciembre?") is None
    assert extraer_fecha("la segunda opción") is None
