"""Acomodar la plantilla, a ventana completa. Cada cosa se mueve sobre la boleta con el mouse o las flechas y se le da
formato a la derecha. Lo que se ve es lo que se imprime: lo dibuja dibujo.py, igual que el PDF.
Tiene dos vistas: la boleta, y la hoja completa como sale de la impresora (papel, márgenes y cuántas caben)."""
import copy
import random
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser
from tkinter import font as tkfont

from PIL import ImageTk

import dibujo
import estilo as e
import perfiles
from estilo import Boton, Campo, Contador, Deslizador, I, Interruptor, Segmentos, Selector, bloque, etiqueta, parrafo, px, renglon
from imagen import abrir
from impresion import CAMPOS, PAPELES, cargar_layout, completar, con_cuadros, estilo_de, guardar_layout, plan_hoja, ruta_layout
from recuadros import Mapa, repartir

NOMBRES = {"codigo": "Número de serie", "fecha": "Fecha", "telefono": "Teléfono", "rifa": "Nombre de la rifa", "caducidad": "Caducidad"}
DE_PUNTOS = {"Modern", "Roman", "Script", "System", "Terminal", "Fixedsys", "Courier", "MS Serif", "MS Sans Serif", "Small Fonts"}  # no se imprimen
ASAS = {"nw": (0, 0), "n": (.5, 0), "ne": (1, 0), "e": (1, .5), "se": (1, 1), "s": (.5, 1), "sw": (0, 1), "w": (0, .5)}
CURSOR = {"nw": "size_nw_se", "se": "size_nw_se", "ne": "size_ne_sw", "sw": "size_ne_sw", "n": "sb_v_double_arrow", "s": "sb_v_double_arrow",
          "e": "sb_h_double_arrow", "w": "sb_h_double_arrow", "mover": "fleur"}
CM = 2.54


class Colores(tk.Frame):
    """Colores para elegir con un clic: los de la plantilla, los últimos usados, y tomarlo de la imagen con el gotero."""

    def __init__(self, master, editor, color, al_cambiar):
        super().__init__(master, bg=e.fondo_de(master))
        self.ed, self.color, self.al_cambiar = editor, color, al_cambiar
        self.lista = self._lista()  # no cambian de lugar mientras se está eligiendo
        self.cv = tk.Canvas(self, bg=self["bg"], highlightthickness=0, bd=0, height=px(30), cursor="hand2")
        self.cv.pack(fill="x")
        self.cv.bind("<Configure>", lambda ev: self._pintar())
        self.cv.bind("<ButtonRelease-1>", self._clic)
        fila = bloque(self)
        fila.pack(fill="x", pady=(px(8), 0))
        self.hex = Campo(fila, color, al_confirmar=self._escrito, ancho=8)
        self.hex.pack(side="left")
        Boton(fila, "Tomar de la imagen", "gotero", lambda: editor.gotear(self._elegir), ayuda="Haga clic en cualquier parte de la boleta para copiar su color").pack(side="left", padx=px(6))
        Boton(fila, "", "color", self._otro, ayuda="Más colores").pack(side="left")

    def _lista(self):
        ultimos = [c for c in self.ed.app.recientes("color") if c]
        return list(dict.fromkeys(c.upper() for c in [self.color, "#000000", "#FFFFFF", *self.ed.colores(), *ultimos]))

    def _pintar(self):
        cv, lado, paso, W = self.cv, px(26), px(32), self.cv.winfo_width()
        cv.delete("all")
        self.sitios = []
        por_fila = max(1, W // paso)
        lista = self.lista[:por_fila * 2]
        for i, c in enumerate(lista):
            x, y = i % por_fila * paso + 1, i // por_fila * paso + 1
            es = c == self.color.upper()
            e.marco(cv, x, y, x + lado, y + lado, px(6), c, e.TEXTO if es else e.BORDE_CAMPO, g=px(2) if es else 1, tag=f"c{i}")
            self.sitios.append((x, y, c))
        cv.configure(height=((len(lista) - 1) // por_fila + 1) * paso)

    def _clic(self, ev):
        c = next((c for x, y, c in self.sitios if x <= ev.x < x + px(32) and y <= ev.y < y + px(32)), None)
        if c:
            self._elegir(c)

    def _escrito(self, t):
        t = "#" + t.strip().lstrip("#").upper()
        bien = len(t) == 7 and all(c in "0123456789ABCDEF" for c in t[1:])
        self.hex.marcar(not bien)
        if bien and t != self.color.upper():
            self._elegir(t)

    def _otro(self):
        c = colorchooser.askcolor(self.color, parent=self, title="Más colores")[1]
        if c:
            self._elegir(c.upper())

    def _elegir(self, c):
        self.poner(c)
        self.ed.app.recordar("color", c)
        self.al_cambiar(c)

    def poner(self, c):
        self.color = c
        if c.upper() not in self.lista:
            self.lista.insert(0, c.upper())
        self.hex.poner(c)
        self.hex.marcar(False)
        self._pintar()


class Elementos(tk.Canvas):
    """La lista de lo que lleva la boleta. Clic en el nombre lo elige; el ojo lo pone o lo quita."""

    def __init__(self, master, editor):
        super().__init__(master, bg=e.fondo_de(master), highlightthickness=0, bd=0, cursor="hand2", width=px(200))
        self.ed, self._sobre, self.alto = editor, -1, px(36)
        self.bind("<Configure>", lambda ev: self.pintar())
        self.bind("<Motion>", lambda ev: self._encima(ev.y // self.alto))
        self.bind("<Leave>", lambda ev: self._encima(-1))
        self.bind("<ButtonRelease-1>", self._clic)

    def _items(self):
        lay = self.ed.lay
        return ([("caja", i) for i in range(len(lay["cajas"]))] + [("campo", k) for k in ("telefono", "fecha", "rifa", "caducidad", "codigo")]
                + [("libre", i) for i in range(len(lay["libres"]))] + [("qr", None)])

    def _encima(self, i):
        if i != self._sobre:
            self._sobre = i
            self.pintar()

    def _clic(self, ev):
        items, i = self._items(), ev.y // self.alto
        if 0 <= i < len(items):
            if ev.x > self.winfo_width() - px(40) and items[i][0] in ("campo", "qr"):
                self.ed.ver_u_ocultar(items[i])
            else:
                self.ed.elegir(items[i])

    def pintar(self):
        W, items = self.winfo_width(), self._items()
        if W < 40:
            return
        self.configure(height=len(items) * self.alto)
        self.delete("all")
        for i, sel in enumerate(items):
            y, es, visible = i * self.alto, sel == self.ed.sel, self.ed.visible(sel)
            if es or i == self._sobre:
                e.marco(self, 0, y + 1, W, y + self.alto - 1, px(6), e.ACENTO_SUAVE if es else e.HOVER, tag=f"i{i}")
            icono = {"caja": "numeros", "qr": "qr", "libre": "texto"}.get(sel[0]) or {"telefono": "telefono", "fecha": "fecha", "caducidad": "reloj"}.get(sel[1], "texto")
            m = y + self.alto / 2
            self.create_text(px(20), m, text=I[icono], font=e.F["icono"], fill=e.ACENTO_T if es else e.TEXTO_2 if visible else e.TEXTO_3)
            ancho = W - px(40) - (px(34) if sel[0] in ("campo", "qr") else px(8))
            t, letra = self.ed.nombre(sel), e.F["semi" if es else "texto"]
            while letra.measure(t) > ancho and len(t) > 3:
                t = t[:-2].rstrip(" …") + "…"
            self.create_text(px(38), m, text=t, font=letra, fill=e.TEXTO if visible else e.TEXTO_3, anchor="w")
            if sel[0] in ("campo", "qr"):
                self.create_text(W - px(20), m, text=I["ojo" if visible else "oculto"], font=e.F["icono"], fill=e.TEXTO_2 if visible else e.TEXTO_3)


class Editor(tk.Frame):
    def __init__(self, app, pagina, vista="boleta", estado=None):
        """pagina: la de donde se abrió; al terminar recibe el acomodo en pagina.terminar_edicion().
        estado: para volver a abrir con lo que se tenía sin guardar."""
        super().__init__(app, bg=e.FONDO)
        self.app, self.pagina, self.vista, self.sel = app, pagina, vista, None
        self.lay, self.fondo, self.por_hoja, self.boleta = copy.deepcopy(pagina.acomodo()), pagina.d["fondo"], pagina.d["por_hoja"], pagina._para_vista()[0]
        self._hechos, self._deshechos, self._clave, self._cuando = [], [], None, 0
        self._inicio = self._foto_estado()
        if estado:
            self._regresar_a(estado)
        self.z, self.W, self.H, self.hoja_n = 1.0, 0, 0, 0
        self._img = self._mapa = self._gotero = self._pend = self._modo = self._sobre = None
        self._guias, self._link, self._controles = [], self.lay["qr"]["link"], {}
        self._familias = None
        self._barra()
        self._pie()
        self.izq = e.Desplazable(self, px(232))
        self.der = e.Desplazable(self, px(318))
        self.izq.pack(side="left", fill="y", padx=(px(14), 0), pady=px(12))
        self.der.pack(side="right", fill="y", padx=(0, px(6)), pady=px(12))
        self.cv = tk.Canvas(self, bg=e.MESA, highlightthickness=0, bd=0, takefocus=1, xscrollincrement=1, yscrollincrement=1)
        self.cv.pack(side="left", fill="both", expand=True, padx=px(12), pady=px(12))
        self.cv.rodar = lambda d: self.cv.yview_scroll(round(d), "units") or True
        for ev, f in (("<Configure>", lambda ev: self.acercar(self.z)), ("<ButtonPress-1>", self._presionar), ("<B1-Motion>", self._arrastrar),
                      ("<ButtonRelease-1>", self._soltar), ("<Motion>", self._mover_mouse), ("<Double-Button-1>", self._doble),
                      ("<Control-MouseWheel>", self._rueda_zoom), ("<Shift-MouseWheel>", lambda ev: self.cv.xview_scroll(round(-ev.delta * px(96) / 120), "units") or "break")):
            self.cv.bind(ev, f)
        for t, d in {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}.items():
            self.cv.bind(f"<{t}>", lambda ev, d=d: self._flecha(*d, .1))
            self.cv.bind(f"<Shift-{t}>", lambda ev, d=d: self._flecha(*d, 1))
        for t in ("<Delete>", "<BackSpace>"):
            self.cv.bind(t, lambda ev: self.quitar())
        self._teclas = {"<Control-z>": self.deshacer, "<Control-y>": self.rehacer, "<Control-Shift-Z>": self.rehacer, "<Control-d>": self.duplicar, "<Control-s>": self.listo,
                        "<Control-plus>": lambda: self.acercar(self.z * 1.25), "<Control-minus>": lambda: self.acercar(self.z / 1.25), "<Control-Key-0>": lambda: self.acercar(1),
                        "<Escape>": self._escape}
        for t, f in self._teclas.items():
            app.bind(t, lambda ev, f=f: None if e.Dialogo.abiertos or e.Flotante.abierta else (f(), "break")[1])
        self._lado_izquierdo()
        self.lado_derecho()
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.cv.focus_set()

    # --- barra de arriba y de abajo ---
    def _barra(self):
        b = tk.Frame(self, bg=e.LATERAL)
        b.pack(side="top", fill="x")
        b.columnconfigure((0, 2), weight=1)
        izq, der = bloque(b), bloque(b)
        izq.grid(row=0, column=0, sticky="w", padx=px(12), pady=px(9))
        der.grid(row=0, column=2, sticky="e", padx=px(12))
        Boton(izq, "Volver", "volver", self.salir, "sutil", "Salir sin guardar (Esc)").pack(side="left")
        n = self.pagina.d["estilo"]
        carpeta, corto = perfiles.partes(n) if n else ("", Path(self.fondo).stem)
        self.corto = corto if n else ""
        self.b_des = Boton(izq, "", "deshacer", self.deshacer, "sutil", "Deshacer (Ctrl + Z)")
        self.b_des.pack(side="left", padx=(px(8), 0))
        self.b_re = Boton(izq, "", "rehacer", self.rehacer, "sutil", "Rehacer (Ctrl + Y)")
        self.b_re.pack(side="left")
        etiqueta(izq, corto if len(corto) < 24 else corto[:22] + "…", "seccion").pack(side="left", padx=px(10))
        if carpeta and self.app.winfo_width() >= px(1180):
            etiqueta(izq, carpeta[:18], "texto", e.TEXTO_3).pack(side="left")
        self.seg = Segmentos(b, [("boleta", "Boleta", "editar"), ("hoja", "Hoja completa", "hoja")], self.vista, self.cambiar_vista)
        self.seg.grid(row=0, column=1)
        Boton(der, "Guardar" if n else "Listo", "ok", self.listo, "primario", f"Guardar en el estilo «{corto}» (Ctrl + S)" if n else "Usar este acomodo (Ctrl + S)", ancho=120).pack(side="right")
        Boton(der, "Guardar como otro" if n else "Guardar como estilo", "guardar", lambda: self.pagina.guardar_como(self.fondo, copy.deepcopy(self.lay), self.por_hoja, lambda: self.cerrar()),
              ayuda="Guarda todo esto con un nombre para usarlo otra vez").pack(side="right", padx=px(8))
        self._botones()

    def _pie(self):
        b = tk.Frame(self, bg=e.LATERAL)
        b.pack(side="bottom", fill="x")
        zoom = bloque(b)
        zoom.pack(side="right", padx=px(12), pady=px(5))
        Boton(zoom, "", "alejar", lambda: self.acercar(self.z / 1.25), "sutil", "Alejar (Ctrl + −, o Ctrl + rueda)", alto=30).pack(side="left")
        self.pct = etiqueta(zoom, "100 %", "chico_semi", e.TEXTO_2, width=6)
        self.pct.pack(side="left")
        Boton(zoom, "", "acercar", lambda: self.acercar(self.z * 1.25), "sutil", "Acercar (Ctrl + +, o Ctrl + rueda)", alto=30).pack(side="left")
        Boton(zoom, "Ajustar", "ajustar", lambda: self.acercar(1), "sutil", "Ver completa (Ctrl + 0)", alto=30, letra="chico").pack(side="left", padx=(px(4), 0))
        self.aviso = etiqueta(b, "", "chico", e.TEXTO_2, anchor="w")
        self.aviso.pack(side="left", padx=px(18))

    def decir(self, texto="", color=None):
        normal = "Arrastre para mover · Flechas: poquito · Shift + flechas: más · Alt: sin imán · Ctrl + rueda: acercar" if self.vista == "boleta" else ""
        self.aviso.configure(text=texto or normal, fg=color or (e.TEXTO if texto else e.TEXTO_3))

    def _botones(self):
        self.b_des.poner(activo=bool(self._hechos))
        self.b_re.poner(activo=bool(self._deshechos))

    # --- deshacer ---
    def _foto_estado(self):
        return copy.deepcopy(self.lay), self.fondo, self.por_hoja, dict(self.boleta)

    def _regresar_a(self, estado):
        self.lay, self.fondo, self.por_hoja, self.boleta = copy.deepcopy(estado[0]), estado[1], estado[2], dict(estado[3])

    def recordar(self, clave=None):
        """Se llama antes de cada cambio. Los cambios seguidos de lo mismo (deslizar un tamaño) se deshacen juntos."""
        ahora = time.monotonic()
        if not clave or clave != self._clave or ahora - self._cuando > 1.5:
            self._hechos = (self._hechos + [self._foto_estado()])[-100:]
            self._deshechos.clear()
            self._botones()
        self._clave, self._cuando = clave, ahora

    def _saltar(self, de, a):
        if not de:
            return
        a.append(self._foto_estado())
        cambio_fondo = de[-1][1] != self.fondo
        self._regresar_a(de.pop())
        self._clave = None
        if cambio_fondo:
            self._mapa = None
        if self.sel and not self._existe(self.sel):
            self.sel = None
        self._botones()
        self.lado_derecho()
        self.acercar(self.z)

    def deshacer(self):
        self._saltar(self._hechos, self._deshechos)

    def rehacer(self):
        self._saltar(self._deshechos, self._hechos)

    # --- los elementos ---
    def _existe(self, sel):
        return sel[0] in ("qr", "campo") or sel[1] < len(self.lay["cajas" if sel[0] == "caja" else "libres"])

    def visible(self, sel):
        return bool(self.lay["qr"]["link"]) if sel[0] == "qr" else bool(self.lay["campos"].get(sel[1])) if sel[0] == "campo" else True

    def nombre(self, sel):
        if sel[0] == "caja":
            return f"Números, cuadro {sel[1] + 1}"
        if sel[0] == "libre":
            return self.lay["libres"][sel[1]].get("texto", "").strip() or "Texto vacío"
        return "Código QR" if sel[0] == "qr" else NOMBRES[sel[1]]

    def _letra(self, sel):
        """Letra, tamaño y color de un elemento."""
        return (self.lay["numeros"] if sel[0] == "caja" else estilo_de(self.lay, sel[1]) if sel[0] == "campo"
                else {**self.lay["textos"], **self.lay["libres"][sel[1]]} if sel[0] == "libre" else self.lay["qr"])

    def _texto(self, sel):
        return (self.boleta.get(sel[1]) or NOMBRES[sel[1]]) if sel[0] == "campo" else self.lay["libres"][sel[1]].get("texto") or "Escriba el texto"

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

    def _todos(self):
        """Los que se ven, del que está más arriba al que está más abajo."""
        l = self.lay
        return ([("libre", i) for i in reversed(range(len(l["libres"])))] + [("campo", k) for k in reversed(CAMPOS) if l["campos"].get(k)]
                + ([("qr", None)] if l["qr"]["link"] else []) + [("caja", i) for i in reversed(range(len(l["cajas"])))])

    def elegir(self, sel, foco=None):
        if sel and sel[0] == "campo" and not self.visible(sel):
            return self.ver_u_ocultar(sel)
        nuevo = sel != self.sel
        self.sel = sel
        if nuevo or foco:
            self.lado_derecho(foco)
        self.lista.pintar()
        self._marcas()
        self.cv.focus_set() if not foco else None

    def ver_u_ocultar(self, sel):
        """El ojo de la lista: pone o quita un dato de la boleta. Al volver a ponerlo regresa a donde estaba."""
        self.recordar()
        if sel[0] == "qr":
            q = self.lay["qr"]
            if q["link"]:
                self._link, q["link"] = q["link"], ""
            elif self._link or next(iter(self.app.recientes("enlace")), ""):
                q["link"] = self._link or self.app.recientes("enlace")[0]
            self.sel = None
            self.elegir(sel, None if q["link"] else "link")
        elif self.visible(sel):
            self._antes = {**getattr(self, "_antes", {}), sel[1]: self.lay["campos"][sel[1]]}
            self.lay["campos"][sel[1]] = None
            self.sel = None
            self.lado_derecho()
        else:
            self.lay["campos"][sel[1]] = getattr(self, "_antes", {}).get(sel[1]) or [50, 50]
            self.sel = None
            self.elegir(sel)
        self.refrescar()

    def agregar_texto(self):
        self.recordar()
        self.lay["libres"].append({"texto": "", "x": 50, "y": 50, **{**self.lay["textos"], "tamano": max(4, self.lay["textos"]["tamano"])}})
        self.elegir(("libre", len(self.lay["libres"]) - 1), "texto")
        self.refrescar()

    def duplicar(self):
        if self.sel and self.sel[0] == "libre":
            self.recordar()
            t = dict(self.lay["libres"][self.sel[1]])
            t["y"] = min(100, t["y"] + 1.3 * t["tamano"] * self.W / self.H)
            self.lay["libres"].append(t)
            self.elegir(("libre", len(self.lay["libres"]) - 1))
            self.refrescar()

    def quitar(self):
        if not self.sel or self.sel[0] == "caja":
            return
        if self.sel[0] in ("campo", "qr"):
            return self.ver_u_ocultar(self.sel) if self.visible(self.sel) else None
        self.recordar()
        del self.lay["libres"][self.sel[1]]
        self.sel = None
        self.lado_derecho()
        self.refrescar()

    # --- acomodar solo ---
    @property
    def mapa(self):
        if not self._mapa:
            self._mapa = Mapa(self.fondo)
        return self._mapa

    def colores(self):
        try:
            return self.mapa.colores()
        except (ValueError, OSError):
            return []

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

    def acomodar_solo(self):
        """Busca los recuadros de la imagen y centra ahí los números, el teléfono, la fecha..."""
        self.recordar()
        cajas = self.lay["cajas"]
        encontrados = self.mapa.recuadros(len(cajas)) if len(cajas) > 1 else []
        if encontrados:
            tam = min(repartir(r, len(g), self.lay["numeros"]["tamano"], self.W / self.H)[1] for r, g in zip(encontrados, self.boleta["grupos"]))
            self.lay["numeros"]["tamano"] = tam
        n = sum(self._al_recuadro(("caja", i), encontrados[i] if encontrados else None) for i in range(len(cajas)))
        t = sum(self._al_recuadro(("campo", k)) for k in CAMPOS if self.lay["campos"].get(k))
        if n + t:
            self.decir(f"Listo: {n} cuadros de números y {t} textos centrados en sus recuadros. Con Ctrl + Z se deshace.", e.OK)
        else:
            self.deshacer()
            self.decir("No encontré recuadros en esta imagen. Acomódelos arrastrando.", e.AVISO)
        self._cargar_controles()
        self.refrescar()

    # --- lado izquierdo ---
    def _lado_izquierdo(self):
        p = self.izq.interior
        for w in p.winfo_children():
            w.destroy()
        if self.vista == "hoja":
            return
        Boton(p, "Acomodar solo", "varita", self.acomodar_solo, "elegido", "Busca los recuadros de la imagen y centra ahí los números, el teléfono y la fecha", alto=40).pack(fill="x")
        etiqueta(p, "En la boleta", "chico_semi", e.TEXTO_2).pack(anchor="w", pady=(px(16), px(6)))
        self.lista = Elementos(p, self)
        self.lista.pack(fill="x")
        Boton(p, "Agregar texto", "agregar", self.agregar_texto).pack(fill="x", pady=(px(12), 0))
        Boton(p, "Cambiar imagen", "imagen", self._cambiar_imagen).pack(fill="x", pady=(px(8), 0))

    def _cambiar_imagen(self):
        from pagina import ElegirImagen

        def usar(ruta):
            try:
                abrir(ruta)
            except (ValueError, OSError) as ex:
                return self.app.avisar("No se puede usar esa imagen", "error", detalle=perfiles.en_espanol(ex))
            self.recordar()
            if ruta_layout(ruta).exists() and not self.pagina.d["estilo"]:
                self.lay = con_cuadros(cargar_layout(ruta), len(self.boleta["grupos"]))
            self.fondo, self._mapa = str(ruta), None
            self.lado_derecho()
            self.acercar(self.z)
        ElegirImagen(self.app, usar, self.fondo)

    # --- lado derecho: formato de lo elegido ---
    def _objeto(self, sel):
        """El diccionario donde se guarda la letra de un elemento."""
        if sel[0] == "campo":
            est = self.lay["estilos"]
            est[sel[1]] = {**self.lay["textos"], **est.get(sel[1], {})}
            return est[sel[1]]
        return {"caja": self.lay["numeros"], "qr": self.lay["qr"]}.get(sel[0]) or self.lay["libres"][sel[1]]

    def _cambiar(self, clave, valor):
        self.recordar((self.sel, clave))
        if self.sel[0] == "libre" and clave != "texto":
            self.lay["libres"][self.sel[1]] = {**self.lay["textos"], **self.lay["libres"][self.sel[1]]}
        self._objeto(self.sel)[clave] = valor
        self.refrescar()

    def lado_derecho(self, foco=None):
        p = self.der.interior
        for w in p.winfo_children():
            w.destroy()
        self._controles = {}
        self.decir()
        self.der.cv.yview_moveto(0)
        p = bloque(p)
        p.pack(fill="both", expand=True, padx=(px(4), px(10)))
        if self.vista == "hoja":
            self._panel_hoja(p)
        elif self.sel:
            self._panel_elemento(p, foco)
        else:
            etiqueta(p, "Elija algo para darle formato", "seccion").pack(anchor="w")
            parrafo(p, "Haga clic en un número, un texto o el QR, aquí en la boleta o en la lista de la izquierda.", "texto", e.TEXTO_2).pack(fill="x", pady=(px(6), px(16)))
            for tecla, que in (("Acomodar solo", "centra todo en los recuadros de la imagen"), ("Arrastrar", "mueve; se pega al centro y a las orillas de lo demás"),
                               ("Esquinas", "cambian el tamaño"), ("Flechas", "mueven poquito; con Shift, más"), ("Ctrl + Z", "deshace"), ("Ctrl + rueda", "acerca y aleja")):
                f = bloque(p)
                f.pack(fill="x", pady=px(4))
                etiqueta(f, tecla, "chico_semi", e.TEXTO, width=14, anchor="w").pack(side="left", anchor="n")
                parrafo(f, que, "chico", e.TEXTO_2).pack(side="left", fill="x", expand=True)

    def familias(self):
        """Las letras instaladas, con las últimas usadas al principio."""
        if self._familias is None:
            self._familias = sorted((f for f in set(tkfont.families(self)) if not f.startswith("@") and f not in DE_PUNTOS), key=str.lower)
        ultimas = [f for f in self.app.recientes("fuente") if f in self._familias]
        return [(f, f, None, "reloj") for f in ultimas] + [(f, f) for f in self._familias if f not in ultimas]

    def _panel_elemento(self, p, foco):
        sel, tipo, letra = self.sel, self.sel[0], self._letra(self.sel)
        c = self._controles

        def poner(nombre, titulo, hacer, ayuda=None, arriba=14):
            f = renglon(p, titulo, hacer, ayuda, arriba)
            f.pack(fill="x")
            c[nombre] = f.pieza
            return f.pieza

        cab = bloque(p)
        cab.pack(fill="x")
        etiqueta(cab, self.nombre(sel) if tipo != "libre" else "Texto", "seccion").pack(side="left")
        if tipo == "libre":
            Boton(cab, "", "quitar", self.quitar, "sutil", "Quitar (Supr)", alto=30).pack(side="right")
            Boton(cab, "", "copiar", self.duplicar, "sutil", "Duplicar (Ctrl + D)", alto=30).pack(side="right")
        elif tipo != "caja":
            Boton(cab, "", "oculto", self.quitar, "sutil", "Quitar de la boleta (Supr)", alto=30).pack(side="right")
        if tipo == "caja":
            parrafo(p, "La letra, el tamaño y el color son los mismos en todos los cuadros.").pack(fill="x", pady=(px(4), 0))
        elif tipo == "campo" and sel[1] in ("fecha", "codigo"):
            parrafo(p, "Sale de la fecha del sorteo." if sel[1] == "fecha" else "Se calcula solo y es distinto en cada boleta: sirve para reconocer boletas falsas.").pack(fill="x", pady=(px(4), 0))
        elif tipo == "campo":
            def valor(t):
                self.recordar((sel, "valor"))
                self.boleta[sel[1]] = t
                self.refrescar()
            poner("valor", "Lo que se imprime", lambda m: Campo(m, self.boleta.get(sel[1], ""), "Vacío: no se imprime", valor, recientes=lambda: self.app.recientes(sel[1]),
                                                                olvidar=lambda v: self.app.olvidar(sel[1], v)), arriba=8)
        elif tipo == "libre":
            poner("texto", "Lo que se imprime", lambda m: Campo(m, letra["texto"], "Escriba el texto", lambda t: (self._cambiar("texto", t), self.lista.pintar())), arriba=8)
        else:
            def enlace(t):
                self.recordar((sel, "link"))
                self.lay["qr"]["link"] = t.strip()
                self.lista.pintar()
                self.refrescar()
            poner("link", "Enlace que abre", lambda m: Campo(m, letra["link"], "Página, WhatsApp, Facebook...", enlace, lambda t: self.app.recordar("enlace", t.strip()),
                                                             recientes=lambda: self.app.recientes("enlace"), olvidar=lambda v: self.app.olvidar("enlace", v)),
                  "El QR no caduca: funciona mientras el enlace exista.", 8)
        if tipo != "qr":
            def fuente(f):
                self.app.recordar("fuente", f)
                self._cambiar("fuente", f)
            propia = next((f for f in self.familias() if f[0].lower() == letra["fuente"].lower()), (letra["fuente"],))[0]
            poner("fuente", "Letra", lambda m: Selector(m, self.familias, propia, fuente, buscar=True, letras=True))
        lo, hi = (3, 60) if tipo == "qr" else (1, 20)

        def tamano(m):
            f = bloque(m)
            c["tamano_n"] = Contador(f, letra["tamano"], .5, 100, .1, lambda v: (self._cambiar("tamano", v), c["tamano_d"].poner(v)), 1, ancho=5)
            c["tamano_n"].pack(side="right", padx=(px(10), 0))
            c["tamano_d"] = Deslizador(f, letra["tamano"], lo, hi, .1, lambda v: (self._cambiar("tamano", v), c["tamano_n"].poner(v)))
            c["tamano_d"].pack(side="left", fill="x", expand=True)
            return f
        poner("tamano", "Tamaño", tamano)
        if tipo != "qr":
            c["negrita"] = Interruptor(p, "Negrita", letra["negrita"], lambda v: self._cambiar("negrita", v))
            c["negrita"].pack(anchor="w", pady=(px(12), 0))
        poner("color", "Color", lambda m: Colores(m, self, letra.get("color") or "#000000", lambda v: self._cambiar("color", v)))
        if tipo in ("campo", "libre"):
            Boton(p, "Usar esta letra en todos los textos", "texto", self._misma_letra, "sutil").pack(anchor="w", pady=(px(8), 0))

        etiqueta(p, "Lugar", "chico_semi", e.TEXTO_2).pack(anchor="w", pady=(px(16), px(5)))
        f = bloque(p)
        f.pack(fill="x")
        f.columnconfigure((0, 1), weight=1, uniform="l")
        for i, (k, t) in enumerate((("x", "A lo ancho"), ("y", "A lo alto")) + ((("ancho", "Ancho"), ("alto", "Alto")) if tipo == "caja" else ())):
            g = bloque(f)
            g.grid(row=i // 2, column=i % 2, sticky="we", padx=(0, px(5)) if i % 2 == 0 else (px(5), 0), pady=(0, px(8)))
            etiqueta(g, t, "chico", e.TEXTO_3).pack(anchor="w", pady=(0, px(3)))
            c[k] = Contador(g, 0, -50 if k in "xy" else 2, 150, .1, lambda v, k=k: self._lugar(k, v), 1, " %", ancho=6)
            c[k].pack(fill="x")
        Boton(p, "Centrar en su recuadro", "varita", self._centrar_uno, ayuda="Busca el recuadro de la imagen donde está y lo centra ahí").pack(fill="x", pady=(px(4), 0))
        Boton(p, "Centrar a lo ancho de la boleta", "centro_h", self._centrar_ancho).pack(fill="x", pady=(px(8), 0))
        if tipo == "caja" and len(self.lay["cajas"]) > 1:
            Boton(p, "Mismo tamaño en todos los cuadros", "copiar", self._mismo_tamano).pack(fill="x", pady=(px(8), 0))
        self._cargar_controles()
        if foco and foco in c:
            c[foco].ent.focus_set()

    def _cargar_controles(self):
        """Pone en los controles el lugar y tamaño que tiene ahora lo elegido (al arrastrar o deshacer)."""
        c = self._controles
        if not self.sel or "x" not in c or not self.H:
            return
        r, letra = self.rect(self.sel), self._letra(self.sel)
        centro = self.sel[0] != "qr"
        c["x"].poner((r[0] + r[2]) / 2 if centro else r[0])
        c["y"].poner((r[1] + r[3]) / 2 if centro else r[1])
        if "ancho" in c:
            c["ancho"].poner(r[2] - r[0])
            c["alto"].poner(r[3] - r[1])
        c["tamano_n"].poner(letra["tamano"])
        c["tamano_d"].poner(letra["tamano"])

    def _lugar(self, k, v):
        self.recordar((self.sel, "lugar"))
        r, centro = self.rect(self.sel), self.sel[0] != "qr"
        w, h = r[2] - r[0], r[3] - r[1]
        if k == "x":
            self._en(self.sel, v - w / 2 if centro else v, r[1])
        elif k == "y":
            self._en(self.sel, r[0], v - h / 2 if centro else v)
        else:  # crece desde el centro
            w2, h2 = (v, h) if k == "ancho" else (w, v)
            cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            self._en(self.sel, cx - w2 / 2, cy - h2 / 2, cx + w2 / 2, cy + h2 / 2)
        self.refrescar()

    def _centrar_uno(self):
        self.recordar()
        if not self._al_recuadro(self.sel):
            self._hechos.pop()
            self._botones()
            return self.decir("Aquí no encontré un recuadro cerrado. Muévalo encima de uno e intente otra vez.", e.AVISO)
        self.decir("Centrado en su recuadro", e.OK)
        self._cargar_controles()
        self.refrescar()

    def _centrar_ancho(self):
        self.recordar()
        r = self.rect(self.sel)
        self._en(self.sel, 50 - (r[2] - r[0]) / 2, r[1])
        self._cargar_controles()
        self.refrescar()

    def _mismo_tamano(self):
        self.recordar()
        a = self.rect(self.sel)
        w, h = a[2] - a[0], a[3] - a[1]
        for i in range(len(self.lay["cajas"])):
            r = self.rect(("caja", i))
            cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            self._en(("caja", i), cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        self.refrescar()

    def _misma_letra(self):
        self.recordar()
        nueva = {k: self._letra(self.sel)[k] for k in ("fuente", "color", "negrita")}
        self.lay["textos"].update(nueva)
        for est in (*self.lay["estilos"].values(), *self.lay["libres"]):
            est.update(nueva)
        self.decir("Todos los textos tienen ahora esta letra y este color", e.OK)
        self.refrescar()

    # --- lado derecho: la hoja ---
    def _panel_hoja(self, p):
        h = self.lay["hoja"]

        def cambio(clave, valor):
            self.recordar(("hoja", clave))
            if clave == "por_hoja":
                self.por_hoja = valor
            else:
                h[clave] = valor
            self.lay["hoja"] = h
            self._medidas()
            self.acercar(self.z)

        def poner(titulo, hacer, ayuda=None, arriba=14):
            f = renglon(p, titulo, hacer, ayuda, arriba)
            f.pack(fill="x")
            return f.pieza
        etiqueta(p, "Hoja", "seccion").pack(anchor="w")
        poner("Papel", lambda m: Segmentos(m, list(PAPELES), h["papel"], lambda v: cambio("papel", v)), arriba=10)
        poner("Posición", lambda m: Segmentos(m, ["Horizontal", "Vertical"], h["orientacion"], lambda v: cambio("orientacion", v)))
        poner("Boletas por hoja", lambda m: Contador(m, self.por_hoja, 1, 30, al_cambiar=lambda v: cambio("por_hoja", v)))
        f = bloque(p)
        f.pack(fill="x")
        f.columnconfigure((0, 1), weight=1, uniform="h")
        cm = lambda m, k, hasta: Contador(m, h[k] * CM, 0, hasta, .05, lambda v: cambio(k, round(v / CM, 4)), 2, " cm", ancho=6)
        renglon(f, "Margen", lambda m: cm(m, "margen", 5), arriba=14).grid(row=0, column=0, sticky="we", padx=(0, px(5)))
        renglon(f, "Entre boletas", lambda m: cm(m, "separacion", 5), arriba=14).grid(row=0, column=1, sticky="we", padx=(px(5), 0))
        Interruptor(p, "Centrar en la hoja", h.get("centrar", False), lambda v: cambio("centrar", v)).pack(anchor="w", pady=(px(14), 0))
        parrafo(p, "Sin centrar, lo que sobra de papel queda abajo.").pack(fill="x", pady=(px(3), 0))
        medidas = bloque(p)

        def a_medida(si):
            if si:
                plan = plan_hoja(self.lay, self.fondo, self.por_hoja)
                self.recordar()
                h.update(ancho=plan["ancho"], alto=plan["alto"])
            elif h["ancho"] or h["alto"]:
                self.recordar()
                h.update(ancho=0.0, alto=0.0)
            for w in medidas.winfo_children():
                w.destroy()
            if si:
                medidas.pack(fill="x", before=self.plan)
                medidas.columnconfigure((0, 1), weight=1, uniform="m")
                renglon(medidas, "Ancho", lambda m: cm(m, "ancho", 40), arriba=8).grid(row=0, column=0, sticky="we", padx=(0, px(5)))
                renglon(medidas, "Alto", lambda m: cm(m, "alto", 40), arriba=8).grid(row=0, column=1, sticky="we", padx=(px(5), 0))
            else:
                medidas.pack_forget()
            self._medidas()
            self.acercar(self.z)
        poner("Tamaño de la boleta", lambda m: Segmentos(m, [(False, "Lo más grande"), (True, "A mi medida")], bool(h["ancho"] or h["alto"]), a_medida))
        self.plan = e.Estado(p)
        self.plan.pack(fill="x", pady=(px(16), 0))
        if h["ancho"] or h["alto"]:
            a_medida_ya = dict(h)
            a_medida(True)
            h.update(a_medida_ya)
            self._hechos and self._hechos.pop()
            self._botones()
        n = len(self.pagina.boletas) if self.pagina.modo == "cargar" else 0
        if n > self.por_hoja:
            f = bloque(p)
            f.pack(fill="x", pady=(px(16), 0))
            total = -(-n // self.por_hoja)
            etiqueta(f, "Ver hoja").pack(side="left")
            Contador(f, self.hoja_n + 1, 1, total, al_cambiar=lambda v: (setattr(self, "hoja_n", v - 1), self.refrescar()), ancho=6).pack(side="left", padx=px(10))
            etiqueta(f, f"de {total:,}", color=e.TEXTO_2).pack(side="left")
        self._medidas()

    def _medidas(self):
        try:
            p = plan_hoja(self.lay, self.fondo, self.por_hoja)
        except (ValueError, OSError) as ex:
            return self.plan.mostrar("error", perfiles.en_espanol(ex))
        im = abrir(self.fondo)
        texto = f"{p['columnas']} columnas × {p['filas']} filas. Cada boleta mide {p['ancho'] * CM:.1f} × {p['alto'] * CM:.1f} cm"
        if not p["cabe"]:
            self.plan.mostrar("error", texto + ". Así no caben: se cortarían. Baje la medida, el margen o las boletas por hoja.")
        elif abs(p["ancho"] / p["alto"] / (im.width / im.height) - 1) > .02:
            self.plan.mostrar("aviso", texto + ". Con esa medida la imagen se estira.")
        else:
            self.plan.mostrar("ok", texto)

    # --- la mesa: dibujo y zoom ---
    def cambiar_vista(self, v):
        self.vista = v
        self.seg.poner(v)
        self.z = 1.0
        self.cv.delete("all")
        self._img = None
        self._lado_izquierdo()
        self.lado_derecho()
        self.izq.pack_forget() if v == "hoja" else self.izq.pack(side="left", fill="y", padx=(px(14), 0), pady=px(12), before=self.cv)
        self.acercar(1)

    def acercar(self, z, en=None):
        """z: 1 es la boleta (o la hoja) completa. en: punto de la mesa que se queda en su lugar."""
        cw, ch = self.cv.winfo_width(), self.cv.winfo_height()
        if cw < 50 or ch < 50:
            return
        self.z = max(1, min(6, z))
        if self.vista == "hoja":
            iw, ih = plan_hoja(self.lay, self.fondo, self.por_hoja)["papel"]
        else:
            iw, ih = abrir(self.fondo).size
        k = min((cw - px(44)) / iw, (ch - px(44)) / ih) * self.z
        k = min(k, 2600 / max(iw, ih))
        antes, ex, ey = (self.W, self.H), *(en or (cw / 2, ch / 2))
        x, y = self.cv.canvasx(ex), self.cv.canvasy(ey)
        self.W, self.H = max(20, round(iw * k)), max(20, round(ih * k))
        mx, my = max(px(22), (cw - self.W) / 2), max(px(22), (ch - self.H) / 2)
        self.cv.configure(scrollregion=(-mx, -my, self.W + mx, self.H + my))
        if antes[0]:
            total_x, total_y = self.W + 2 * mx, self.H + 2 * my
            self.cv.xview_moveto((x * self.W / antes[0] - ex + mx) / total_x)
            self.cv.yview_moveto((y * self.H / antes[1] - ey + my) / total_y)
        self.pct.configure(text=f"{self.z * 100:.0f} %")
        self.pintar()
        self._cargar_controles()

    def _rueda_zoom(self, ev):
        self.acercar(self.z * 1.15 ** (ev.delta / 120), (ev.x, ev.y))
        return "break"

    def refrescar(self):
        """Vuelve a dibujar en cuanto se pueda; si llegan muchos cambios seguidos se dibuja el último."""
        if not self._pend:
            self._pend = e.luego(self, 8, self.pintar)

    def pintar(self):
        e.no_luego(self, self._pend)
        self._pend = None
        if not self.W:
            return self.acercar(self.z)
        if self.vista == "hoja":
            im = dibujo.dibujar_hoja(self._hoja(), self.lay, self.fondo, self.por_hoja, self.W / plan_hoja(self.lay, self.fondo, self.por_hoja)["papel"][0])
        else:
            im = dibujo.dibujar(self.boleta, self.lay, self.fondo, self.W, self.H)
        if self._img and (self._img.width(), self._img.height()) == im.size:
            self._img.paste(im)
        else:
            self._img = ImageTk.PhotoImage(im)
            self.cv.delete("img")
            self.cv.create_image(0, 0, image=self._img, anchor="nw", tags="img")
            self.cv.tag_lower("img")
        self._marcas()

    def _hoja(self):
        """Las boletas de la hoja que se está viendo: las de verdad al volver a imprimir, o de ejemplo."""
        n = self.por_hoja
        if self.pagina.modo == "cargar" and self.pagina.boletas:
            self.hoja_n = min(self.hoja_n, (len(self.pagina.boletas) - 1) // n)
            return [{**self.boleta, "grupos": b["grupos"], "codigo": b["codigo"]} for b in self.pagina.boletas[self.hoja_n * n:(self.hoja_n + 1) * n]]
        rng, largo = random.Random(7), len(self.boleta["grupos"][0][0])
        return [{**self.boleta, "grupos": [[f"{rng.randrange(10 ** largo):0{largo}d}" for _ in g] for g in self.boleta["grupos"]]} for _ in range(n)]

    def _px(self, r):
        return r[0] * self.W / 100, r[1] * self.H / 100, r[2] * self.W / 100, r[3] * self.H / 100

    def _marcas(self):
        """Contornos, esquinas para cambiar tamaño y guías, encima de la boleta."""
        cv = self.cv
        cv.delete("marca")
        if self.vista == "hoja" or not self.W:
            return
        for k in CAMPOS:  # datos con lugar pero vacíos: se ve dónde irían
            if self.lay["campos"].get(k) and not self.boleta.get(k):
                x0, y0, x1, y1 = self._px(self.rect(("campo", k)))
                cv.create_rectangle(x0, y0, x1, y1, outline="#8A9097", dash=(3, 3), tags="marca")
                cv.create_text((x0 + x1) / 2, (y0 + y1) / 2, text=NOMBRES[k], font=e.F["chico"], fill="#8A9097", tags="marca")
        for i in range(len(self.lay["cajas"])):
            if self.sel != ("caja", i):
                cv.create_rectangle(*self._px(self.rect(("caja", i))), outline="#7D8790", dash=(4, 4), tags="marca")
        if self._sobre and self._sobre != self.sel and self._existe(self._sobre):
            cv.create_rectangle(*self._px(self.rect(self._sobre)), outline=e.ACENTO, tags="marca")
        for eje, v in self._guias:
            p = v * (self.W if eje == "x" else self.H) / 100
            cv.create_line(*((p, 0, p, self.H) if eje == "x" else (0, p, self.W, p)), fill="#E5399A", tags="marca")
        if self.sel and self._existe(self.sel) and self.visible(self.sel):
            x0, y0, x1, y1 = self._px(self.rect(self.sel))
            cv.create_rectangle(x0, y0, x1, y1, outline=e.ACENTO, width=2, tags="marca")
            a = px(4)
            for n in self._asas(self.sel):
                fx, fy = ASAS[n]
                x, y = x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy
                cv.create_rectangle(x - a, y - a, x + a, y + a, fill="#FFFFFF", outline=e.ACENTO, tags="marca")
            if self.sel[0] == "caja":
                cv.create_text(x0 + px(8), y0 + px(3), text=self.sel[1] + 1, anchor="nw", font=e.F["chico_semi"], fill=e.ACENTO, tags="marca")

    def _asas(self, sel):
        return list(ASAS) if sel[0] == "caja" else ["nw", "ne", "se", "sw"]

    # --- mouse ---
    def _que_hay(self, ev):
        """(elemento, "mover" o la esquina) bajo el mouse, o (None, None)."""
        x, y, t = self.cv.canvasx(ev.x), self.cv.canvasy(ev.y), px(7)
        if self.sel and self._existe(self.sel) and self.visible(self.sel):
            x0, y0, x1, y1 = self._px(self.rect(self.sel))
            for n in self._asas(self.sel):
                fx, fy = ASAS[n]
                if abs(x - x0 - (x1 - x0) * fx) <= t and abs(y - y0 - (y1 - y0) * fy) <= t:
                    return self.sel, n
            if x0 <= x <= x1 and y0 <= y <= y1 and self.sel[0] != "caja":
                return self.sel, "mover"
        for sel in self._todos():
            x0, y0, x1, y1 = self._px(self.rect(sel))
            if x0 - 2 <= x <= x1 + 2 and y0 - 2 <= y <= y1 + 2:
                return sel, "mover"
        return None, None

    def _mover_mouse(self, ev):
        if self.vista == "hoja":
            return
        if self._gotero:
            c = self.mapa.color(self.cv.canvasx(ev.x) * 100 / self.W, self.cv.canvasy(ev.y) * 100 / self.H)
            return self.decir(f"Haga clic para usar este color: {c}  (Esc para cancelar)")
        sel, modo = self._que_hay(ev)
        self.cv.configure(cursor=CURSOR.get(modo, "arrow"))
        if sel != self._sobre:
            self._sobre = sel
            self._marcas()

    def _presionar(self, ev):
        self.cv.focus_set()
        self._ini = (ev.x, ev.y)
        if self.vista == "hoja":
            self._modo = "pasear"
            return self.cv.scan_mark(ev.x, ev.y)
        if self._gotero:
            f, self._gotero = self._gotero, None
            self.cv.configure(cursor="arrow")
            self.decir()
            return f(self.mapa.color(self.cv.canvasx(ev.x) * 100 / self.W, self.cv.canvasy(ev.y) * 100 / self.H))
        sel, self._modo = self._que_hay(ev)
        self.elegir(sel)
        if sel:
            self._r, self._t, self._estado_antes = self.rect(sel), self._letra(sel).get("tamano", 1), self._foto_estado()
        else:  # en lo vacío se arrastra la mesa
            self._modo = "pasear"
            self.cv.scan_mark(ev.x, ev.y)

    def _arrastrar(self, ev):
        if self._modo == "pasear":
            return self.cv.scan_dragto(ev.x, ev.y, gain=1)
        if not self.sel or not self._modo or (self._estado_antes and abs(ev.x - self._ini[0]) + abs(ev.y - self._ini[1]) < 3):
            return
        if self._estado_antes:  # el primer movimiento de verdad: un clic no cuenta como cambio
            self._hechos, self._estado_antes, self._clave = (self._hechos + [self._estado_antes])[-100:], None, None
            self._deshechos.clear()
            self._botones()
        dx, dy, r, sel = (ev.x - self._ini[0]) * 100 / self.W, (ev.y - self._ini[1]) * 100 / self.H, self._r, self.sel
        sin_iman = ev.state & 0x20000  # Alt
        self._guias = []
        if self._modo == "mover":
            x0, y0 = r[0] + dx, r[1] + dy
            if ev.state & 1:  # Shift: derecho, sin desviarse
                x0, y0 = (x0, r[1]) if abs(dx * self.W) > abs(dy * self.H) else (r[0], y0)
            if not sin_iman:
                ix, iy = self._iman([x0, y0, x0 + r[2] - r[0], y0 + r[3] - r[1]])
                x0, y0 = x0 + ix, y0 + iy
            w, h = r[2] - r[0], r[3] - r[1]
            self._en(sel, min(max(x0, -w / 2), 100 - w / 2), min(max(y0, -h / 2), 100 - h / 2))
        elif sel[0] == "caja":
            n = list(r)
            for letra, i, d, t in (("w", 0, dx, 1), ("e", 2, dx, 1), ("n", 1, dy, 1), ("s", 3, dy, 1)):
                if letra in self._modo:
                    n[i] = r[i] + d
            n[0], n[1] = min(n[0], n[2] - 3) if "w" in self._modo else n[0], min(n[1], n[3] - 2) if "n" in self._modo else n[1]
            n[2], n[3] = max(n[2], n[0] + 3), max(n[3], n[1] + 2)
            self._en(sel, *n)
        else:  # texto o QR: crece parejo
            w = max(1e-6, r[2] - r[0])
            hacia = dx if "e" in self._modo else -dx
            k = max(.05, 1 + hacia * (1 if sel[0] == "qr" else 2) / w)
            tam = round(max(3 if sel[0] == "qr" else 1, min(100, self._t * k)), 1)
            self._objeto(sel)["tamano"] = tam
            if sel[0] == "qr":
                a = self.rect(sel)
                self._en(sel, r[0] if "e" in self._modo else r[2] - (a[2] - a[0]), r[1] if "s" in self._modo else r[3] - (a[3] - a[1]))
        self._cargar_controles()
        self.refrescar()

    def _soltar(self, ev):
        self._modo, self._estado_antes = None, None
        if self._guias:
            self._guias = []
            self._marcas()

    def _iman(self, r):
        """Cuánto mover para pegarse al centro de la boleta, a otro elemento o al centro del recuadro de la imagen."""
        otros = [self.rect(s) for s in self._todos() if s != self.sel]
        try:
            s = self.mapa.recuadro((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, (r[3] - r[1]) * .5 if self.sel[0] != "caja" else 3)
        except (ValueError, OSError):
            s = None
        res = []
        for eje, a, b, largo in (("x", 0, 2, self.W), ("y", 1, 3, self.H)):
            centros, orillas = [50] + [(o[a] + o[b]) / 2 for o in otros], [v for o in otros for v in (o[a], o[b])]
            if s:
                centros.insert(0, (s[a] + s[b]) / 2)
            mio, tol = (r[a] + r[b]) / 2, px(6) * 100 / largo
            opciones = [(abs(c - mio), i, c - mio, c) for i, c in enumerate(centros)] + [(abs(o - v) + tol * .3, 99, o - v, o) for o in orillas for v in (r[a], r[b])]
            mejor = min(opciones, default=(99,))
            if mejor[0] <= tol:
                self._guias.append((eje, mejor[3]))
                res.append(mejor[2])
            else:
                res.append(0)
        return res

    def _doble(self, ev):
        """Doble clic en un texto: a escribirlo. También cuenta como apretar, por si es "clic y enseguida arrastrar"."""
        self._presionar(ev)
        if self.sel:
            foco = {"campo": "valor", "libre": "texto", "qr": "link"}.get(self.sel[0])
            if foco in self._controles:
                self._controles[foco].ent.focus_set()
                self._controles[foco].ent.select_range(0, "end")

    def _flecha(self, dx, dy, paso):
        if self.sel and self.vista == "boleta" and self.visible(self.sel):
            self.recordar((self.sel, "flechas"))
            r = self.rect(self.sel)
            self._en(self.sel, r[0] + dx * paso, r[1] + dy * paso)
            self._cargar_controles()
            self.refrescar()
        return "break"

    def gotear(self, elegir):
        """El siguiente clic en la boleta toma el color de la imagen."""
        self._gotero = elegir
        self.cv.configure(cursor="crosshair")
        self.decir("Haga clic en la boleta, sobre el color que quiera copiar (Esc para cancelar)")

    # --- terminar ---
    def _escape(self):
        if self._gotero:
            self._gotero = None
            self.cv.configure(cursor="arrow")
            return self.decir()
        if self.sel:
            return self.elegir(None)
        self.salir()

    def cambiado(self):
        return self._foto_estado() != self._inicio

    def salir(self):
        """Sale sin guardar. Si había cambios se pueden recuperar desde el aviso."""
        estado = self._foto_estado() if self.cambiado() else None
        self.cerrar()
        if estado:
            self.app.avisar("No se guardaron los cambios", "info", [("Recuperarlos", lambda: self.app.editar(self.pagina, estado=estado))], segundos=12)

    def listo(self):
        if not (perfiles.IMAGENES.resolve() in Path(self.fondo).resolve().parents):
            try:
                guardar_layout(self.fondo, self.lay)  # se recuerda para la próxima vez que use esta imagen
            except OSError:
                pass  # carpeta de solo lectura
        valores = {k: self.boleta.get(k, "") for k in ("telefono", "rifa", "caducidad")}
        self.cerrar()
        self.pagina.terminar_edicion(self.fondo, completar(self.lay), self.por_hoja, valores)

    def cerrar(self):
        for t in self._teclas:
            self.app.unbind(t)
        self.app.editor = None
        self.destroy()
