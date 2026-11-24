from datetime import date, timedelta

from tools.guia_disponibilidad import cargar_roster


def test_roster_es_escaso_pero_ofrece_opciones_cercanas_y_variadas():
    hoy = date.today()
    limite = hoy + timedelta(days=30)
    for guia, datos in cargar_roster().items():
        fechas = [
            date.fromisoformat(dia)
            for valores in datos["disponibilidad"].values()
            for dia in valores
            if date.fromisoformat(dia) > hoy
        ]
        cercanas = [dia for dia in fechas if dia <= limite]
        assert len(cercanas) >= 3, guia
        assert len({dia.weekday() for dia in cercanas}) >= 2, guia
