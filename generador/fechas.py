"""Fechas escritas como sea (4/1, 4 ene, lunes, mañana...) y la que le toca a cada estilo según su nombre."""
import re
import unicodedata
from datetime import date, timedelta

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def _simple(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


_DIAS, _MES = [_simple(d) for d in DIAS], r"(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)[a-z]*"


def _armar(d, m, a, hoy):
    """Sin año se toma la próxima vez que llegue ese día."""
    if a:
        return date(int(a) + (2000 if int(a) < 100 else 0), m, d)
    f = date(hoy.year, m, d)
    return f if f >= hoy else date(hoy.year + 1, m, d)


def leer(texto, hoy=None) -> date:
    """La fecha de un texto: 04/01/2027, 4-1-27, 4/1, 040127, 4 ene, 4 de enero, lunes, hoy, mañana."""
    hoy, t = hoy or date.today(), _simple(texto).strip()
    try:
        if t in ("hoy", "manana", "pasado manana"):
            return hoy + timedelta(("hoy", "manana", "pasado manana").index(t))
        dia = next((i for i, d in enumerate(_DIAS) if len(t) >= 3 and d.startswith(t)), None)
        if dia is not None:
            return proximo(dia, hoy)
        if m := re.fullmatch(r"(\d{1,2})[/\-. ]+(\d{1,2})(?:[/\-. ]+(\d{4}|\d{2}))?", t) or re.fullmatch(r"(\d\d)(\d\d)(\d{4}|\d{2})", t):
            return _armar(int(m[1]), int(m[2]), m[3], hoy)
        if m := re.fullmatch(rf"(?:[a-z]+ )?(\d{{1,2}})[ \-/]*(?:de )?{_MES}(?:[ \-/]*(?:del? )?(\d{{4}}|\d{{2}}))?", t):
            return _armar(int(m[1]), next(i for i, x in enumerate(MESES, 1) if x.startswith(m[2])), m[3], hoy)
    except ValueError:
        raise ValueError("Esa fecha no existe en el calendario") from None
    raise ValueError("No entendí la fecha. Escríbala como 04/01/2027")


def proximo(dia, hoy=None) -> date:
    """El siguiente lunes (0), martes (1)... sin contar hoy."""
    hoy = hoy or date.today()
    return hoy + timedelta((dia - hoy.weekday() - 1) % 7 + 1)


def dia_en(nombre):
    """El día de la semana que dice un nombre ("LUNES centro" es 0), o None si no dice uno solo."""
    dichos = {i for i, d in enumerate(_DIAS) if re.search(rf"\b{d}\b", _simple(nombre))}
    return dichos.pop() if len(dichos) == 1 else None


def sugerida(nombre, dia=None, hoy=None):
    """La fecha que le toca a un estilo: la que dice su nombre ("30 diciembre") o el próximo día de la semana. None si no dice."""
    hoy = hoy or date.today()
    if m := re.search(rf"\b(\d{{1,2}})[ \-]*(?:de )?{_MES}\b", _simple(nombre)):
        try:
            return leer(m[0], hoy)
        except ValueError:
            pass
    dia = dia_en(nombre) if dia is None else dia
    return None if dia is None else proximo(dia, hoy)


def larga(f):
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]} de {f.year}"


def corta(f):
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]}"


def cuando(f, hoy=None):
    n = (f - (hoy or date.today())).days
    return {0: "hoy", 1: "mañana", -1: "ayer"}.get(n) or (f"en {n} días" if n > 0 else f"hace {-n} días")
