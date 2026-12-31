"""La presentación al abrir: el logo aparece, una luz dibuja un anillo a su alrededor, entra el nombre letra por letra y
al final el botón Comenzar. Cada cuadro se compone en una sola imagen para que se vea suave."""
import ctypes
import time
import tkinter as tk
from tkinter import font as tkfont

from PIL import Image, ImageChops, ImageDraw, ImageTk

import estilo as e
from dibujo import PRIVADO, fuente
from estilo import px

ELEGANTES = ("Sitka Banner", "Palatino Linotype", "Constantia", "Georgia")  # la primera que haya; todas vienen con Windows
FRASE = "El software debería ser para todos, no solo para quienes pueden pagarlo"
LETRAS, BOTON, FIN = .75, 1.75, 2.4  # segundos en que entran las letras, el botón, y en que todo está en su lugar


def suave(x):
    """De 0 a 1 frenando al final."""
    return 1 - (1 - max(0, min(1, x))) ** 3


def con_animacion():
    """Windows permite apagar las animaciones: a quien las apagó se le muestra ya terminada."""
    si = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(si), 0)
    return bool(si.value)


class Presentacion(tk.Frame):
    def __init__(self, app, logo, al_comenzar):
        super().__init__(app, bg=e.FONDO, takefocus=1)
        self.al_comenzar, self.saliendo = al_comenzar, None
        self.W, self.H, self.L, self.cy = px(660), px(424), px(200), px(124)
        self.R = self.L // 2 + px(20)  # radio del anillo
        hay = set(tkfont.families(app))
        self.letra = next((f for f in ELEGANTES if f in hay), "Georgia")
        with Image.open(logo) as im:
            self.logo = im.convert("RGBa").resize((self.L * 2, self.L * 2), Image.LANCZOS)
        self._fondo()
        self._anillo()
        x, self.nombre = 0, []
        for c in "koy":
            im, ancho = self._texto(c, 74)
            self.nombre.append((im, x))
            x += ancho + px(20)
        x0 = (self.W - x + px(20)) // 2
        self.nombre = [(im, x0 + dx) for im, dx in self.nombre]
        self.lema, self.frase = self._texto("SOFTWARE DE LIBERTAD", 14, 5)[0], self._texto(FRASE, 17, .3)[0]
        self.foto = ImageTk.PhotoImage(Image.new("RGB", (self.W, self.H), e.FONDO), master=app)
        tk.Label(self, image=self.foto, bd=0, bg=e.FONDO).place(relx=.5, rely=.43, anchor="center")
        e.etiqueta(self, f"versión {e.VERSION}", "chico", e.TEXTO_3).place(relx=.5, rely=1, y=-px(18), anchor="s")
        self.boton = e.Boton(self, "Comenzar", None, self.comenzar, "primario", alto=46, ancho=190)
        for t in ("<Return>", "<space>", "<Escape>"):
            self.bind(t, lambda ev: self.comenzar())
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.focus_set()
        self.animada = con_animacion()
        self.desde = time.monotonic() - (0 if self.animada else FIN)
        self._pintar(0 if self.animada else FIN)

    def arrancar(self):
        """La animación empieza cuando la ventana ya se ve."""
        self.desde = time.monotonic() - (0 if self.animada else FIN)
        self._cuadro()

    # --- piezas ---
    def _fondo(self):
        """El color de la ventana con un resplandor muy leve detrás del logo, que se apaga antes de las orillas."""
        d = 2 * self.cy
        luz = Image.radial_gradient("L").point(lambda v: round(max(0, 1 - v / 126) ** 2 * (70 if e.TEMA == "Oscuro" else 46))).resize((d, d), Image.BICUBIC)
        self.base = Image.new("RGB", (self.W, self.H), e.FONDO)
        self.base.paste(e.ACENTO_T, ((self.W - d) // 2, 0), luz)

    def _anillo(self):
        k, n = 4, 2 * self.R + px(6)
        aro = Image.new("L", (n * k, n * k), 0)
        m = px(3) * k
        ImageDraw.Draw(aro).ellipse((m, m, n * k - m, n * k - m), outline=255, width=round(px(2) * k))
        self.aro = aro.resize((n, n), Image.LANCZOS)
        self.cola = Image.new("L", (n, n), 0)  # la luz: fuerte en la punta y se va apagando 150 grados hacia atrás
        d = ImageDraw.Draw(self.cola)
        for g in range(150):
            d.pieslice((-n, -n, 2 * n, 2 * n), -g - 91.5, -g - 90, fill=round(255 * (1 - g / 150) ** 1.8))

    def _texto(self, texto, tam, aire=0.0):
        """(mascara del texto con esa separación entre letras, ancho)."""
        f, tam, aire = fuente(self.letra), px(tam), aire * e.ESCALA
        g = [f.mapa.get(ord(c), 0) for c in texto]
        ancho = sum(f.ancho(x) * tam + aire for x in g) - aire
        im = Image.new("L", (round(ancho) + px(8), round(tam * 1.6)), 0)
        d, x, letra = ImageDraw.Draw(im), px(4), f.pil(tam)
        for n in g:
            d.text((x, tam * 1.1), chr(PRIVADO + n), font=letra, fill=255, anchor="ls")
            x += f.ancho(n) * tam + aire
        return im, round(ancho)

    # --- cuadro por cuadro ---
    def _pintar(self, t, visible=1.0):
        im, W = self.base.copy(), self.W
        tenue = lambda mascara, a: mascara if a >= 1 else mascara.point(lambda v: round(v * a))
        a = suave(t / .9)
        lado = round(self.L * (.86 + .14 * a))
        logo = self.logo.resize((lado, lado), Image.BILINEAR).convert("RGBA")
        im.paste(logo, ((W - lado) // 2, self.cy - lado // 2), tenue(logo.getchannel("A"), a))
        # el anillo: la luz lo va dibujando una vuelta y luego sigue girando despacio
        vuelta, n = suave((t - .25) / 1.5), self.aro.width
        punta = 360 * vuelta + 38 * max(0, t - .25)
        hecho = Image.new("L", (n, n), 0)
        if vuelta:
            ImageDraw.Draw(hecho).pieslice((-n, -n, 2 * n, 2 * n), -90, -90 + min(360, punta), fill=58)
            luz = self.cola.rotate(-punta, Image.BICUBIC)
            if vuelta < 1:  # la cola no se adelanta a donde empezó
                luz = ImageChops.multiply(luz, hecho.point(lambda v: 255 if v else 0))
            hecho = ImageChops.lighter(hecho, luz)
        im.paste(e.ACENTO_T, ((W - n) // 2, self.cy - n // 2), ImageChops.multiply(self.aro, hecho))
        for i, (letra, x) in enumerate(self.nombre):
            a = suave((t - LETRAS - .13 * i) / .7)
            im.paste(e.TEXTO, (x, px(242) + round(px(16) * (1 - a))), tenue(letra, a))
        for texto, y, inicio, color in ((self.lema, 349, 1.15, e.ACENTO_T), (self.frase, 383, 1.4, e.TEXTO_2)):
            a = suave((t - inicio) / .7)
            im.paste(color, ((W - texto.width) // 2, px(y) + round(px(8) * (1 - a))), tenue(texto, a))
        self.foto.paste(im if visible >= 1 else Image.blend(Image.new("RGB", im.size, e.FONDO), im, max(0, visible)))

    def _cuadro(self):
        t = time.monotonic() - self.desde
        if self.saliendo is not None:
            queda = 1 - (t - self.saliendo) / .22
            if queda <= 0 or not self.animada:
                return self._terminar()
            self._pintar(t, queda)
        else:
            if t >= BOTON:  # sube y se queda
                self.boton.place(relx=.5, rely=.43, y=self.H // 2 + px(18) + round(px(18) * (1 - suave((t - BOTON) / .5))), anchor="n")
            self._pintar(t)
            if not self.animada:
                return
        e.luego(self, 12 if t < FIN or self.saliendo is not None else 30, self._cuadro)

    def comenzar(self):
        if self.saliendo is None:
            self.saliendo = time.monotonic() - self.desde
            self.boton.destroy()
            if not self.animada:
                self._terminar()

    def _terminar(self):
        self.destroy()
        self.al_comenzar()
