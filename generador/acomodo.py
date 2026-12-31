"""Dónde va cada cosa en la boleta: medir, mover y centrar en los recuadros de la imagen. Lo usan el editor y «Agregar
imágenes», que acomoda sola cada imagen nueva."""
import colorsys
import copy
import re
from pathlib import Path

import dibujo
import estilo as e
import fechas
import perfiles
from impresion import CAMPOS, cargar_layout, completar, con_cuadros, estilo_de, ruta_layout
from imagen import abrir
from recuadros import Mapa, repartir

NOMBRES = {"codigo": "Número de serie", "fecha": "Fecha", "telefono": "Teléfono", "rifa": "Nombre de la rifa", "caducidad": "Caducidad"}


class Acomodo:
    """Necesita: lay (el acomodo), fondo, boleta (con qué se llena) y W, H (la medida de la imagen, en lo que sea).
    Un elemento se nombra ("caja", 0), ("campo", "telefono"), ("libre", 0) o ("qr", None)."""
    _mapa = None

    def __init__(self, lay, fondo, boleta):
        self.lay, self.fondo, self.boleta = lay, fondo, boleta
        self.W, self.H = abrir(fondo).size

    def _letra(self, sel):
        """Letra, tamaño y color de un elemento."""
        return (self.lay["numeros"] if sel[0] == "caja" else estilo_de(self.lay, sel[1]) if sel[0] == "campo"
                else {**self.lay["textos"], **self.lay["libres"][sel[1]]} if sel[0] == "libre" else self.lay["qr"])

    def _texto(self, sel):
        return (self.boleta.get(sel[1]) or NOMBRES[sel[1]]) if sel[0] == "campo" else self.lay["libres"][sel[1]].get("texto") or "Escriba el texto"

    def _objeto(self, sel):
        """El diccionario donde se guarda la letra de un elemento."""
        if sel[0] == "campo":
            est = self.lay["estilos"]
            est[sel[1]] = {**self.lay["textos"], **est.get(sel[1], {})}
            return est[sel[1]]
        return {"caja": self.lay["numeros"], "qr": self.lay["qr"]}.get(sel[0]) or self.lay["libres"][sel[1]]

    def rect(self, sel):
        """El lugar de un elemento en % de la boleta: [x0, y0, x1, y1]."""
        tipo, k = sel
        if tipo == "caja":
            return list(self.lay["cajas"][k])
        r = self.W / self.H
        if tipo == "qr":
            q = self.lay["qr"]
            return [q["x"], q["y"], q["x"] + q["tamano"], q["y"] + q["tamano"] * r]
        x, y = self.lay["campos"][k] if tipo == "campo" else (self.lay["libres"][k]["x"], self.lay["libres"][k]["y"])
        w, h = dibujo.medida(self._letra(sel), self._texto(sel), 100)
        return [x - w / 2, y - h * r, x + w / 2, y]

    def _en(self, sel, x0, y0, x1=None, y1=None):
        """Pone un elemento con su esquina de arriba a la izquierda en x0, y0 (y su otra esquina en x1, y1 si es un cuadro)."""
        tipo, k = sel
        a = self.rect(sel)
        if tipo == "caja":
            x1, y1 = x0 + a[2] - a[0] if x1 is None else x1, y0 + a[3] - a[1] if y1 is None else y1
            self.lay["cajas"][k] = [round(v, 2) for v in (x0, y0, x1, y1)]
        elif tipo == "qr":
            self.lay["qr"].update(x=round(x0, 2), y=round(y0, 2))
        else:
            punto = [round(x0 + (a[2] - a[0]) / 2, 2), round(y0 + a[3] - a[1], 2)]
            if tipo == "campo":
                self.lay["campos"][k] = punto
            else:
                self.lay["libres"][k].update(x=punto[0], y=punto[1])

    @property
    def mapa(self):
        if not self._mapa:
            self._mapa = Mapa(self.fondo)
        return self._mapa

    def _al_recuadro(self, sel, recuadro=None, tam=None):
        """Centra un elemento en el recuadro de la imagen donde está. False si ahí no hay uno."""
        r = self.rect(sel)
        cx, cy, letra, prop = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, self._letra(sel), self.W / self.H
        if sel[0] == "caja":
            s = recuadro or self.mapa.recuadro(cx, cy)
            if not s:
                return False
            self.lay["cajas"][sel[1]], _ = repartir(s, len(self.boleta["grupos"][sel[1]]), tam or letra["tamano"], prop)
            return True
        s = self.mapa.recuadro(cx, cy, letra["tamano"] * .7 * prop if sel[0] != "qr" else 6)
        alto = r[3] - r[1]
        if not s or s[3] - s[1] > 5 * alto:
            return False  # está en un espacio muy grande: su lugar es a gusto
        if sel[0] != "qr" and r[2] - r[0] > .92 * (s[2] - s[0]):  # queda apretado: se achica
            self._objeto(sel)["tamano"] = round(letra["tamano"] * .9 * (s[2] - s[0]) / (r[2] - r[0]), 1)
            r = self.rect(sel)
        self._en(sel, (s[0] + s[2] - (r[2] - r[0])) / 2, (s[1] + s[3] - (r[3] - r[1])) / 2)
        return True

    def centrar_todo(self):
        """Los números, el teléfono, la fecha... cada uno en su recuadro. Devuelve cuántos cuadros y cuántos textos centró."""
        cajas = self.lay["cajas"]
        encontrados = self.mapa.recuadros(len(cajas)) if len(cajas) > 1 else []
        if encontrados:
            self.lay["numeros"]["tamano"] = min(repartir(r, len(g), self.lay["numeros"]["tamano"], self.W / self.H)[1] for r, g in zip(encontrados, self.boleta["grupos"]))
        return (sum(self._al_recuadro(("caja", i), encontrados[i] if encontrados else None) for i in range(len(cajas))),
                sum(self._al_recuadro(("campo", k)) for k in CAMPOS if self.lay["campos"].get(k)))


# --- imágenes nuevas --------------------------------------------------------------------------------------------------
def nombrar(rutas, carpeta):
    """Un nombre corto para cada imagen: el día si lo dice ("Eco2_01_Lunes_Azul" es LUNES) o lo que la distingue de las demás."""
    limpios = [re.sub(r"[_\s]+", " ", Path(r).stem).strip() for r in rutas]
    dias = [fechas.dia_en(t) for t in limpios]
    sin_dia = [set(t.lower().split()) for t, d in zip(limpios, dias) if d is None]
    comunes = set.intersection(*sin_dia) if len(sin_dia) > 1 else set()
    res = []
    for t, dia in zip(limpios, dias):
        corto = fechas.DIAS[dia].upper() if dia is not None else ""
        if not corto or dias.count(dia) > 1 or perfiles.existe(perfiles.unir(carpeta, corto)):
            corto = t if dia is not None else " ".join(p for p in t.split() if p.lower() not in comunes)
            if not fechas.sugerida(corto):  # "30 diciembre" sí lleva su número
                corto = re.sub(r"^\d{1,2}[ .\-]+(?=.*[^\W\d])", "", corto)
        res.append(corto if re.search(r"[^\W\d]", corto) else t)
    return res


_vistos = {}  # los recuadros de cada imagen, para no buscarlos otra vez


def _recuadros(fondo, n):
    clave = (str(fondo), Path(fondo).stat().st_mtime_ns, n)
    if clave not in _vistos:
        _vistos[clave] = Mapa(fondo).recuadros(n)
    return _vistos[clave]


def _hermano(fondo, n, conocidos):
    """El acomodo de otra imagen con los recuadros en el mismo lugar (otro color del mismo diseño), o None."""
    mios = _recuadros(fondo, n) if n > 1 else []
    for otra, lay in conocidos if mios else ():
        try:
            suyos = _recuadros(otra, n)
        except (ValueError, OSError):
            continue
        dentro = lambda c: any(r[0] < (c[0] + c[2]) / 2 < r[2] and r[1] < (c[1] + c[3]) / 2 < r[3] for r in suyos)  # si está mal acomodada, no
        if len(lay["cajas"]) == n and suyos and all(map(dentro, lay["cajas"])) and all(abs(a - b) < 2.5 for r, s in zip(mios, suyos) for a, b in zip(r, s)):
            return copy.deepcopy(lay)


def entintar(lay, color):
    """Cambia los colores oscuros del acomodo por el de otro diseño. El negro, el blanco y los claros se quedan."""
    for letra in (lay["numeros"], lay["textos"], *lay["estilos"].values(), *lay["libres"]):
        c = letra.get("color", "#000000")
        s = colorsys.rgb_to_hls(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))[2]
        if s > .15 and e.contraste(c, "#FFFFFF") >= 4.5:
            letra["color"] = color


def acomodar_imagen(fondo, boleta, conocidos, base):
    """El acomodo para una imagen nueva: el que se guardó junto a ella, el de una hermana, o uno buscando sus recuadros.
    conocidos: [(imagen, acomodo)]. Devuelve (acomodo, si quedó en su lugar)."""
    n = len(boleta["grupos"])
    if ruta_layout(fondo).exists():
        try:
            return con_cuadros(cargar_layout(fondo), n), True
        except (ValueError, OSError, TypeError, AttributeError):
            pass  # hay un .json con ese nombre que no es un acomodo
    lay = _hermano(fondo, n, conocidos)
    seguro = bool(lay)
    if not lay:
        a = Acomodo(con_cuadros(completar(base), n), fondo, boleta)
        cuadros, textos = a.centrar_todo()
        seguro, lay = cuadros == n and textos == sum(bool(v) for v in a.lay["campos"].values()), a.lay
    entintar(lay, Mapa(fondo).tinta(lay["cajas"][0]))
    return lay, seguro
