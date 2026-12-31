"""Mira la imagen de la plantilla para acomodar solo: encuentra los recuadros lisos donde van los números y los textos, y
los colores del diseño. Todo en % de la boleta."""
import colorsys

from PIL import Image, ImageChops

import estilo as e
from imagen import abrir

ANCHO = 700  # se trabaja en chico: es rápido y alcanza para líneas delgadas


class Mapa:
    """La imagen lista para buscar en ella."""

    def __init__(self, fondo):
        im = abrir(fondo)
        self.im = im.resize((ANCHO, max(1, round(ANCHO * im.height / im.width))), Image.BOX)
        self.W, self.H = self.im.size
        self._mascaras = {}

    def _obstaculos(self, color):
        """Blanco donde la imagen es distinta a ese color."""
        clave = tuple(v // 12 for v in color)
        if clave not in self._mascaras:
            r, g, b = ImageChops.difference(self.im, Image.new("RGB", self.im.size, color)).split()
            self._mascaras[clave] = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v > 44 else 0)
        return self._mascaras[clave]

    def recuadro(self, x, y, alto=3):
        """El espacio liso alrededor de un punto, [x0, y0, x1, y1], o None si ahí no hay. alto: grueso de la franja que debe
        quedar libre a los lados (para un texto, su altura)."""
        cx, cy = min(self.W - 1, max(0, round(x * self.W / 100))), min(self.H - 1, max(0, round(y * self.H / 100)))
        color = self.im.crop((max(0, cx - 2), max(0, cy - 2), cx + 3, cy + 3)).resize((1, 1), Image.BOX).getpixel((0, 0))
        m = self._obstaculos(color)
        if m.getpixel((cx, cy)):
            return None

        def a_lo_alto(x, medio):
            sup, inf = m.crop((x - medio, 0, x + medio, cy)).getbbox(), m.crop((x - medio, cy, x + medio, self.H)).getbbox()
            return sup[3] if sup else 0, cy + inf[1] if inf else self.H

        y0, y1 = a_lo_alto(cx, 3)
        cy = (y0 + y1) // 2  # a media altura del espacio, para no rozar sus orillas
        b = max(2, min(round(alto * self.H / 200), round((y1 - y0) * .38)))
        izq, der = m.crop((0, max(0, cy - b), cx, cy + b)).getbbox(), m.crop((cx, max(0, cy - b), self.W, cy + b)).getbbox()
        x0, x1 = izq[2] if izq else 0, cx + der[0] if der else self.W
        y0, y1 = a_lo_alto((x0 + x1) // 2, max(2, (x1 - x0) // 8))
        if x1 - x0 < self.W * .05 or y1 - y0 < self.H * .008:
            return None
        return [x0 * 100 / self.W, y0 * 100 / self.H, x1 * 100 / self.W, y1 * 100 / self.H]

    def recuadros(self, n):
        """Los n espacios lisos más grandes y parecidos entre sí, de arriba a abajo y de izquierda a derecha; o [] si no los hay."""
        area = lambda r: max(0, r[2] - r[0]) * max(0, r[3] - r[1])
        junto = lambda a, b: area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]) > .3 * min(area(a), area(b))
        vistos = []
        for j in range(1, 30):
            for i in range(1, 18):
                x, y = i * 100 / 18, j * 100 / 30
                cx, cy = round(x * self.W / 100), round(y * self.H / 100)
                if any(b - a > 40 for a, b in self.im.crop((cx - 6, cy - 6, cx + 7, cy + 7)).getextrema()) or any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in vistos):
                    continue  # ahí hay dibujo, o ya se encontró
                r = self.recuadro(x, y)
                if r and 12 <= r[2] - r[0] <= 80 and 8 <= r[3] - r[1] <= 80 and r[0] > 0 and r[1] > 0 and r[2] < 100 and r[3] < 100 and self._vacio(r):
                    vistos.append(r)
        distintos = []
        for r in sorted(vistos, key=area, reverse=True):
            if not any(junto(r, x) for x in distintos):
                distintos.append(r)
        # los recuadros de números son del mismo color; un hueco entre ellos puede medir igual, pero es de otro
        def parecidos(tope):
            tonos = [self._relleno(r) for r in distintos]
            return [[x for x, t in zip(distintos, tonos) if max(abs(i - j) for i, j in zip(c, t)) < tope] for c in tonos]
        sirven = lambda grupos: [g[:n] for g in grupos if len(g) >= n and area(g[n - 1]) >= .5 * area(g[0])]
        grupos = sirven(parecidos(5)) or sirven(parecidos(14)) or sirven([distintos])  # el fondo puede ser casi blanco
        if not grupos:
            return []
        elegidos = max(grupos, key=lambda g: sum(map(area, g)))
        elegidos.sort(key=lambda r: r[1])
        filas, res = [], []
        for r in elegidos:  # mismos renglones aunque no estén exactamente a la misma altura
            if filas and r[1] - filas[-1][0][1] < 12:
                filas[-1].append(r)
            else:
                filas.append([r])
        for f in filas:
            res += sorted(f)
        return res

    def _relleno(self, r):
        """El color de un recuadro, a media altura."""
        cx, cy = round((r[0] + r[2]) * self.W / 200), round((r[1] + r[3]) * self.H / 200)
        return self.im.crop((cx - 3, cy - 3, cx + 4, cy + 4)).resize((1, 1), Image.BOX).getpixel((0, 0))

    def _vacio(self, r):
        """¿Está liso por dentro? (no es un espacio entre dibujos)"""
        x0, y0, x1, y1 = (round(v * t / 100) for v, t in zip(r, (self.W, self.H) * 2))
        dx, dy = (x1 - x0) // 8, (y1 - y0) // 8
        color = self.im.getpixel(((x0 + x1) // 2, (y0 + y1) // 2))
        dentro = self._obstaculos(color).crop((x0 + dx, y0 + dy, x1 - dx, y1 - dy))
        return dentro.resize((1, 1), Image.BOX).getpixel((0, 0)) < 8

    def color(self, x, y):
        """El color de la plantilla en ese punto."""
        cx, cy = min(self.W - 1, max(0, round(x * self.W / 100))), min(self.H - 1, max(0, round(y * self.H / 100)))
        return "#%02X%02X%02X" % self.im.getpixel((cx, cy))

    def tinta(self, r):
        """El tono oscuro del diseño alrededor de un recuadro, para sus números. Negro si ahí no hay color."""
        x0, y0, x1, y1 = (round(v * t / 100) for v, t in zip(r, (self.W, self.H) * 2))
        dx, dy = round((x1 - x0) * .12), round((y1 - y0) * .12)
        im = self.im.copy()
        im.paste("white", (x0 + dx, y0 + dy, x1 - dx, y1 - dy))
        return next(iter(self.colores(1, im.crop((max(0, x0 - dx), max(0, y0 - dy), min(self.W, x1 + dx), min(self.H, y1 + dy))))), "#000000")

    def colores(self, n=4, im=None):
        """Los colores principales del diseño, cada uno con su tono oscuro, que es el que se lee bien en números y textos."""
        chica = (im or self.im).resize((80, 110), Image.BOX).quantize(64).convert("RGB")
        grupos = []  # [tono, peso total, (peso, color más representativo)]
        for cuantos, (r, g, b) in chica.getcolors(80 * 110):
            h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if s < .3 or not .1 < l < .85:
                continue
            peso = cuantos * s * (1 - abs(l - .4))
            grupo = next((x for x in grupos if min(abs(h - x[0]), 1 - abs(h - x[0])) < .06), None)
            if not grupo:
                grupos.append([h, peso, (peso, h, l, s)])
            else:
                grupo[1] += peso
                grupo[2] = max(grupo[2], (peso, h, l, s))
        a_hex = lambda h, l, s: "#%02X%02X%02X" % tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, l, s))
        res = []
        for _, _, (_, h, l, s) in sorted(grupos, key=lambda x: -x[1])[:n]:
            oscuro = l
            while e.contraste(a_hex(h, oscuro, max(s, .8)), "#FFFFFF") < 12:
                oscuro -= .01
            res.append(a_hex(h, oscuro, max(s, .8)))
            if e.contraste(a_hex(h, l, s), "#FFFFFF") < 9:  # si ya es oscuro, sería casi el mismo
                res.append(a_hex(h, l, s))
        return list(dict.fromkeys(res))


def repartir(r, n, tam, ancho_alto):
    """El cuadro para que n números queden parejos dentro del recuadro r, y el tamaño de letra que cabe.
    tam: el tamaño de letra que se quisiera (% del ancho). ancho_alto: ancho / alto de la boleta.
    Los números se imprimen en (j+1)/(n+1) del cuadro, así que el cuadro sale un poco del recuadro para aprovecharlo bien."""
    alto = r[3] - r[1]
    cifra = lambda t: .69 * t * ancho_alto  # lo que mide de alto un número, en % del alto de la boleta
    hueco = lambda t: (alto - n * cifra(t)) / (n - 1 + 2 * 1.1)  # espacio entre números; arriba y abajo, un poco más
    while hueco(tam) < .22 * cifra(tam) and tam > 1:
        tam = round(tam - .1, 1)
    primero = r[1] + 1.1 * hueco(tam) + cifra(tam) / 2
    paso = cifra(tam) + hueco(tam)
    if n == 1:
        return [round(r[0], 2), round(r[1], 2), round(r[2], 2), round(r[3], 2)], tam
    return [round(r[0], 2), round(primero - paso, 2), round(r[2], 2), round(primero + n * paso, 2)], tam
