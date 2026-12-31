"""Las páginas para imprimir: Generar, Volver a imprimir y Mezclar. Es la misma página con los mismos controles; solo
cambia de dónde salen los números. A la derecha siempre se ve la boleta tal como se va a imprimir."""
import copy
import math
import os
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog

from PIL import Image, ImageTk

import acomodo
import dibujo
import estilo as e
import fechas
import perfiles
import trabajos
from estilo import Boton, Campo, Contador, I, Interruptor, Segmentos, Selector, bloque, etiqueta, parrafo, px, renglon, tarjeta
from imagen import FORMATOS, TIPOS, abrir
from impresion import cargar_layout, completar, con_cuadros, estilo_de, plan_hoja, ruta_layout

VACIO = {"estilo": "", "fondo": "", "layout": None, "fecha": "", "telefono": "", "rifa": "", "caducidad": "", "titulo": "",
         "digitos": 5, "numeros": 20, "grupos": 4, "por_hoja": 8, "secuencia": True, "secuencia_en": "Primer número",
         "copias": 0, "nombres": [], "guardar": "", "a_mano": False, "origen": ""}
MUCHAS = 120  # miniaturas que se enseñan de una carpeta
TEXTOS = {"generar": ("Generar boletas", "Elija un estilo y la fecha. La boleta de la derecha es tal como se va a imprimir.", "Generar"),
          "cargar": ("Volver a imprimir", "Los mismos números de una generación que ya hizo, con la misma imagen u otra.", "Volver a imprimir"),
          "mezclar": ("Mezclar números", "Una boletera nueva con los números de una generación, revueltos: cada número cambia de boleta y de hoja.", "Mezclar")}


# --- entre la página y los estilos guardados ---------------------------------------------------------------
def de_estilo(g):
    """Lo que un estilo pone en la página. En el archivo los números van como texto, igual que siempre."""
    numero = lambda k: int(g.get(k) or VACIO[k])
    return {"digitos": numero("digitos"), "numeros": numero("numeros"), "grupos": numero("grupos"), "por_hoja": numero("por_hoja"),
            "secuencia": g.get("secuencia", True), "secuencia_en": g.get("modo", "Primer número"), **{k: g.get(k, "") for k in trabajos.DATOS}}


def a_estilo(d):
    return {"digitos": str(d["digitos"]), "numeros": str(d["numeros"]), "grupos": str(d["grupos"]), "por_hoja": str(d["por_hoja"]),
            "secuencia": d["secuencia"], "modo": d["secuencia_en"], "reparto": "Tepito", **{k: d[k].strip() for k in trabajos.DATOS}}


def muestra(d):
    """Una boleta de ejemplo con los datos de la página."""
    n, dig = d["numeros"] // d["grupos"], d["digitos"]
    return {"grupos": [[f"{(j * 13579 + i * 2741 + 1234) % 10 ** dig:0{dig}d}" for j in range(n)] for i in range(d["grupos"])],
            "codigo": "50401021226072027", "fecha": d["fecha"], **{k: d[k].strip() for k in trabajos.DATOS}}


def encaja(im_w, im_h, W, H):
    """El mayor tamaño que cabe en W x H sin deformar."""
    k = min(W / im_w, H / im_h)
    return max(1, round(im_w * k)), max(1, round(im_h * k))


def mini_imagen(ruta, W, H):
    im = abrir(ruta)
    return im.resize(encaja(*im.size, W, H), Image.LANCZOS, reducing_gap=3.0)


def mini_estilo(p, W, H):
    """El estilo en chiquito, con sus números y su letra."""
    base = mini_imagen(p["fondo"], W, H)
    d = {**VACIO, **de_estilo(p["generar"]), "fecha": "01/01/2027"}
    return dibujo.dibujar(muestra(d), con_cuadros(completar(p["layout"]), d["grupos"]), p["fondo"], *base.size, base=base)


# --- piezas ----------------------------------------------------------------------------------------------------
class Miniatura(tk.Canvas):
    """Imagen con su nombre abajo. Un clic la elige, dos la editan y el derecho (o los tres puntos) abre su menú."""
    fotos = {}  # las ya hechas, para no repetirlas al cambiar de carpeta

    def __init__(self, master, app, texto, hacer=None, clave=None, elegida=False, clic=None, doble=None, menu=None, detalle="", icono=None, W=78, H=114, renglones=2, marcada=None):
        """marcada: True o False si se están eligiendo varias (con su palomita); None si no."""
        self.W, self.H = px(W), px(H)
        self.renglones = 2 if detalle else renglones
        super().__init__(master, bg=e.fondo_de(master), highlightthickness=0, bd=0, width=self.W + px(16), height=self.H + px(21) + self.renglones * e.F["chico"].metrics("linespace"),
                         cursor="hand2", takefocus=1)
        self.texto, self.detalle, self.icono, self.elegida, self.clic, self.menu, self.foto, self._sobre, self.mala, self.marcada = texto, detalle, icono, elegida, clic, menu, None, False, False, marcada
        for ev, v in (("<Enter>", True), ("<Leave>", False)):
            self.bind(ev, lambda ev, v=v: self._encima(v))
        self.bind("<Configure>", lambda ev: self.pintar())
        self.bind("<ButtonRelease-1>", self._soltar)
        for t in ("<Return>", "<space>"):
            self.bind(t, lambda ev: self.clic and self.clic())
        for t in ("<FocusIn>", "<FocusOut>"):
            self.bind(t, lambda ev: self.pintar())
        if doble:
            self.bind("<Double-Button-1>", lambda ev: doble())
        if menu:
            self.bind("<Button-3>", lambda ev: menu(self, ev.x_root, ev.y_root))
        if hacer:
            if clave in Miniatura.fotos:
                self.foto = Miniatura.fotos[clave]
            else:
                app.despues(lambda: self._traer(hacer, clave))

    def _traer(self, hacer, clave):
        if not self.winfo_exists():
            return
        try:
            self.foto = ImageTk.PhotoImage(hacer(self.W, self.H))
            Miniatura.fotos[clave] = self.foto
        except (ValueError, OSError):
            self.mala = True
        self.pintar()

    def _encima(self, si):
        self._sobre = si
        self.pintar()

    def _soltar(self, ev):
        if self.menu and ev.x > self.winfo_width() - px(34) and ev.y < px(34):
            self.menu(self, ev.x_root, ev.y_root)
        elif self.clic and 0 <= ev.x < self.winfo_width() and 0 <= ev.y < self.winfo_height():
            self.clic()

    def elegir(self, si):
        self.elegida = si
        self.pintar()

    def marcar(self, si):
        self.marcada = self.elegida = si
        self.pintar()

    def pintar(self):
        W, H = self.winfo_width(), self.winfo_height()
        if W < 10:
            return
        self.delete("all")
        foco = e._teclado and self.focus_displayof() is self
        if self.elegida or self._sobre or foco:
            e.marco(self, 0, 0, W, H, px(8), e.ACENTO_SUAVE if self.elegida else e.HOVER, e.TEXTO if foco else e.ACENTO_T if self.elegida else None, g=px(2) if self.elegida or foco else 1)
        cx, cy = W / 2, px(7) + self.H / 2
        if self.foto:
            w, h = self.foto.width(), self.foto.height()
            self.create_image(cx, cy, image=self.foto)
            self.create_rectangle(cx - w / 2 - 1, cy - h / 2 - 1, cx + w / 2, cy + h / 2, outline=e.mezcla(e.BORDE_CAMPO, e.fondo_de(self), .3))
        else:
            w = self.W if self.icono else round(self.H * 2 / 3)
            self.create_rectangle(cx - w / 2, px(7), cx + w / 2, px(7) + self.H, outline=e.BORDE_CAMPO, dash=(4, 3) if self.icono else "")
            self.create_text(cx, cy, text=I[self.icono or ("aviso" if self.mala else "imagen")], font=e.F["icono_g"], fill=e.ACENTO_T if self.icono else e.TEXTO_3)
        letra, ancho = e.F["chico_semi" if self.elegida else "chico"], W - px(8)
        self.create_text(cx, px(11) + self.H, text=recortar(self.texto, letra, ancho, 1 if self.detalle else self.renglones), font=letra, fill=e.TEXTO, anchor="n", width=ancho, justify="center")
        if self.detalle:
            self.create_text(cx, px(11) + self.H + letra.metrics("linespace"), text=recortar(self.detalle, e.F["chico"], ancho, 1), font=e.F["chico"], fill=e.TEXTO_3, anchor="n")
        if self.marcada is not None:
            e.marco(self, px(8), px(8), px(30), px(30), px(5), e.ACENTO if self.marcada else e.ELEVADO, None if self.marcada else e.BORDE_CAMPO, e.fondo_de(self), tag="palomita")
            self.tag_raise("palomita")
            if self.marcada:
                self.create_text(px(19), px(19), text=I["ok"], font=e.F["icono_chico"], fill=e.SOBRE_ACENTO)
        if self.menu and self._sobre:
            e.marco(self, W - px(30), px(8), W - px(8), px(30), px(5), e.ELEVADO, e.BORDE_CAMPO, e.HOVER, tag="mas")
            self.tag_raise("mas")
            self.create_text(W - px(19), px(19), text=I["mas"], font=e.F["icono_chico"], fill=e.TEXTO)


def recortar(texto, letra, ancho, renglones=1):
    """El texto con … al final si no cabe."""
    if letra.measure(texto) <= ancho * renglones * (.9 if renglones > 1 else 1):
        return texto
    while texto and letra.measure(texto + "…") > ancho * renglones * (.85 if renglones > 1 else 1):
        texto = texto[:-1]
    return texto.rstrip() + "…"


class Vista(tk.Canvas):
    """La boleta tal como se va a imprimir. datos(): (boleta, acomodo, fondo), o None si falta elegir la imagen."""

    def __init__(self, master, datos, clic, vacio="Elija un estilo\no una imagen"):
        super().__init__(master, bg=e.fondo_de(master), highlightthickness=0, bd=0, width=px(200), height=px(120), cursor="hand2")
        self.datos, self._id, self.vacio = datos, None, vacio
        self.bind("<Configure>", lambda ev: self.refrescar())
        self.bind("<ButtonRelease-1>", lambda ev: clic())

    def refrescar(self):
        """Vuelve a dibujar en un momento; varios cambios seguidos se dibujan una sola vez."""
        e.no_luego(self, self._id)
        self._id = e.luego(self, 30, self._pintar)

    def _pintar(self):
        self._id = None
        W, H = self.winfo_width(), self.winfo_height()
        if W < 40 or H < 40:
            return
        self.delete("all")
        try:
            t = self.datos()
            if t:
                b, lay, fondo = t
                w, h = encaja(*abrir(fondo).size, W - 2, H - 2)
                self._foto = ImageTk.PhotoImage(dibujo.dibujar(b, lay, fondo, w, h))
                self.create_rectangle((W - w) // 2 - 1, (H - h) // 2 - 1, (W - w) // 2 + w, (H - h) // 2 + h, outline=e.BORDE_CAMPO)
                self.create_image((W - w) // 2, (H - h) // 2, image=self._foto, anchor="nw")
                return
            texto, icono = self.vacio, "imagen"
        except (ValueError, OSError) as ex:
            texto, icono = str(ex) if isinstance(ex, ValueError) else "No se encontró la imagen.\nElija otra", "aviso"
        h = min(H - 4, round(W * 1.45))
        self.create_rectangle(2, (H - h) // 2, W - 3, (H + h) // 2, outline=e.BORDE_CAMPO, dash=(6, 4))
        self.create_text(W / 2, H / 2 - px(16), text=I[icono], font=e.F["icono_g"], fill=e.TEXTO_3)
        self.create_text(W / 2, H / 2 + px(6), text=texto, font=e.F["texto"], fill=e.TEXTO_2, anchor="n", justify="center", width=W - px(40))


class Calendario(e.Flotante):
    """El mes completo para elegir un día que no está en la tira."""

    def __init__(self, ancla, fecha, elegir):
        super().__init__(ancla)
        self.fecha, self.mes, self.elegir, self._sobre = fecha, fecha.replace(day=1), elegir, None
        cab = bloque(self)
        cab.pack(fill="x", padx=px(8), pady=(px(8), 0))
        Boton(cab, "", "izq", lambda: self._mover(-1), "sutil").pack(side="left")
        self.titulo = etiqueta(cab, "", "semi")
        self.titulo.pack(side="left", expand=True)
        Boton(cab, "", "der", lambda: self._mover(1), "sutil").pack(side="right")
        self.c = px(38)
        self.cv = tk.Canvas(self, bg=e.ELEVADO, highlightthickness=0, bd=0, width=7 * self.c + px(12), height=6 * self.c + px(34))
        self.cv.pack(padx=px(4), pady=(0, px(6)))
        self.cv.bind("<Motion>", self._mouse)
        self.cv.bind("<ButtonRelease-1>", lambda ev: self._sobre and self._tomar(self._sobre))
        self.cv.rodar = lambda d: self._mover(1 if d > 0 else -1) or True
        for t, n in (("Left", -1), ("Right", 1), ("Up", -7), ("Down", 7)):
            self.bind(f"<{t}>", lambda ev, n=n: self._ir(n))
        self.bind("<Return>", lambda ev: self._tomar(self.fecha))
        self._pintar()
        self.mostrar()

    def _mover(self, n):
        m = self.mes.month - 1 + n
        self.mes = date(self.mes.year + m // 12, m % 12 + 1, 1)
        self._pintar()

    def _ir(self, n):
        self.fecha += timedelta(n)
        self.mes = self.fecha.replace(day=1)
        self._pintar()

    def _dias(self):
        primero = self.mes - timedelta(self.mes.weekday())
        return [(primero + timedelta(i), px(6) + i % 7 * self.c, px(30) + i // 7 * self.c) for i in range(42)]

    def _mouse(self, ev):
        s = next((f for f, x, y in self._dias() if x <= ev.x < x + self.c and y <= ev.y < y + self.c), None)
        if s != self._sobre:
            self._sobre = s
            self._pintar()

    def _tomar(self, f):
        self.cerrar()
        self.elegir(f)

    def _pintar(self):
        self.titulo["text"] = f"{fechas.MESES[self.mes.month - 1]} {self.mes.year}".capitalize()
        cv, c, hoy = self.cv, self.c, date.today()
        cv.delete("all")
        for i, d in enumerate("LMMJVSD"):
            cv.create_text(px(6) + i * c + c / 2, px(16), text=d, font=e.F["chico_semi"], fill=e.TEXTO_3)
        for f, x, y in self._dias():
            es, tag = f == self.fecha, f"d{f}"
            if es or f == self._sobre or f == hoy:
                e.marco(cv, x + 2, y + 2, x + c - 2, y + c - 2, px(6), e.ACENTO if es else e.HOVER if f == self._sobre else e.ELEVADO, e.ACENTO_T if f == hoy else None, tag=tag)
            cv.create_text(x + c / 2, y + c / 2, text=f.day, font=e.F["semi" if es or f == hoy else "texto"],
                           fill=e.SOBRE_ACENTO if es else e.TEXTO if f.month == self.mes.month else e.TEXTO_3)


class CampoFecha(tk.Frame):
    """Fecha: se escribe como sea, se elige en la tira de los próximos días o en el calendario. al_cambiar(fecha)."""

    def __init__(self, master, valor, al_cambiar):
        super().__init__(master, bg=e.fondo_de(master))
        self.fecha, self.al_cambiar, self.propuesta, self._sobre = valor, al_cambiar, None, -1
        fila = bloque(self)
        fila.pack(fill="x")
        self.campo = Campo(fila, "", "dd/mm/aaaa", al_confirmar=self._escrita, icono="fecha", ancho=11)
        self.campo.pack(side="left")
        self.ver = Boton(fila, "Calendario", None, lambda: Calendario(self.campo, self.fecha, self._elegida), ayuda="Ver el mes completo")
        self.ver.pack(side="left", padx=px(8))
        self.larga = parrafo(self, "", "semi", e.TEXTO)
        self.larga.pack(fill="x", pady=(px(8), 0))
        self.tira = tk.Canvas(self, bg=self["bg"], highlightthickness=0, bd=0, height=px(54), width=px(200), cursor="hand2")
        self.tira.pack(fill="x", pady=(px(8), 0))
        self.tira.bind("<Configure>", lambda ev: self._pintar())
        self.tira.bind("<Motion>", lambda ev: self._encima(self._cual(ev.x)))
        self.tira.bind("<Leave>", lambda ev: self._encima(-1))
        self.tira.bind("<ButtonRelease-1>", lambda ev: self._cual(ev.x) >= 0 and self._elegida(date.today() + timedelta(self._cual(ev.x))))
        self.boton = Boton(self, "", "fecha", lambda: self._elegida(self.propuesta), "elegido")
        self.poner(valor)

    def poner(self, f):
        """Cambia la fecha sin avisar."""
        self.fecha = f
        self.campo.poner(f"{f:%d/%m/%Y}")
        self.campo.marcar(False)
        self.larga.configure(text=f"{fechas.larga(f)[0].upper()}{fechas.larga(f)[1:]} · {fechas.cuando(f)}", fg=e.AVISO if f < date.today() else e.TEXTO)
        self._boton()
        self._pintar()

    def proponer(self, f):
        """La fecha que le toca al estilo elegido: si no es la que está puesta, sale un botón para actualizarla."""
        self.propuesta = f
        self._boton()
        self._pintar()

    def _boton(self):
        if self.propuesta and self.propuesta != self.fecha:
            self.boton.poner(f"Actualizar a {fechas.corta(self.propuesta)}")
            self.boton.pack(fill="x", pady=(px(12), 0))
        else:
            self.boton.pack_forget()

    def _elegida(self, f):
        self.poner(f)
        self.al_cambiar(f)

    def _escrita(self, texto):
        try:
            f = fechas.leer(texto)
        except ValueError as ex:
            self.campo.marcar(True)
            return self.larga.configure(text=str(ex), fg=e.ERROR)
        if f != self.fecha or self.campo.malo:
            self._elegida(f)
        else:
            self.poner(f)

    def _n(self):
        return max(5, min(14, self.tira.winfo_width() // px(38)))

    def _cual(self, x):
        i = int(x * self._n() / max(1, self.tira.winfo_width()))
        return i if 0 <= i < self._n() else -1

    def _encima(self, i):
        if i != self._sobre:
            self._sobre = i
            self._pintar()

    def _pintar(self):
        cv, W, H = self.tira, self.tira.winfo_width(), self.tira.winfo_height()
        if W < 50:
            return
        cv.delete("all")
        paso = W / self._n()
        for i in range(self._n()):
            f = date.today() + timedelta(i)
            es, x0, x1 = f == self.fecha, round(i * paso), round((i + 1) * paso) - px(4)
            e.marco(cv, x0, 0, x1, H, px(7), e.ACENTO if es else e.HOVER if i == self._sobre else e.ELEVADO,
                    e.ACENTO if es else e.ACENTO_T if f == self.propuesta else e.BORDE_CAMPO, g=px(2) if f == self.propuesta else 1, tag=f"d{i}")
            color = e.SOBRE_ACENTO if es else e.TEXTO
            cv.create_text((x0 + x1) / 2, H * .29, text="hoy" if i == 0 else fechas.DIAS[f.weekday()][:3], font=e.F["chico"], fill=color if es else e.TEXTO_2)
            cv.create_text((x0 + x1) / 2, H * .66, text=f.day, font=e.F["seccion"], fill=color)


class ElegirGeneracion(e.Caja):
    """De qué generación salen los números: una de la lista o un archivo. al_abrir(ruta, boletas, config)."""

    def __init__(self, master, app, al_abrir):
        super().__init__(master, e.SUPERFICIE, e.BORDE, 10)
        self.app, self.al_abrir, self.ruta, self.boletas, self.config = app, al_abrir, "", [], {}
        fila = bloque(self)
        fila.pack(fill="x", padx=px(18), pady=(px(16), px(10)))
        etiqueta(fila, I["generaciones"], "icono", e.ACENTO_T).pack(side="left", padx=(0, px(10)))
        etiqueta(fila, "Generación", "seccion").pack(side="left", padx=(0, px(16)))
        Boton(fila, "Abrir archivo", "carpeta", self._buscar, ayuda="Buscar un archivo .gnb en la computadora").pack(side="right", padx=(px(8), 0))
        self.sel = Selector(fila, self._opciones, None, self.abrir, buscar=True, vacio="Elija una de las que ya hizo")
        self.sel.pack(side="left", fill="x", expand=True)
        self.info = e.Estado(self)
        self.info.pack(fill="x", padx=px(18), pady=(0, px(14)))
        self.info.mostrar("info", "De aquí salen los números")

    def _opciones(self):
        ops = {}
        for g in self.app.ajustes.get("generaciones", []):
            f = trabajos.archivo_gnb(g)
            if f:
                ops.setdefault(str(f), (str(f), g["nombre"], f"{g['tipo']} · {g['hecha']}", None))
        if self.ruta and self.ruta not in ops:
            ops = {self.ruta: (self.ruta, Path(self.ruta).stem, "Archivo", None), **ops}
        return list(ops.values())

    def _buscar(self):
        ruta = filedialog.askopenfilename(parent=self, title="Abrir una generación", initialdir=self.app.carpeta("gnb", self.app.carpeta("guardar")), filetypes=[("Generación de boletas", "*.gnb")])
        if ruta:
            self.app.poner_carpeta("gnb", Path(ruta).parent)
            self.abrir(ruta)

    def usar_abierta(self):
        """La última que se generó o se abrió en otra página."""
        a = self.app.abierta
        if a:
            self._lista(a["ruta"], a["boletas"], a["config"])

    def abrir(self, ruta):
        try:
            boletas, config = trabajos.abrir_generacion(ruta)
        except ValueError as ex:
            return self.info.mostrar("error", str(ex))
        self.app.abierta = {"ruta": str(ruta), "boletas": boletas, "config": config}
        self._lista(str(Path(ruta)), boletas, config)

    def _lista(self, ruta, boletas, config):
        self.ruta, self.boletas, self.config = ruta, boletas, config
        self.sel.poner(ruta)
        b = boletas[0]
        self.info.mostrar("ok", f"{len(boletas):,} boletas de {sum(map(len, b['grupos']))} números, con fecha {b.get('fecha') or 'vacía'}")
        self.al_abrir(ruta, boletas, config)


def _estilos(n):
    return f"{n} estilo{'s' if n != 1 else ''}"


# --- estilos por carpetas ----------------------------------------------------------------------------------------
class Galeria(tk.Frame):
    """Los estilos con su imagen, separados en carpetas, y la papelera."""

    def __init__(self, master, pagina):
        super().__init__(master, bg=e.fondo_de(master))
        self.p, self.app = pagina, pagina.app
        self.barra = e.Flujo(self, 6)
        self.barra.pack(fill="x")
        self.varios = None  # los que se van marcando con «Seleccionar varios»; None si no se está en eso
        self.acciones = e.Flujo(self, 6)
        self.zona = e.Flujo(self, 4)
        self.zona.pack(fill="x", pady=(px(10), 0))
        self.nota = parrafo(self)
        self.tiles = {}
        self.pintar()

    @property
    def carpeta(self):
        """None: todos. "": los que no tienen carpeta. "*": la papelera."""
        c = self.app.ajustes.get("carpeta_estilos")
        return c if c in (None, "", "*") or c in perfiles.carpetas() else None

    def abrir(self, c):
        self.app.ajustes["carpeta_estilos"], self.varios = c, None
        self.pintar()

    def pintar(self):
        for w in (*self.barra.winfo_children(), *self.zona.winfo_children()):
            w.destroy()
        carpetas, actual, todos, borrados = perfiles.carpetas(), self.carpeta, perfiles.listar(), perfiles.papelera()
        chips = [(None, "Todos", None)] * bool(todos or carpetas) + [(c, c, "carpeta") for c in carpetas]
        if carpetas and perfiles.listar(""):
            chips.append(("", "Sin carpeta", None))
        for c, texto, icono in chips:
            b = Boton(self.barra, texto, icono, lambda c=c: self.abrir(c), "elegido" if c == actual else "normal", alto=32)
            if c:
                b.bind("<Button-3>", lambda ev, c=c, b=b: self._menu_carpeta(b, c, ev.x_root, ev.y_root))
                e.globo(b, "Clic derecho: cambiar nombre o eliminar")
        Boton(self.barra, "Nueva carpeta", "carpeta_nueva", self._nueva_carpeta, "sutil", alto=32)
        if borrados or actual == "*":
            Boton(self.barra, "Papelera", "quitar", lambda: self.abrir("*"), "elegido" if actual == "*" else "sutil", alto=32)
        self.tiles = {}
        if actual == "*":
            self._pintar_papelera(borrados)
        else:
            nombres = perfiles.listar(actual)
            uno = all(e.F["chico_semi"].measure(perfiles.partes(n)[1]) < px(86) for n in nombres)
            for n in nombres:
                self._tile(n, 1 if uno else 2)
            if not nombres and self.varios is None:
                Miniatura(self.zona, self.app, "Agregar", clic=self.p.agregar_imagenes, icono="agregar")
        self._pintar_acciones()
        self.nota.pack_forget()
        aviso = ("Aquí se quedan los estilos que elimine. Un clic en uno lo regresa a su lugar." if actual == "*" and self.varios is None else "" if actual == "*" else
                 "Aquí todavía no hay estilos. Agregue las imágenes de sus boletas: puede elegir varias a la vez y cada una queda lista para usar." if not self.tiles else "")
        if aviso:
            self.nota.configure(text=aviso)
            self.nota.pack(fill="x", pady=(px(6), 0))
        e.luego(self.barra, 0, self.barra.acomodar)
        e.luego(self.zona, 0, self.zona.acomodar)

    def _tile(self, n, renglones):
        archivo = perfiles._archivo(n)
        p = perfiles.cargar(n)
        carpeta, corto = perfiles.partes(n)
        fecha = lambda r: os.stat(r).st_mtime_ns if r and os.path.exists(r) else 0
        if self.varios is not None:
            self.tiles[n] = Miniatura(self.zona, self.app, corto, (lambda W, H: mini_estilo(p, W, H)) if p else None, (n, fecha(archivo), fecha(p and p["fondo"]), e.ESCALA),
                                      n in self.varios, lambda: self._marcar(n), detalle=carpeta if self.carpeta is None else "", renglones=renglones, marcada=n in self.varios)
            return
        self.tiles[n] = Miniatura(self.zona, self.app, corto, (lambda W, H: mini_estilo(p, W, H)) if p else None,
                                  (n, fecha(archivo), fecha(p and p["fondo"]), e.ESCALA), n == self.p.d["estilo"],
                                  lambda: self.p.usar_estilo(n), lambda: self.p.editar(), lambda w, x, y: self._menu(w, n, x, y),
                                  carpeta if self.carpeta is None else "", renglones=renglones)
        self.tiles[n].bind("<Control-ButtonRelease-1>", lambda ev: self.seleccionar(n))

    def marcar(self, nombre):
        if self.varios is not None:
            self.varios = None
            return self.pintar()
        for n, t in self.tiles.items():
            t.elegir(n == nombre)

    # --- varios a la vez ---
    def seleccionar(self, *claves):
        """Empieza a elegir varios: cada clic marca o desmarca uno."""
        self.varios = set(claves)
        self.pintar()

    def _marcar(self, clave):
        self.varios ^= {clave}
        self.tiles[clave].marcar(clave in self.varios)
        self._pintar_acciones()

    def _pintar_acciones(self):
        for w in self.acciones.winfo_children():
            w.destroy()
        self.acciones.pack_forget()
        if self.varios is None:
            return
        n, papelera = len(self.varios), self.carpeta == "*"
        todos = set(self.tiles)
        Boton(self.acciones, "Quitar selección" if self.varios == todos else "Elegir todos", "ok", lambda: self.seleccionar(*(todos - self.varios and todos)), alto=32)
        if papelera:
            hechos = [Boton(self.acciones, "Regresar a su lugar", "restaurar", lambda: self._regresar(sorted(self.varios)), alto=32),
                      Boton(self.acciones, "Borrar para siempre", "quitar", lambda: self._borrar(sorted(self.varios)), "peligro", alto=32)]
        else:
            hechos = [Boton(self.acciones, "Mover a", "mover", lambda: self._mover_a(hechos[0]), alto=32), Boton(self.acciones, "Eliminar", "quitar", lambda: self.eliminar(*sorted(self.varios)), "peligro", alto=32)]
        for b in hechos:
            b.poner(activo=n > 0)
        Boton(self.acciones, "Listo", "cerrar", lambda: self.abrir(self.app.ajustes.get("carpeta_estilos")), "sutil", alto=32)
        self.acciones.pack(fill="x", pady=(px(8), 0), before=self.zona)
        e.luego(self.acciones, 0, self.acciones.acomodar)

    def _mover_a(self, boton):
        donde = [c for c in ["", *perfiles.carpetas()] if c != self.carpeta]
        nueva = ("carpeta_nueva", "Nueva carpeta", lambda: e.pedir_texto(self, "Nueva carpeta de estilos", "", lambda t: self.mover(self.varios, perfiles.crear_carpeta(t)), boton="Crear y mover", sugerencia="Por ejemplo: Centro"))
        e.menu(boton, [("carpeta" if c else "imagen", c or "Sin carpeta", lambda c=c: self.mover(self.varios, c)) for c in donde] + [nueva])

    def mover(self, nombres, carpeta):
        """Pasa los estilos a otra carpeta. Si ahí ya hay uno con ese nombre queda como "nombre (2)"."""
        def pasar(viejo, nuevo):
            nuevo = perfiles.renombrar(viejo, perfiles.libre(nuevo))
            self.app.renombrado(viejo, nuevo)
            return nuevo
        hechos = []
        try:
            for n in sorted(nombres):
                if perfiles.partes(n)[0] != carpeta:
                    hechos.append((n, pasar(n, perfiles.unir(carpeta, perfiles.partes(n)[1]))))
        except (ValueError, OSError) as ex:
            self.app.avisar("No se pudieron mover todos", "error", detalle=perfiles.en_espanol(ex))
        self.abrir(carpeta)
        if hechos:
            self.app.avisar(f"{_estilos(len(hechos))} en «{carpeta or 'Sin carpeta'}»", acciones=[("Deshacer", lambda: ([self._hacer(lambda v=v, a=a: pasar(a, v)) for v, a in hechos], self.pintar()))])

    def _borrar(self, claves):
        e.confirmar(self, "Borrar para siempre", f"Se borrarán {_estilos(len(claves))} con sus imágenes. Esto no se puede deshacer.", "Borrar para siempre",
                    lambda: ([perfiles.borrar_definitivo(c) for c in claves], self.abrir("*" if perfiles.papelera() else None)))

    def copiar_acomodo(self, n):
        """Los demás estilos de la carpeta quedan con las cosas en el mismo lugar que este. Cada uno conserva sus colores."""
        de, antes = perfiles.cargar(n), {}
        for m in perfiles.listar(perfiles.partes(n)[0]):
            p = perfiles.cargar(m)
            if m == n or not p:
                continue
            lay, suyo = completar(de["layout"]), completar(p["layout"])
            for k in ("numeros", "textos"):
                lay[k]["color"] = suyo[k]["color"]
            for k in lay["estilos"]:
                lay["estilos"][k] = {**lay["estilos"][k], "color": estilo_de(suyo, k)["color"]}
            antes[m] = p
            if self._hacer(lambda: perfiles.guardar(m, p["generar"], p["fondo"], lay)) is None:
                break

        def deshacer():
            for m, p in antes.items():
                if perfiles.existe(m):
                    perfiles.guardar(m, p["generar"], perfiles.cargar(m)["fondo"], p["layout"])
            self.p.al_mostrar()
        self.p.al_mostrar()
        self.app.avisar(f"Mismo acomodo en {_estilos(len(antes))} más", detalle="Cada uno conserva sus colores, su teléfono y sus números", acciones=[("Deshacer", deshacer)])

    def _menu(self, w, n, x, y):
        e.menu(w, [("editar", "Editar acomodo", lambda: (self.p.usar_estilo(n), self.p.editar())),
                   ("renombrar", "Nombre, carpeta y día", lambda: self.cambiar(n)),
                   *([("varita", "Usar su acomodo en toda la carpeta", lambda: self.copiar_acomodo(n))] if len(perfiles.listar(perfiles.partes(n)[0])) > 1 else []),
                   ("copiar", "Duplicar", lambda: self._hacer(lambda: perfiles.duplicar(n))),
                   ("ok", "Seleccionar varios", lambda: self.seleccionar(n)),
                   ("quitar", "Eliminar", lambda: self.eliminar(n))], x, y)

    def _hacer(self, f, pintar=True):
        try:
            nombre = f()
        except (ValueError, OSError) as ex:
            return self.app.avisar("No se pudo hacer el cambio", "error", detalle=perfiles.en_espanol(ex))
        if pintar:
            self.pintar()
        return nombre

    def cambiar(self, n):
        p = perfiles.cargar(n)
        if not p:
            return self.app.avisar("Ese estilo está dañado", "error", detalle="Puede eliminarlo")

        def guardar(nuevo, dia):
            nombre = perfiles.renombrar(n, nuevo)
            perfiles.guardar(nombre, p["generar"], perfiles.cargar(nombre)["fondo"], p["layout"], dia)
            self.app.renombrado(n, nombre)
            self.p._sugerir()
            self.pintar()
        FichaEstilo(self.app, "Nombre, carpeta y día", n, p["dia"], p["fondo"], lambda W, H: mini_estilo(p, W, H), guardar, propio=n)

    def eliminar(self, *nombres):
        self.varios = None
        claves = []
        try:
            for n in nombres:
                claves.append(perfiles.eliminar(n))
                if self.p.d["estilo"] == n:
                    self.p.soltar_estilo()
        except (ValueError, OSError) as ex:
            self.app.avisar("No se pudo eliminar", "error", detalle=perfiles.en_espanol(ex))
        self.pintar()
        if claves:
            que = f"«{perfiles.partes(nombres[0])[1]}» está" if len(claves) == 1 else f"{_estilos(len(claves))} están"
            self.app.avisar(f"{que} en la papelera", acciones=[("Deshacer", lambda: self._regresar(claves))])

    def _regresar(self, claves):
        self.varios = None
        nombres = [n for c in claves if (n := self._hacer(lambda: perfiles.restaurar(c), pintar=False))]
        donde = {perfiles.partes(n)[0] for n in nombres}
        self.abrir((donde.pop() or None) if len(donde) == 1 else None)
        if len(nombres) == 1:
            self.p.usar_estilo(nombres[0])

    def _nueva_carpeta(self):
        e.pedir_texto(self, "Nueva carpeta de estilos", "", lambda t: self.abrir(perfiles.crear_carpeta(t)), boton="Crear carpeta", sugerencia="Por ejemplo: Centro")

    def _menu_carpeta(self, w, c, x, y):
        def renombrar(t):
            viejos = perfiles.listar(c)
            nueva = perfiles.renombrar_carpeta(c, t)
            for n in viejos:
                self.app.renombrado(n, f"{nueva}/{perfiles.partes(n)[1]}")
            self.abrir(nueva)

        def eliminar():
            claves = perfiles.eliminar_carpeta(c)
            if perfiles.partes(self.p.d["estilo"])[0] == c:
                self.p.soltar_estilo()
            self.abrir(None)
            self.app.avisar(f"Se eliminó la carpeta «{c}»", detalle=f"Sus {len(claves)} estilos están en la papelera" if claves else None,
                            acciones=[("Deshacer", lambda: (claves or perfiles.crear_carpeta(c), self._regresar(claves), self.pintar()))])
        e.menu(w, [("renombrar", "Cambiar nombre", lambda: e.pedir_texto(self, "Nombre de la carpeta", c, renombrar)), ("quitar", "Eliminar carpeta", eliminar)], x, y)

    def _pintar_papelera(self, borrados):
        for b in borrados:
            if self.varios is not None:
                self.tiles[b["clave"]] = Miniatura(self.zona, self.app, perfiles.partes(b["nombre"])[1], (lambda W, H, b=b: mini_estilo(b, W, H)) if "layout" in b else None, ("papelera", b["clave"], e.ESCALA),
                                                   b["clave"] in self.varios, lambda c=b["clave"]: self._marcar(c), detalle=b["borrado"][:10], marcada=b["clave"] in self.varios)
                continue
            Miniatura(self.zona, self.app, perfiles.partes(b["nombre"])[1], (lambda W, H, b=b: mini_estilo(b, W, H)) if "layout" in b else None, ("papelera", b["clave"], e.ESCALA),
                      clic=lambda c=b["clave"]: self._regresar([c]), detalle=b["borrado"][:10],
                      menu=lambda w, x, y, c=b["clave"]: e.menu(w, [("restaurar", "Regresar a su lugar", lambda: self._regresar([c])),
                                                                  ("quitar", "Borrar para siempre", lambda: (perfiles.borrar_definitivo(c), self.pintar()))], x, y))
        if borrados and self.varios is None:
            Miniatura(self.zona, self.app, "Vaciar papelera", icono="quitar", clic=lambda: e.confirmar(
                self, "Vaciar la papelera", f"Se van a borrar para siempre {len(borrados)} estilos con sus imágenes. Esto no se puede deshacer.", "Vaciar papelera",
                lambda: ([perfiles.borrar_definitivo(b["clave"]) for b in borrados], self.abrir(None))))


class FichaEstilo(e.Dialogo):
    """Nombre, carpeta y día de un estilo. guardar(nombre completo, día o -1) puede lanzar ValueError.
    propio: el nombre que ya tiene (para no avisar que se reemplaza a sí mismo)."""

    def __init__(self, app, titulo, nombre, dia, fondo, hacer, guardar, propio=None, texto=None):
        super().__init__(app, titulo, texto, ancho=640)
        self.app, self._guardar, self.propio, self.dia = app, guardar, propio, dia
        self.carpeta, corto = perfiles.partes(nombre)
        self.dia_a_mano = dia is not None and dia != fechas.dia_en(corto)
        self.cuerpo.columnconfigure(1, weight=1)
        self.foto = etiqueta(self.cuerpo)
        self.foto.grid(row=0, column=0, rowspan=5, sticky="n", padx=(0, px(22)))
        try:
            self._img = ImageTk.PhotoImage(hacer(px(150), px(225)))
            self.foto.configure(image=self._img)
        except (ValueError, OSError):
            pass
        fila = renglon(self.cuerpo, "Nombre", lambda m: Campo(m, corto, "Por ejemplo: LUNES", al_cambiar=self._cambio, ancho=26))
        fila.grid(row=0, column=1, sticky="we")
        self.nombre = fila.pieza
        self.fila_c = renglon(self.cuerpo, "Carpeta", lambda m: e.Flujo(m, 6), arriba=12)
        self.fila_c.grid(row=1, column=1, sticky="we")
        fila = renglon(self.cuerpo, "Día del sorteo", lambda m: Segmentos(m, [(-1, "No")] + [(i, d[:3].capitalize()) for i, d in enumerate(fechas.DIAS)], -1 if dia is None else dia, self._otro_dia),
                       "Al elegir el estilo sale un botón para poner la fecha del próximo día.", arriba=12)
        fila.grid(row=2, column=1, sticky="we")
        self.seg = fila.pieza
        self.estado = e.Estado(self.cuerpo)
        self.estado.grid(row=3, column=1, sticky="we", pady=(px(12), 0))
        self._carpetas()
        self._cambio(corto)
        self.boton("Guardar", self.listo, "primario", "guardar")
        self.boton("Cancelar", self.cerrar)
        self.nombre.ent.bind("<Return>", lambda ev: self.listo())
        self.nombre.ent.focus_set()
        self.nombre.ent.select_range(0, "end")

    def _carpetas(self):
        f = self.fila_c.pieza
        for w in f.winfo_children():
            w.destroy()
        for c in ["", *sorted({*perfiles.carpetas(), *([self.carpeta] if self.carpeta else [])}, key=str.lower)]:
            Boton(f, c or "Sin carpeta", "carpeta" if c else None, lambda c=c: self._en(c), "elegido" if c == self.carpeta else "normal", alto=32)
        Boton(f, "Nueva", "carpeta_nueva", lambda: e.pedir_texto(self, "Nueva carpeta de estilos", "", lambda t: self._en(perfiles.crear_carpeta(t)), boton="Crear carpeta"), "sutil", alto=32)
        e.luego(f, 0, f.acomodar)

    def _en(self, c):
        self.carpeta = c
        self._carpetas()
        self._cambio(self.nombre.valor)

    def _otro_dia(self, v):
        self.dia, self.dia_a_mano = v, True

    def _cambio(self, texto):
        if not self.dia_a_mano:
            self.dia = fechas.dia_en(texto)
            self.seg.poner(-1 if self.dia is None else self.dia)
        self.nombre.marcar(False)
        try:
            n = perfiles.unir(self.carpeta, texto)
            repite = perfiles.existe(n) and n != self.propio
        except ValueError:
            repite = False
        self.estado.mostrar("aviso", "Ya hay un estilo con ese nombre. Se va a reemplazar y el anterior queda en la papelera." if repite else "")

    def listo(self):
        try:
            n = perfiles.unir(self.carpeta, self.nombre.valor)
            if perfiles.existe(n) and n.lower() != (self.propio or "").lower():
                perfiles.eliminar(n)
            self._guardar(n, -1 if self.dia is None else self.dia)
        except (ValueError, OSError) as ex:
            self.nombre.marcar(True)
            return self.estado.mostrar("error", perfiles.en_espanol(ex))
        self.cerrar()


class ElegirImagen(e.Dialogo):
    """Los fondos de boleta por carpetas, sin salir del programa. elegir(ruta).
    destino: con una carpeta de estilos ("" es sin carpeta) se eligen todas las que se quieran, y es elegir(rutas, carpeta, avance)."""

    def __init__(self, app, elegir, actual="", destino=None):
        varias = destino is not None
        super().__init__(app, "Agregar imágenes" if varias else "Elegir imagen de la boleta", "Marque todas las que quiera, también de varias carpetas. Cada una queda como un estilo listo para usar." if varias else None, ancho=1000, alto=720)
        self.app, self.elegir, self.actual, self.destino, self.marcadas, self.tiles = app, elegir, actual, destino, [], {}
        self.raiz = app.fondos()
        self.por_carpeta = {}
        for i, (d, dentro, archivos) in enumerate(os.walk(self.raiz)):
            if i > 300:  # eligieron una carpeta gigante (Descargas completa): con esto basta
                break
            imgs = sorted((Path(d) / a for a in archivos if a.lower().endswith(FORMATOS)), key=lambda r: r.name.lower())
            if imgs:
                self.por_carpeta["Sueltas" if Path(d) == self.raiz else str(Path(d).relative_to(self.raiz))] = imgs
        self.barra = e.Flujo(self.cuerpo, 6)
        self.barra.pack(fill="x", pady=(0, px(10)))
        self.zona = e.Desplazable(self.cuerpo)
        self.zona.pack(fill="both", expand=True)
        self.flujo = e.Flujo(self.zona.interior, 6)
        self.flujo.pack(fill="x")
        if varias:
            self.agregar = Boton(self.pie, "Agregar", "agregar", lambda: self._agregar(self.marcadas), "primario", alto=36)
            self.agregar.pack(side="right", padx=(px(12), 0))
            Selector(self.pie, [(c, c or "Sin carpeta") for c in ["", *perfiles.carpetas()]], destino, lambda c: setattr(self, "destino", c), ancho=16, icono="carpeta").pack(side="right")
            etiqueta(self.pie, "Guardar en", "texto", e.TEXTO_2).pack(side="right", padx=(0, px(8)))
        Boton(self.pie, "Buscar en la computadora", "carpeta", self.buscar, "normal" if varias else "primario", alto=36).pack(side="left" if varias else "right")
        if not varias:
            Boton(self.pie, "Abrir la carpeta de fondos", "abrir", lambda: os.startfile(self.raiz) if self.raiz.is_dir() else None, "sutil", alto=36).pack(side="left")
        self._contar()
        c = app.ajustes.get("fondos_vistos")
        self.abrir(c if c in self.por_carpeta else next(iter(self.por_carpeta), None))

    def abrir(self, c):
        self.app.ajustes["fondos_vistos"] = c
        for w in (*self.barra.winfo_children(), *self.flujo.winfo_children()):
            w.destroy()
        for k, v in self.por_carpeta.items():
            Boton(self.barra, k, "carpeta", lambda k=k: self.abrir(k), "elegido" if k == c else "normal", alto=32)
        fotos, self.tiles = self.por_carpeta.get(c, []), {}
        if self.destino is not None and fotos:
            Boton(self.barra, "Elegir todas", "ok", lambda: self._todas(fotos[:MUCHAS]), "sutil", alto=32)
        uno = all(e.F["chico_semi"].measure(r.stem) < px(124) for r in fotos)
        for r in fotos[:MUCHAS]:
            si = r in self.marcadas if self.destino is not None else None
            self.tiles[r] = Miniatura(self.flujo, self.app, r.stem, lambda W, H, r=r: mini_imagen(r, W, H), (str(r), r.stat().st_mtime_ns, e.ESCALA, "grande"),
                                      str(r) == str(self.actual) if si is None else si, lambda r=r: self.tomar(r), W=118, H=170, renglones=1 if uno else 2, marcada=si)
        if len(fotos) > MUCHAS:
            etiqueta(self.flujo, f"Hay {len(fotos) - MUCHAS} más.\nUse «Buscar en la\ncomputadora»", "chico", e.TEXTO_2)
        if not self.por_carpeta:
            parrafo(self.flujo, "No hay imágenes en la carpeta de fondos. Use «Buscar en la computadora» o guarde ahí sus diseños.", "texto").place(relwidth=1)
        e.luego(self.barra, 0, self.barra.acomodar)
        e.luego(self.flujo, 0, self.flujo.acomodar)

    def tomar(self, ruta):
        if self.destino is None:
            self.cerrar()
            return self.elegir(str(ruta))
        (self.marcadas.remove if ruta in self.marcadas else self.marcadas.append)(ruta)
        self.tiles[ruta].marcar(ruta in self.marcadas)
        self._contar()

    def _todas(self, fotos):
        """Marca toda la carpeta o, si ya lo estaba, la desmarca."""
        faltan = [r for r in fotos if r not in self.marcadas]
        for r in faltan or fotos:
            self.tomar(r)

    def _contar(self):
        n = len(self.marcadas)
        if self.destino is not None:
            self.agregar.poner(f"Agregar {n} imágenes" if n > 1 else "Agregar", activo=n > 0)

    def _agregar(self, rutas):
        def avance(i):
            self.agregar.poner(f"Agregando {i} de {len(rutas)}", activo=False)
            self.update_idletasks()
        hechos = self.elegir(rutas, self.destino, avance)
        self.cerrar()
        hechos()

    def buscar(self):
        donde = self.app.carpeta("imagen", self.raiz)
        if self.destino is not None:
            rutas = filedialog.askopenfilenames(parent=self, title="Imágenes de las boletas (con Ctrl se eligen varias)", initialdir=donde, filetypes=TIPOS)
            if rutas:
                self.app.poner_carpeta("imagen", Path(rutas[0]).parent)
                self._agregar(self.marcadas + [Path(r) for r in rutas])
            return
        ruta = filedialog.askopenfilename(parent=self, title="Imagen de la boleta", initialdir=donde, filetypes=TIPOS)
        if ruta:
            self.app.poner_carpeta("imagen", Path(ruta).parent)
            self.tomar(ruta)


# --- la página -------------------------------------------------------------------------------------------------------
class PaginaBoletas(tk.Frame):
    def __init__(self, master, app, modo):
        super().__init__(master, bg=e.FONDO)
        self.app, self.modo, self.d, self.boletas, self.config = app, modo, app.forma(modo), [], {}
        self._panel()
        self.zona = e.Desplazable(self)
        self.zona.pack(side="left", fill="both", expand=True)
        p = self.contenido = bloque(self.zona.interior)
        p.pack(fill="both", expand=True, padx=(px(26), px(14)), pady=(px(20), px(24)))
        e.encabezado(p, *TEXTOS[modo][:2]).pack(fill="x", pady=(0, px(14)))
        if modo != "generar":
            self._origen(p)
        t, c, extra = tarjeta(p, "Estilo", "imagen")
        t.pack(fill="x", pady=(0, px(12)))
        Boton(extra, "Agregar imágenes", "agregar", self.agregar_imagenes, "sutil", "Elegir una o varias imágenes: cada una queda como un estilo", alto=30).pack(side="right")
        Boton(extra, "Seleccionar varios", "ok", lambda: self.galeria.seleccionar(), "sutil", "Para mover o eliminar varios estilos juntos (también con Ctrl + clic)", alto=30).pack(side="right")
        self.galeria = Galeria(c, self)
        self.galeria.pack(fill="x")
        self.rejilla = bloque(p)
        self.rejilla.pack(fill="x")
        self.tarjetas = [self._fecha(), self._datos(), self._numeros(), self._guardar()]
        self._cols = 0
        self.rejilla.bind("<Configure>", lambda ev: self._repartir(ev.width))
        if self.d["origen"]:
            self.origen.abrir(self.d["origen"])
        self._sugerir()
        self.refrescar()

    def al_mostrar(self):
        """Se llama cada vez que se entra a la página: en otra se pudo acomodar o eliminar el estilo."""
        d = self.d
        p = perfiles.cargar(d["estilo"]) if d["estilo"] else None
        if d["estilo"] and not p:
            self.soltar_estilo()
        elif p and Path(p["fondo"]) == Path(d["fondo"]):
            d["layout"] = copy.deepcopy(p["layout"])
        self.galeria.pintar()
        self._destino_solo()
        self.refrescar()

    def _repartir(self, ancho):
        cols = 2 if ancho >= px(620) else 1
        if cols == self._cols:
            return
        self._cols = cols
        for i in (0, 1):
            self.rejilla.columnconfigure(i, weight=int(i < cols), uniform="t" if cols == 2 else "")
        for i, t in enumerate(self.tarjetas):
            t.grid(row=i // cols, column=i % cols, sticky="nsew", padx=((0, px(6)) if i % cols == 0 and cols == 2 else (px(6), 0) if cols == 2 else 0), pady=(0, px(12)))

    # --- lado derecho: la boleta y los botones ---
    def _panel(self):
        lado = bloque(self)
        lado.pack(side="right", fill="y", padx=(px(6), px(26)), pady=px(22))
        lado.configure(width=min(px(380), max(px(270), round(self.winfo_toplevel().winfo_width() * .27))))
        lado.pack_propagate(False)
        base = bloque(lado)
        base.pack(side="bottom", fill="x")
        self.medidas = parrafo(base, "", "chico", e.TEXTO_2)
        self.medidas.configure(justify="center", anchor="center")
        self.medidas.pack(fill="x", pady=px(8))
        fila = bloque(base)
        fila.pack(fill="x")
        fila.columnconfigure((0, 1), weight=1, uniform="b")
        Boton(fila, "Acomodar", "editar", self.editar, ayuda="Mover los números y textos, cambiar letra y colores (doble clic en el estilo)").grid(row=0, column=0, sticky="we", padx=(0, px(4)))
        Boton(fila, "Ver hoja", "hoja", lambda: self.editar("hoja"), ayuda="La hoja completa como sale de la impresora, con papel y márgenes").grid(row=0, column=1, sticky="we", padx=(px(4), 0))
        Boton(fila, "Cambiar imagen", "imagen", self.elegir_imagen).grid(row=1, column=0, columnspan=2, sticky="we", pady=(px(8), 0))
        self.estado = e.Estado(base)
        self.boton = Boton(base, "", self.modo, self.principal, "primario", "Ctrl + Enter", alto=46)
        self.boton.pack(fill="x", pady=(px(12), 0))
        self.vista = Vista(lado, self._para_vista, lambda: self.editar() if self.d["fondo"] else self.elegir_imagen())
        self.vista.pack(side="top", fill="both", expand=True)

    def acomodo(self):
        return con_cuadros(completar(self.d["layout"]), self.d["grupos"])

    def _para_vista(self):
        if not self.d["fondo"]:
            return None
        b = muestra(self.d)
        if self.modo == "cargar" and self.boletas:
            b["grupos"] = self.boletas[0]["grupos"]
        return b, self.acomodo(), self.d["fondo"]

    def refrescar(self):
        """La boleta, las medidas y lo que dice el botón, según lo que está puesto."""
        d, n = self.d, self._cuantas()
        self.vista.refrescar()
        self.boton.poner(f"{TEXTOS[self.modo][2]} {n:,} boletas" if n else TEXTOS[self.modo][2])
        texto = ""
        if d["fondo"]:
            try:
                p = plan_hoja(self.acomodo(), d["fondo"], d["por_hoja"])
                h = self.acomodo()["hoja"]
                texto = f"{h['papel']} {h['orientacion'].lower()} · {d['por_hoja']} por hoja\nCada boleta mide {p['ancho'] * 2.54:.1f} × {p['alto'] * 2.54:.1f} cm"
            except (ValueError, OSError):
                pass
        self.medidas.configure(text=texto)
        copias = self.copias.valor
        impresiones = max(1, copias) if self.modo == "mezclar" else 1 + copias
        hojas = math.ceil(n / d["por_hoja"])
        self.resumen.configure(text="" if not n else f"{hojas:,} hojas" if impresiones == 1 else f"{impresiones} impresiones de {hojas:,} hojas, {impresiones * hojas:,} en total")
        self._ver_destino()
        if d["fondo"]:
            self.estado.pack_forget()

    def _cuantas(self):
        return 10 ** self.d["digitos"] // self.d["numeros"] if self.modo == "generar" else len(self.boletas)

    def cambio(self, **kw):
        self.d.update(kw)
        self.refrescar()

    # --- de dónde salen los números ---
    def _origen(self, p):
        self.origen = ElegirGeneracion(p, self.app, self._abierta)
        self.origen.pack(fill="x", pady=(0, px(12)))

    def _abierta(self, ruta, boletas, config):
        """Trae los números y los datos de la generación elegida."""
        b, d, nueva = boletas[0], self.d, ruta != self.d["origen"]
        self.boletas, self.config, grupos = boletas, config, b["grupos"]
        d.update(origen=ruta, digitos=len(grupos[0][0]), grupos=len(grupos), numeros=sum(map(len, grupos)))
        if nueva:
            d.update(por_hoja=config.get("boletas_por_hoja", d["por_hoja"]), a_mano=False, **{k: b.get(k, "") for k in trabajos.DATOS})
            try:
                f = fechas.leer(b.get("fecha", ""))
            except ValueError:
                f = date.today()
            self._estilo_de(ruta, f)
            self._poner_fecha(f)
            self._llenar()
        self._destino_solo()
        self.refrescar()

    def _estilo_de(self, ruta, f):
        """El estilo con que se hizo esa generación o, si no se anotó, el único que es de ese día de la semana."""
        g = next((g for g in self.app.ajustes.get("generaciones", []) if str(trabajos.archivo_gnb(g)) == str(ruta)), {})
        del_dia = [n for n in perfiles.listar() if (perfiles.cargar(n) or {}).get("dia") == f.weekday()]
        nombre = g.get("estilo") if g.get("estilo") and perfiles.existe(g["estilo"]) else del_dia[0] if len(del_dia) == 1 and not self.d["estilo"] else None
        if nombre:
            p = perfiles.cargar(nombre)
            self.d.update(estilo=nombre, fondo=p["fondo"], layout=copy.deepcopy(p["layout"]))
            self.galeria.marcar(nombre)

    # --- tarjetas ---
    def _fecha(self):
        t, c, _ = tarjeta(self.rejilla, "Fecha del sorteo", "fecha")
        try:
            f = fechas.leer(self.d["fecha"])
        except ValueError:
            f = date.today()
        self.d["fecha"] = f"{f:%d/%m/%Y}"
        self.fecha = CampoFecha(c, f, self._poner_fecha)
        self.fecha.pack(fill="x")
        return t

    def _poner_fecha(self, f):
        self.fecha.poner(f)
        self.d["fecha"] = f"{f:%d/%m/%Y}"
        self._destino_solo()
        self.refrescar()

    def _datos(self):
        t, c, _ = tarjeta(self.rejilla, "Datos impresos", "texto")
        c.columnconfigure((0, 1), weight=1, uniform="d")
        self.campos = {}
        for i, (k, nombre, guia) in enumerate((("telefono", "Teléfono", "10 dígitos"), ("caducidad", "Caducidad", "Ej. 2 días"), ("rifa", "Nombre de la rifa", "Opcional"),
                                               ("titulo", "Título de la carpeta", "Opcional"))):
            f = renglon(c, nombre, lambda m, k=k, guia=guia: Campo(m, self.d[k], guia, lambda v, k=k: self.cambio(**{k: v}),
                                                                   recientes=lambda k=k: self.app.recientes(k), olvidar=lambda v, k=k: self.app.olvidar(k, v)), arriba=0 if i < 2 else 10)
            f.grid(row=i // 2, column=i % 2, sticky="we", padx=(0, px(6)) if i % 2 == 0 else (px(6), 0))
            self.campos[k] = f.pieza
        parrafo(c, "Lo que deje vacío no se imprime. La flechita trae lo último que escribió.").grid(row=2, column=0, columnspan=2, sticky="we", pady=(px(10), 0))
        return t

    def _numeros(self):
        d = self.d
        t, c, extra = tarjeta(self.rejilla, "Números" if self.modo == "generar" else "Hoja", "numeros" if self.modo == "generar" else "hoja")
        self.por_hoja = None
        hoja = lambda m: Contador(m, d["por_hoja"], 1, 30, al_cambiar=lambda v: self.cambio(por_hoja=v))
        if self.modo != "generar":
            f = renglon(c, "Boletas por hoja", hoja, "Las columnas se acomodan solas para que la boleta salga lo más grande posible.")
            f.pack(fill="x")
            self.por_hoja = f.pieza
            return t
        c.columnconfigure((0, 1), weight=1, uniform="n")
        self.linea = parrafo(c, "", "texto", e.TEXTO)
        self.linea.grid(row=0, column=0, columnspan=2, sticky="we")
        self.detalle = bloque(c)
        self.detalle.columnconfigure((0, 1), weight=1, uniform="n")
        piezas = [("digitos", "Dígitos", lambda m: Segmentos(m, [3, 4, 5], d["digitos"], lambda v: self._otro_numero(digitos=v))),
                  ("grupos", "Cuadros por boleta", lambda m: Segmentos(m, [1, 2, 4], d["grupos"], lambda v: self._otro_numero(grupos=v))),
                  ("numeros", "Números por boleta", lambda m: Contador(m, d["numeros"], 1, 25, al_cambiar=lambda v: self._otro_numero(numeros=v))),
                  ("por_hoja", "Boletas por hoja", hoja),
                  ("secuencia", "Orden", lambda m: Interruptor(m, "En secuencia", d["secuencia"], lambda v: self._otro_numero(secuencia=v))),
                  ("secuencia_en", "Secuencia en", lambda m: Segmentos(m, [("Primer número", "El primero"), ("Todos", "Todos")], d["secuencia_en"], lambda v: self._otro_numero(secuencia_en=v)))]
        self.piezas = {}
        for i, (k, nombre, hacer) in enumerate(piezas):
            f = renglon(self.detalle, nombre, hacer, arriba=0 if i < 2 else 10)
            f.grid(row=i // 2, column=i % 2, sticky="nwe", padx=(0, px(6)) if i % 2 == 0 else (px(6), 0))
            self.piezas[k] = f.pieza
        self.por_hoja = self.piezas["por_hoja"]
        self.ver = Boton(extra, "Cambiar", "abajo", self._ver_numeros, "sutil", alto=28)
        self.ver.pack()
        self._otro_numero()
        return t

    def _ver_numeros(self):
        abierto = bool(self.detalle.winfo_manager())
        self.detalle.grid_remove() if abierto else self.detalle.grid(row=1, column=0, columnspan=2, sticky="we", pady=(px(12), 0))
        self.ver.poner("Cambiar" if abierto else "Listo", "abajo" if abierto else "arriba")
        self.linea.grid() if abierto else self.linea.grid_remove()

    def _otro_numero(self, **kw):
        """Cambia los números cuidando que siempre queden parejos entre los cuadros."""
        d = self.d
        d.update(kw)
        g = d["grupos"]
        tope = 25 // g * g if d["secuencia"] else min(25 // g, 10) * g  # sin secuencia cada cuadro admite 10
        self.piezas["numeros"].limites(g, tope, g)
        n = max(g, min(tope, round(d["numeros"] / g) * g))
        d["numeros"] = n
        for k, v in (("numeros", n), ("grupos", g), ("digitos", d["digitos"]), ("secuencia", d["secuencia"]), ("secuencia_en", d["secuencia_en"])):
            self.piezas[k].poner(v)
        orden = "al azar" if not d["secuencia"] else "en secuencia" if d["secuencia_en"] == "Todos" else "en secuencia el primero de cada cuadro"
        self.linea.configure(text=f"{d['digitos']} dígitos · {n} números en {g} cuadro{'s' if g > 1 else ''} · {d['por_hoja']} por hoja\n{orden.capitalize()}")
        if hasattr(self, "resumen"):
            self.refrescar()

    def _guardar(self):
        d, minimo = self.d, int(self.modo == "mezclar")
        t, c, _ = tarjeta(self.rejilla, "Copias y carpeta", "mezclar")
        fila = bloque(c)
        fila.pack(fill="x")
        self.copias = Contador(fila, max(minimo, d["copias"]), minimo, trabajos.MAX_COPIAS, al_cambiar=self._otras_copias, ancho=3)
        self.copias.pack(side="right")
        etiqueta(fila, "Boleteras mezcladas" if minimo else "Copias mezcladas").pack(side="left")
        self.lista_copias = bloque(c)
        self.nota_copias = parrafo(c, "")
        self.nota_copias.pack(fill="x", pady=(px(4), 0))
        self.fila_destino = renglon(c, "Guardar en", lambda m: bloque(m), arriba=14)
        self.fila_destino.pack(fill="x")
        f = self.fila_destino.pieza
        Boton(f, "Elegir", "carpeta", self._elegir_destino, ayuda="Buscar otra carpeta").pack(side="right", padx=(px(8), 0))
        self.destino = Selector(f, self._destinos, None, lambda v: self._ir_a(v), ancho=8, vacio="Elija una carpeta")
        self.destino.pack(side="left", fill="x", expand=True)
        self.ruta = parrafo(c, "")
        self.ruta.pack(fill="x", pady=(px(4), 0))
        self.resumen = parrafo(c, "", "chico_semi", e.TEXTO_2)
        self.resumen.pack(fill="x", pady=(px(10), 0))
        self._pintar_copias()
        self._destino_solo()
        return t

    def _otras_copias(self, n):
        self.d["copias"] = n
        self._pintar_copias()
        self.refrescar()

    def _pintar_copias(self):
        """Un renglón por copia, para ponerle a quién le toca (opcional)."""
        n, d = self.copias.valor, self.d
        d["nombres"] = (d["nombres"] + [""] * n)[:max(n, len(d["nombres"]))]
        hay = self.lista_copias.winfo_children()
        for w in hay[n:]:
            w.destroy()
        for i in range(len(hay), n):
            f = bloque(self.lista_copias)
            f.pack(fill="x", pady=(px(6), 0))
            etiqueta(f, f"Mezclada {i + 1}", "texto", e.TEXTO_2, width=11, anchor="w").pack(side="left")
            Campo(f, d["nombres"][i], "Nombre (opcional)", lambda v, i=i: d["nombres"].__setitem__(i, v),
                  recientes=lambda: self.app.recientes("copia"), olvidar=lambda v: self.app.olvidar("copia", v)).pack(side="left", fill="x", expand=True)
        if n:
            self.lista_copias.pack(fill="x", before=self.nota_copias)
        else:
            self.lista_copias.pack_forget()
        self.nota_copias.configure(text="Los mismos números revueltos en otras boletas. Cada copia es distinta a las demás y va en su carpeta"
                                   + (", dentro de la de esta generación." if self.modo != "mezclar" else ".") if n else "Con + se agregan boleteras con los mismos números, revueltos.")

    # --- dónde se guarda ---
    def _destinos(self):
        lista = [r for r in dict.fromkeys([self.d["guardar"], *self.app.recientes("guardar")]) if r and Path(r).is_dir()]
        return [(r, Path(r).name or r, "", "carpeta") for r in lista]

    def _destino_solo(self):
        """Sin haber elegido otra: la última carpeta donde se guardó algo; en Volver a imprimir y Mezclar, la de esa generación."""
        d = self.d
        if d["a_mano"] and Path(d["guardar"]).is_dir():
            return
        destino = self.app.carpeta("guardar")
        if self.modo != "generar" and d["origen"] and self.boletas:
            if self.modo == "cargar" or d["fecha"] == self.boletas[0].get("fecha"):  # la mezclada del 03 va dentro de la del 03
                destino = Path(d["origen"]).parent
        d["guardar"], d["a_mano"] = str(destino), False
        if hasattr(self, "destino"):
            self.destino.poner(d["guardar"])

    def _ir_a(self, ruta):
        self.d.update(guardar=str(ruta), a_mano=True)
        self.destino.poner(str(ruta))
        self.refrescar()

    def _elegir_destino(self):
        ruta = filedialog.askdirectory(parent=self, title="¿Dónde se guarda?", initialdir=self.d["guardar"], mustexist=True)
        if ruta:
            self._ir_a(Path(ruta))

    def _ver_destino(self):
        d = self.d
        if not d["guardar"]:
            return self.ruta.configure(text="")
        base = self._nombre_carpeta()
        ya = (Path(d["guardar"]) / base).exists()
        self.ruta.configure(text=f"Ahí ya hay una «{base}»: esta se guardará con (2) al final." if ya else f"Se creará {Path(d['guardar']) / base}", fg=e.AVISO if ya else e.TEXTO_3)

    def _nombre_carpeta(self):
        d, dia = self.d, self.d["fecha"].replace("/", "-")
        if self.modo == "generar":
            return trabajos.nombre_de(d, dia)
        if self.modo == "cargar":
            return trabajos.nombre_de(d, dia, "reimpresion mezclada" if trabajos.es_mezclada(d["origen"]) else "reimpresion")
        return trabajos.nombre_de(d, dia, "mezclada", 1 if self.copias.valor > 1 else None, (d["nombres"] or [""])[0])

    # --- estilo e imagen ---
    def usar_estilo(self, nombre):
        p = perfiles.cargar(nombre)
        if not p:
            return self.app.avisar("Ese estilo está dañado y no se puede abrir", "error")
        d = self.d
        d.update(estilo=nombre, fondo=p["fondo"], layout=copy.deepcopy(p["layout"]))
        if self.modo == "generar":  # en las otras dos, los datos y los números son los de la generación
            d.update(de_estilo(p["generar"]))
        self.galeria.marcar(nombre)
        self._llenar()
        self._sugerir()
        self.refrescar()

    def soltar_estilo(self):
        self.d.update(estilo="", fondo="", layout=None)
        self.galeria.marcar("")
        self._sugerir()
        self.refrescar()

    def _sugerir(self):
        """Con un estilo de lunes, propone el próximo lunes (o lo pone solo, si así se eligió en Personalizar)."""
        p = perfiles.cargar(self.d["estilo"]) if self.d["estilo"] and self.modo != "cargar" else None
        f = fechas.sugerida(perfiles.partes(self.d["estilo"])[1], p["dia"]) if p else None
        self.fecha.proponer(f)
        if f and self.app.ajustes.get("fecha_sola") and self.modo == "generar":
            self._poner_fecha(f)

    def _llenar(self):
        """Pone en los controles lo que hay en self.d."""
        d = self.d
        for k, c in self.campos.items():
            c.poner(d[k])
        self.por_hoja.poner(d["por_hoja"])
        if self.modo == "generar":
            self._otro_numero()

    def agregar_imagenes(self):
        c = self.galeria.carpeta
        ElegirImagen(self.app, self._agregar, destino="" if c in (None, "*") else c)

    def _agregar(self, rutas, carpeta, avance):
        """Cada imagen queda como un estilo de la carpeta, ya acomodada y con los datos de los que hay ahí (o los que están puestos).
        Devuelve lo que falta hacer cuando se cierre el panel."""
        ya = [p for n in perfiles.listar(carpeta) if (p := perfiles.cargar(n))]
        generar = ya[0]["generar"] if ya else a_estilo(self.app.forma("generar"))
        boleta = muestra({**VACIO, **de_estilo(generar), "fecha": "01/01/2027"})
        juntas = [r for d in dict.fromkeys(Path(r).parent for r in rutas) for r in sorted(d.iterdir()) if r.suffix.lower() in FORMATOS and ruta_layout(r).exists()]
        otros = [p for n in perfiles.listar() if perfiles.partes(n)[0] != carpeta and (p := perfiles.cargar(n))]
        conocidos = []
        for r in juntas[:20]:
            try:
                conocidos.append((r, cargar_layout(r)))
            except (ValueError, OSError, TypeError, AttributeError):
                pass  # un .json que no es un acomodo
        conocidos += [(p["fondo"], completar(p["layout"])) for p in (ya + otros)[:20]]
        base = ya[0]["layout"] if ya else self.app.ajustes.get("ultimo_layout")
        hechos, dudosos, malas, error = [], [], [], ""
        for i, (ruta, corto) in enumerate(zip(rutas, acomodo.nombrar(rutas, carpeta)), 1):
            avance(i)
            try:
                lay, seguro = acomodo.acomodar_imagen(ruta, boleta, conocidos, base)
                n = perfiles.guardar(perfiles.libre(perfiles.unir(carpeta, corto)), generar, ruta, lay)
                hechos.append(n)
                if seguro:
                    conocidos.insert(0, (ruta, lay))
                else:
                    dudosos.append(corto)
            except (ValueError, OSError) as ex:
                malas.append(Path(ruta).name)
                error = perfiles.en_espanol(ex)

        def deshacer():
            for n in hechos:
                if perfiles.existe(n):
                    perfiles.borrar_definitivo(perfiles.eliminar(n))  # son copias: las imágenes de donde salieron siguen ahí
                if self.d["estilo"] == n:
                    self.soltar_estilo()
            self.galeria.pintar()

        def terminar():
            if hechos:
                self.galeria.abrir(carpeta or None)
                self.usar_estilo(next(n for n in perfiles.listar(carpeta) if n in hechos))
            revisar = f"Revise con «Acomodar»: {', '.join(dudosos)}" if dudosos else "Ya están acomodados y listos para usar"
            if malas:
                self.app.avisar(f"No se pudo agregar {', '.join(malas)}", "error", [("Deshacer", deshacer)] if hechos else (), detalle=error + (f". Sí se agregaron {_estilos(len(hechos))}" if hechos else ""))
            else:
                self.app.avisar(f"{_estilos(len(hechos))} en «{carpeta or 'Sin carpeta'}»", "aviso" if dudosos else "ok", [("Deshacer", deshacer)], detalle=revisar, segundos=12)
        return terminar

    def elegir_imagen(self):
        ElegirImagen(self.app, self.usar_imagen, self.d["fondo"])

    def usar_imagen(self, ruta):
        """Otra imagen: con un estilo elegido se queda con su acomodo; sin estilo, con el que se guardó junto a ella o el último usado."""
        try:
            abrir(ruta)
        except (ValueError, OSError) as ex:
            return self.app.avisar("No se puede usar esa imagen", "error", detalle=perfiles.en_espanol(ex))
        d = self.d
        if not d["estilo"] and ruta_layout(ruta).exists():
            d["layout"] = cargar_layout(ruta)
        elif not d["layout"]:
            d["layout"] = completar(self.app.ajustes.get("ultimo_layout"))
        d["fondo"] = str(ruta)
        self.refrescar()
        if d["estilo"]:
            corto = perfiles.partes(d["estilo"])[1]
            self.app.avisar("Imagen cambiada solo para esta vez", "info", [(f"Dejarla en «{corto}»", self.guardar_en_estilo)], segundos=12)

    def editar(self, vista="boleta"):
        if not self.d["fondo"]:
            return self._falta_imagen()
        self.app.editar(self, vista)

    def _decir(self, tipo, texto):
        """Lo que falta o salió mal, arriba del botón principal."""
        self.estado.mostrar(tipo, texto)
        self.estado.pack(fill="x", pady=(px(12), 0), before=self.boton)

    def _falta_imagen(self):
        self._decir("aviso", "Primero elija un estilo o una imagen")
        self.zona.ver(self.galeria)

    def terminar_edicion(self, fondo, layout, por_hoja, valores):
        """Lo que se acomodó queda en la página y, si hay un estilo elegido, también en él."""
        self.d.update(fondo=str(fondo), layout=layout, por_hoja=por_hoja, **valores)
        self.app.ajustes["ultimo_layout"] = copy.deepcopy(layout)
        self.guardar_en_estilo()
        self._llenar()
        self.refrescar()

    def guardar_en_estilo(self, avisar=True):
        """Deja el estilo como está en la página. Se puede deshacer: si cambió la imagen, el de antes queda en la papelera.
        avisar=False es al generar: solo se quedan los datos (teléfono, números...), nunca otra imagen."""
        d = self.d
        antes = perfiles.cargar(d["estilo"]) if d["estilo"] else None
        if not antes:
            return
        generar = a_estilo(d) if self.modo == "generar" else antes["generar"]  # en las otras páginas los datos son de esa generación
        otra, mismo = Path(d["fondo"]).resolve() != Path(antes["fondo"]).resolve(), completar(d["layout"]) == completar(antes["layout"])
        if (otra and not avisar) or (not otra and mismo and generar == antes["generar"]):
            return
        n, clave = d["estilo"], None
        try:
            if otra:
                clave = perfiles.eliminar(n)
            perfiles.guardar(n, generar, d["fondo"], d["layout"], -1 if antes["dia"] is None else antes["dia"])
        except (ValueError, OSError) as ex:
            if clave:
                perfiles.restaurar(clave)
            return self.app.avisar("No se pudo guardar en el estilo", "error", detalle=perfiles.en_espanol(ex))
        d["fondo"] = perfiles.cargar(n)["fondo"]
        if otra or not mismo:
            self.galeria.pintar()

        def deshacer():
            if clave:
                perfiles.eliminar(n)
                perfiles.restaurar(clave)
            else:
                perfiles.guardar(n, antes["generar"], antes["fondo"], antes["layout"], -1 if antes["dia"] is None else antes["dia"])
            self.galeria.pintar()
            self.usar_estilo(n)
        if avisar:
            self.app.avisar(f"Cambios guardados en «{perfiles.partes(n)[1]}»", acciones=[("Deshacer", deshacer)])

    def guardar_como(self, fondo, layout, por_hoja, al_terminar=None):
        """El panel para guardar lo que se está viendo como un estilo nuevo."""
        d = {**self.d, "fondo": str(fondo), "layout": layout, "por_hoja": por_hoja}
        antes = perfiles.cargar(d["estilo"]) if d["estilo"] else None
        carpeta = perfiles.partes(d["estilo"])[0] if antes else self.galeria.carpeta if self.galeria.carpeta not in (None, "*") else ""

        def guardar(nombre, dia):
            perfiles.guardar(nombre, a_estilo(d), d["fondo"], layout, dia)
            self.d.update(estilo=nombre, fondo=perfiles.cargar(nombre)["fondo"], layout=copy.deepcopy(layout), por_hoja=por_hoja)
            self.app.ajustes["carpeta_estilos"] = perfiles.partes(nombre)[0] or None
            self.galeria.pintar()
            self._llenar()
            self._sugerir()
            self.refrescar()
            self.app.avisar(f"Se guardó el estilo «{perfiles.partes(nombre)[1]}»", detalle="Guarda la imagen, el acomodo, la hoja, los números y el teléfono")
            if al_terminar:
                al_terminar()
        p = {"fondo": d["fondo"], "layout": layout, "generar": a_estilo(d)}
        FichaEstilo(self.app, "Guardar como estilo", d["estilo"] or f"{carpeta}/" if carpeta else d["estilo"], antes["dia"] if antes else None, d["fondo"],
                    lambda W, H: mini_estilo(p, W, H), guardar)

    # --- hacerlo ---
    def principal(self):
        d = self.d
        if self.modo != "generar" and not self.boletas:
            self.origen.info.mostrar("aviso", "Primero elija la generación de donde salen los números")
            return self.zona.ver(self.origen)
        if self.fecha.campo.malo:
            return self.zona.ver(self.fecha)
        if not d["fondo"]:
            return self._falta_imagen()
        try:
            abrir(d["fondo"])
            Path(d["guardar"]).mkdir(parents=True, exist_ok=True)
        except (ValueError, OSError) as ex:
            return self._decir("error", perfiles.en_espanol(ex))
        d["copias"] = self.copias.valor
        if self.modo == "generar":
            self.guardar_en_estilo(avisar=False)
        copia, fecha = copy.deepcopy(d), fechas.leer(d["fecha"])
        try:
            lista = {"generar": lambda: trabajos.generar(copia, fecha), "cargar": lambda: trabajos.reimprimir(copia, fecha, self.boletas, self.config),
                     "mezclar": lambda: trabajos.solo_mezclar(copia, fecha, self.boletas, self.config)}[self.modo]()
        except (ValueError, OSError) as ex:
            return self._decir("error", perfiles.en_espanol(ex))
        for k in ("telefono", "rifa", "caducidad", "titulo"):
            self.app.recordar(k, d[k])
        for n in d["nombres"][:d["copias"]]:
            self.app.recordar("copia", n)
        if self.modo == "generar" or d["a_mano"]:
            self.app.recordar("guardar", d["guardar"])
            self.app.poner_carpeta("guardar", d["guardar"])
        self.app.encolar(lista, d["estilo"])
        self.refrescar()
