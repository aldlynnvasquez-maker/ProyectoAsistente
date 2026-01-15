from datetime import datetime

MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
]

def format_datetime_es(dt: datetime) -> str:
    """
    Formato A (clásico elegante):
    "19 de octubre de 2025 a las 7:00 pm"
    Acepta datetime naive (tu app guarda naive).
    """
    if not isinstance(dt, datetime):
        return str(dt)

    dia = dt.day
    mes = MESES_ES[dt.month - 1]
    anio = dt.year

    h = dt.hour
    m = dt.minute
    suf = "am"
    hh = h
    if h == 0:
        hh = 12
        suf = "am"
    elif 1 <= h < 12:
        hh = h
        suf = "am"
    elif h == 12:
        hh = 12
        suf = "pm"
    else:
        hh = h - 12
        suf = "pm"

    return f"{dia} de {mes} de {anio} a las {hh}:{m:02d} {suf}"
