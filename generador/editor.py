"""Editor visual de plantillas: acomoda cuadros de números y textos sobre el fondo, con fuentes, colores y medidas de hoja.
Guarda todo en <fondo>.json, junto a la imagen. Las posiciones se guardan en % de la boleta."""
import copy
import math
import random
import sys
import tempfile
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk
from tkinter import font as tkfont

import estilo as e
from estilo import Boton, Desplazable, campo, encabezado, pasos, tarjeta
from imagen import TIPOS, a_png, qr_png_b64
from impresion import CAMPOS, LAYOUT_DEFAULT, PAPELES, cargar_layout, completar, generar_html, guardar_layout

EJEMPLO = {"codigo": "51251026426052267", "fecha": "15/06/2026", "telefono": "0000000000",
           "rifa": "Nombre de la rifa", "caducidad": "Caduca en 2 días"}
LIENZO_ALTO, LIENZO_ANCHO = 640, 470  # máximo; en pantallas bajas se achica
ASA = 8  # tamaño en px del cuadrito para cambiar tamaño


class Editor(tk.Frame):
    def __init__(self, master, al_terminar=None, al_guardar_estilo=None):
        """al_terminar(fondo, layout, columnas, boletas_por_hoja): se llama con el botón "Siguiente"."""
        super().__init__(master, bg=e.FONDO, padx=32, pady=24)
        self.fondo, self.lay, self.img, self.sel, self._cargando = None, None, None, None, False
        self.al_terminar = al_terminar
        cab = tk.Frame(self, bg=e.FONDO)
        cab.pack(fill="x")
        encabezado(cab, "Acomodar plantilla", "Arrastre los cuadros y los textos sobre la imagen. La esquina de cada "
                   "cuadro cambia su tamaño").pack(side="left", anchor="w")
        if al_terminar:
            Boton(cab, "Siguiente: elegir dónde guardar", "siguiente", self._terminar, primario=True).pack(
                side="right", anchor="s")
        pasos(self, 2).pack(anchor="w", pady=(16, 16))
        barra = tk.Frame(self, bg=e.FONDO)
        barra.pack(fill="x", pady=(0, 12))
        Boton(barra, "Cambiar imagen", "imagen", self.abrir).pack(side="left")
        Boton(barra, "Vista previa de impresión", "ojo", self.vista_previa).pack(side="left", padx=(8, 0))
        if al_guardar_estilo:
            Boton(barra, "Guardar como estilo", "perfil", lambda: self.lay and al_guardar_estilo(
                self.fondo, self.lay, max(1, self.por_hoja.get()))).pack(side="left", padx=(8, 0))
        self.lbl = tk.Label(barra, text="", font=e.F["chico"], fg=e.TEXTO_3, bg=e.FONDO)
        self.lbl.pack(side="left", padx=16)

        cuerpo = tk.Frame(self, bg=e.FONDO)
        cuerpo.pack(fill="both", expand=True)
        marco = tk.Frame(cuerpo, bg=e.SUPERFICIE, highlightthickness=1, highlightbackground=e.BORDE)
        marco.pack(side="left", anchor="n")
        # lo que deja libre la pantalla bajo el encabezado, la barra y la barra de tareas
        self.lienzo_alto = max(300, min(LIENZO_ALTO, self.winfo_screenheight() - 340))
        self.lienzo_ancho = round(self.lienzo_alto * LIENZO_ANCHO / LIENZO_ALTO)
        self.cv = tk.Canvas(marco, width=self.lienzo_ancho, height=self.lienzo_alto, bg=e.SUPERFICIE, highlightthickness=0)
        self.cv.pack(padx=16, pady=16)
        self.cv.bind("<ButtonPress-1>", self._presionar)
        self.cv.bind("<B1-Motion>", self._arrastrar)
        panel = Desplazable(cuerpo, 380)
        panel.pack(side="left", fill="both", expand=True, padx=(16, 0))
        self._panel(panel.interior)

    # --- panel de opciones ----------------------------------------------------------------------
    def _var(self, tipo, ruta, valor):
        """Variable de tk que escribe en self.lay[ruta[0]][ruta[1]] cada vez que cambia."""
        v = tipo(value=valor)
        def cambio(*_):
            if self._cargando or not self.lay:
                return
            try:
                self.lay[ruta[0]][ruta[1]] = v.get()
            except (tk.TclError, ValueError):
                return  # número a medio escribir
            self.dibujar()
        v.trace_add("write", cambio)
        self.vars[ruta] = v
        return v

    def _seccion(self, p, icono, titulo, descripcion=None):
        t, c = tarjeta(p, icono, titulo, descripcion)
        t.pack(fill="x", pady=(0, 12))
        return c

    def _panel(self, p):
        self.vars = {}
        fuentes = sorted(f for f in set(tkfont.families()) if not f.startswith("@"))

        c = self._seccion(p, "numeros", "Cuadros de números", "Un cuadro por grupo de números")
        fila = tk.Frame(c, bg=e.SUPERFICIE)
        fila.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
        Boton(fila, "Agregar", "agregar", self.agregar_cuadro).pack(side="left")
        Boton(fila, "Quitar seleccionado", "quitar", self.quitar_cuadro).pack(side="left", padx=(8, 0))
        self.muestra = tk.IntVar(value=5)
        campo(c, 1, "Números de muestra", ttk.Spinbox(c, from_=1, to=25, width=6, textvariable=self.muestra,
                                                      command=self.dibujar))

        c = self._seccion(p, "seleccion", "Elemento seleccionado", "Posición y tamaño en % de la boleta")
        self.sel_lbl = tk.Label(c, text="Haga clic en un cuadro o texto", font=e.F["texto"], fg=e.TEXTO_3, bg=e.SUPERFICIE)
        self.sel_lbl.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        c.columnconfigure(1, weight=0)
        self.pos = {}
        for i, k in enumerate(["X", "Y", "Ancho", "Alto"]):
            tk.Label(c, text=k, font=e.F["chico"], fg=e.TEXTO_2, bg=e.SUPERFICIE).grid(row=1, column=i, sticky="w")
            self.pos[k] = tk.DoubleVar()
            ttk.Spinbox(c, from_=0, to=100, increment=0.5, width=5, textvariable=self.pos[k]).grid(
                row=2, column=i, sticky="w", padx=(0, 8))
        fila = tk.Frame(c, bg=e.SUPERFICIE)
        fila.grid(row=3, column=0, columnspan=4, sticky="w", pady=(12, 0))
        Boton(fila, "Aplicar", "ok", self.aplicar_posicion).pack(side="left")

        for icono, titulo, clave in [("fuente", "Letra de los números", "numeros"), ("texto", "Letra de los textos", "textos")]:
            c = self._seccion(p, icono, titulo)
            campo(c, 0, "Fuente", ttk.Combobox(c, values=fuentes, width=20,
                                               textvariable=self._var(tk.StringVar, (clave, "fuente"), "Arial")))
            campo(c, 1, "Tamaño", ttk.Spinbox(c, from_=0.5, to=30, increment=0.2, width=6,
                                              textvariable=self._var(tk.DoubleVar, (clave, "tamano"), 5)),
                  "En % del ancho de la boleta")
            color = self._var(tk.StringVar, (clave, "color"), "#000000")
            fila = tk.Frame(c, bg=e.SUPERFICIE)
            muestra = tk.Frame(fila, width=24, height=24, bg="#000000", highlightthickness=1, highlightbackground=e.BORDE_CAMPO)
            muestra.pack(side="left")
            color.trace_add("write", lambda *_, m=muestra, v=color: m.config(bg=v.get()))
            Boton(fila, "Elegir color", "color", lambda v=color: self._elegir_color(v)).pack(side="left", padx=(8, 0))
            campo(c, 2, "Color", fila)
            campo(c, 3, "Estilo", ttk.Checkbutton(c, text="Negrita", variable=self._var(tk.BooleanVar, (clave, "negrita"), True)))

        c = self._seccion(p, "datos", "Textos que se imprimen", "Marque los que quiera en la boleta y arrástrelos a su lugar")
        self.mostrar = {}
        nombres = {"codigo": "Código", "fecha": "Fecha", "telefono": "Teléfono", "rifa": "Nombre de la rifa",
                   "caducidad": "Caducidad"}
        for i, campo_ in enumerate(CAMPOS):
            self.mostrar[campo_] = tk.BooleanVar()
            ttk.Checkbutton(c, text=nombres[campo_], variable=self.mostrar[campo_],
                            command=lambda k=campo_: self._mostrar_campo(k)).grid(
                row=i // 2, column=i % 2, sticky="w", pady=(0, 6), padx=(0, 16))

        c = self._seccion(p, "qr", "Código QR", "Deje el enlace vacío para no imprimir QR. Arrástrelo sobre la "
                          "imagen; la esquina cambia su tamaño")
        campo(c, 0, "Enlace", ttk.Entry(c, textvariable=self._var(tk.StringVar, ("qr", "link"), "")))
        campo(c, 1, "Tamaño", ttk.Spinbox(c, from_=3, to=60, increment=0.5, width=6,
                                          textvariable=self._var(tk.DoubleVar, ("qr", "tamano"), 14)),
              "Lado en % del ancho de la boleta")

        c = self._seccion(p, "hoja", "Hoja", "Medidas en pulgadas. Ancho y alto en 0: la boleta toma el mayor "
                          "tamaño que cabe sin deformar la imagen")
        campo(c, 0, "Papel", ttk.Combobox(c, values=list(PAPELES), width=12, state="readonly",
                                          textvariable=self._var(tk.StringVar, ("hoja", "papel"), "Carta")))
        campo(c, 1, "Orientación", ttk.Combobox(c, values=["Horizontal", "Vertical"], width=12, state="readonly",
                                                textvariable=self._var(tk.StringVar, ("hoja", "orientacion"), "Horizontal")))
        self.por_hoja = tk.IntVar(value=4)
        campo(c, 2, "Boletas por hoja", ttk.Spinbox(c, from_=1, to=30, width=6, textvariable=self.por_hoja))
        for i, (texto, k, ayuda) in enumerate([("Margen", "margen", "Borde blanco alrededor de la hoja"),
                                               ("Separación", "separacion", "Espacio entre boletas para cortar"),
                                               ("Ancho de boleta", "ancho", None), ("Alto de boleta", "alto", None)], 3):
            campo(c, i, texto, ttk.Spinbox(c, from_=0, to=14, increment=0.05, width=6,
                                           textvariable=self._var(tk.DoubleVar, ("hoja", k), 0)), ayuda)
        self.columnas = tk.IntVar(value=2)  # ya no se muestra: las columnas se calculan solas al imprimir

    def _elegir_color(self, var):
        c = colorchooser.askcolor(var.get(), parent=self)[1]
        if c:
            var.set(c)

    def _mostrar_campo(self, campo):
        if self._cargando or not self.lay:
            return
        if self.mostrar[campo].get():
            self.lay["campos"][campo] = self.lay["campos"].get(campo) or [50, 50]
        else:
            self.lay["campos"][campo] = None
        self.dibujar()

    # --- archivo ----------------------------------------------------------------------------------
    def abrir(self, ruta=None, layout=None):
        """layout: acomodo fijo (de un estilo) en lugar del guardado junto a la imagen."""
        ruta = ruta or filedialog.askopenfilename(filetypes=TIPOS, initialdir=Path(sys.executable if getattr(sys, "frozen", False) else __file__).parent / "fondos")
        if not ruta:
            return False
        try:
            png = a_png(ruta)
            img = tk.PhotoImage(file=str(png))
        except (ValueError, RuntimeError, tk.TclError, OSError) as e:
            messagebox.showerror("Error", f"No se pudo abrir el fondo.\n{e}", parent=self)
            return False
        # tk solo escala por fracciones enteras (zoom a / subsample b): se elige la mayor que quepa
        a, b = max(((a, b) for a in range(1, 4) for b in range(1, 13)
                    if img.width() * a / b <= self.lienzo_ancho and img.height() * a / b <= self.lienzo_alto),
                   key=lambda t: t[0] / t[1], default=(1, math.ceil(img.height() / self.lienzo_alto)))
        img = img.zoom(a) if a > 1 else img
        self.img = img.subsample(b) if b > 1 else img
        self.W, self.H = self.img.width(), self.img.height()
        self.cv.config(width=self.W, height=self.H)
        self.fondo, self.sel = Path(ruta), None
        self.lay = completar(copy.deepcopy(layout)) if layout else cargar_layout(ruta)
        self._cargando = True
        for (grupo, k), v in self.vars.items():
            v.set(self.lay[grupo][k])
        for campo in CAMPOS:
            self.mostrar[campo].set(bool(self.lay["campos"].get(campo)))
        self._cargando = False
        guardado = " · acomodo del estilo" if layout else (" · acomodo guardado la última vez" if self.fondo.with_suffix(".json").exists() else "")
        self.lbl["text"] = self.fondo.name + guardado
        self._ajustar_cuadros()
        self.dibujar()
        return True

    def preparar(self, fondo, grupos, nums_por_grupo, columnas, por_hoja, layout=None):
        """Deja el editor listo para una generación: tantos cuadros como grupos, muestra con sus números."""
        self.grupos = grupos
        self.muestra.set(nums_por_grupo)
        self.columnas.set(columnas)
        self.por_hoja.set(por_hoja)
        return self.abrir(fondo, layout)

    def _ajustar_cuadros(self):
        """Un cuadro por grupo: quita los que sobran y agrega los que faltan."""
        n = getattr(self, "grupos", None)
        if not n:
            return
        cajas = self.lay["cajas"][:n]
        while len(cajas) < n:
            k = len(cajas)
            base = LAYOUT_DEFAULT["cajas"]
            cajas.append(list(base[k]) if k < len(base) else [10 + 20 * (k % 4), 30 + 10 * (k // 4), 28 + 20 * (k % 4), 80])
        self.lay["cajas"] = cajas

    def _terminar(self):
        if not self.lay:
            return messagebox.showerror("Error", "Primero abra un fondo", parent=self)
        if len(self.lay["cajas"]) < getattr(self, "grupos", 0):
            return messagebox.showerror("Error", f"Hacen falta {self.grupos} cuadros (uno por grupo).", parent=self)
        try:
            cols, por_hoja = max(1, self.columnas.get()), max(1, self.por_hoja.get())
        except tk.TclError:
            return messagebox.showerror("Error", "Columnas y boletas por hoja deben ser números", parent=self)
        guardar_layout(self.fondo, self.lay)  # se recuerda para la próxima vez que use este fondo
        self.al_terminar(self.fondo, self.lay, cols, por_hoja)

    def vista_previa(self):
        if not self.lay:
            return messagebox.showerror("Error", "Primero abra un fondo")
        n = max(1, self.muestra.get())
        boletas = [{"grupos": [[f"{random.randrange(100000):05d}" for _ in range(n)] for _ in self.lay["cajas"]], **EJEMPLO}
                   for _ in range(max(1, self.por_hoja.get()))]
        salida = Path(tempfile.gettempdir()) / "vista_previa_boletas.html"
        try:
            generar_html(boletas, self.fondo, salida, max(1, self.columnas.get()), len(boletas), layout=self.lay)
        except (ValueError, RuntimeError) as e:
            return messagebox.showerror("Error", str(e))
        webbrowser.open(salida.as_uri())

    # --- dibujo -----------------------------------------------------------------------------------
    def _font(self, e):
        return (e["fuente"], -max(1, round(e["tamano"] * self.W / 100)), "bold" if e["negrita"] else "normal")

    def dibujar(self):
        cv = self.cv
        cv.delete("all")
        if not self.img:
            return
        cv.create_image(0, 0, image=self.img, anchor="nw")
        W, H, n = self.W, self.H, max(1, self.muestra.get() or 1)
        fn, num = self._font(self.lay["numeros"]), self.lay["numeros"]
        for i, (x0, y0, x1, y1) in enumerate(self.lay["cajas"]):
            X0, Y0, X1, Y1 = x0 * W / 100, y0 * H / 100, x1 * W / 100, y1 * H / 100
            color = e.ACENTO if self.sel == ("caja", i) else e.TEXTO_2
            cv.create_rectangle(X0, Y0, X1, Y1, outline=color, width=2, dash="" if self.sel == ("caja", i) else (5, 3))
            cv.create_rectangle(X1 - ASA, Y1 - ASA, X1, Y1, fill=color, outline="")
            cv.create_text(X0 + 3, Y0 + 2, text=str(i + 1), anchor="nw", fill=color, font=e.F["semi"])
            for j in range(n):  # mismo reparto que la impresión (space-evenly)
                cv.create_text((X0 + X1) / 2, Y0 + (j + 1) * (Y1 - Y0) / (n + 1), text=f"{(j * 13579 + i) % 100000:05d}",
                               font=fn, fill=num["color"])
        ft, tx = self._font(self.lay["textos"]), self.lay["textos"]
        for campo, pos in self.lay["campos"].items():
            if pos:
                item = cv.create_text(pos[0] * W / 100, pos[1] * H / 100, text=EJEMPLO[campo], anchor="s", font=ft,
                                      fill=tx["color"], tags=(f"campo_{campo}",))
                if self.sel == ("campo", campo):
                    cv.create_rectangle(*cv.bbox(item), outline=e.ACENTO, width=2)
        q = self.lay["qr"]
        if q["link"]:
            X, Y, S = q["x"] * W / 100, q["y"] * H / 100, max(8, q["tamano"] * W / 100)
            clave = (q["link"], round(S))
            if getattr(self, "_qr_clave", None) != clave:  # rehacer la imagen solo si cambió enlace o tamaño
                self._qr_img, self._qr_clave = tk.PhotoImage(data=qr_png_b64(q["link"], round(S))), clave
            cv.create_image(X, Y, image=self._qr_img, anchor="nw")
            color = e.ACENTO if self.sel == ("qr", None) else e.TEXTO_2
            cv.create_rectangle(X, Y, X + S, Y + S, outline=color, width=2)
            cv.create_rectangle(X + S - ASA, Y + S - ASA, X + S, Y + S, fill=color, outline="")

    # --- selección y arrastre ---------------------------------------------------------------------
    def _presionar(self, ev):
        if not self.lay:
            return
        self.sel, self._modo = None, None
        q = self.lay["qr"]
        if q["link"]:  # el QR va encima de todo
            X, Y, S = q["x"] * self.W / 100, q["y"] * self.H / 100, q["tamano"] * self.W / 100
            if X + S - ASA - 2 <= ev.x <= X + S + 2 and Y + S - ASA - 2 <= ev.y <= Y + S + 2:
                self.sel, self._modo = ("qr", None), "tamano"
            elif X <= ev.x <= X + S and Y <= ev.y <= Y + S:
                self.sel, self._modo = ("qr", None), "mover"
        for campo, pos in self.lay["campos"].items():  # los textos van encima de los cuadros
            bb = pos and self.cv.bbox(f"campo_{campo}")
            if not self.sel and bb and bb[0] <= ev.x <= bb[2] and bb[1] <= ev.y <= bb[3]:
                self.sel, self._modo = ("campo", campo), "mover"
        if not self.sel:
            for i, (x0, y0, x1, y1) in reversed(list(enumerate(self.lay["cajas"]))):
                X0, Y0, X1, Y1 = x0 * self.W / 100, y0 * self.H / 100, x1 * self.W / 100, y1 * self.H / 100
                if X1 - ASA - 2 <= ev.x <= X1 + 2 and Y1 - ASA - 2 <= ev.y <= Y1 + 2:
                    self.sel, self._modo = ("caja", i), "tamano"
                    break
                if X0 <= ev.x <= X1 and Y0 <= ev.y <= Y1:
                    self.sel, self._modo = ("caja", i), "mover"
                    break
        self._ini = (ev.x, ev.y, copy.deepcopy(self._geom()))
        self._mostrar_posicion()
        self.dibujar()

    def _geom(self):
        if not self.sel:
            return None
        tipo, k = self.sel
        if tipo == "qr":
            q = self.lay["qr"]
            return [q["x"], q["y"], q["tamano"]]
        return self.lay["cajas"][k] if tipo == "caja" else self.lay["campos"][k]

    def _arrastrar(self, ev):
        if not self.sel:
            return
        x, y, g = self._ini
        dx, dy = (ev.x - x) * 100 / self.W, (ev.y - y) * 100 / self.H
        lim = lambda v: round(min(100, max(0, v)), 1)
        tipo, k = self.sel
        if tipo == "qr":
            if self._modo == "tamano":
                self.lay["qr"]["tamano"] = lim(max(3, g[2] + dx))
                self.vars[("qr", "tamano")].set(self.lay["qr"]["tamano"])
            else:
                self.lay["qr"].update(x=lim(g[0] + dx), y=lim(g[1] + dy))
        elif tipo == "campo":
            self.lay["campos"][k] = [lim(g[0] + dx), lim(g[1] + dy)]
        elif self._modo == "tamano":
            self.lay["cajas"][k] = [g[0], g[1], lim(max(g[0] + 2, g[2] + dx)), lim(max(g[1] + 2, g[3] + dy))]
        else:
            dx, dy = min(max(dx, -g[0]), 100 - g[2]), min(max(dy, -g[1]), 100 - g[3])
            self.lay["cajas"][k] = [lim(g[0] + dx), lim(g[1] + dy), lim(g[2] + dx), lim(g[3] + dy)]
        self._mostrar_posicion()
        self.dibujar()

    def _mostrar_posicion(self):
        g = self._geom()
        if not g:
            self.sel_lbl["text"] = "Haga clic en un cuadro o texto"
            return
        tipo, k = self.sel
        self.sel_lbl["text"] = {"caja": f"Cuadro {k + 1}" if tipo == "caja" else "", "campo": f"Texto: {k}", "qr": "Código QR"}[tipo]
        vals = ([g[0], g[1], g[2] - g[0], g[3] - g[1]] if tipo == "caja" else
                [g[0], g[1], g[2], g[2]] if tipo == "qr" else [g[0], g[1], 0, 0])
        for key, v in zip(["X", "Y", "Ancho", "Alto"], vals):
            self.pos[key].set(round(v, 1))

    def aplicar_posicion(self):
        if not self.sel:
            return
        try:
            x, y, w, h = (self.pos[k].get() for k in ["X", "Y", "Ancho", "Alto"])
        except tk.TclError:
            return messagebox.showerror("Error", "Escriba números válidos")
        tipo, k = self.sel
        if tipo == "qr":
            self.lay["qr"].update(x=x, y=y)
            self.vars[("qr", "tamano")].set(max(3, w))
        elif tipo == "caja":
            self.lay["cajas"][k] = [x, y, min(100, x + max(1, w)), min(100, y + max(1, h))]
        else:
            self.lay["campos"][k] = [x, y]
        self.dibujar()

    def agregar_cuadro(self):
        if not self.lay:
            return messagebox.showerror("Error", "Primero abra un fondo")
        self.lay["cajas"].append([40, 40, 60, 60])
        self.sel = ("caja", len(self.lay["cajas"]) - 1)
        self._mostrar_posicion()
        self.dibujar()

    def quitar_cuadro(self):
        if self.sel and self.sel[0] == "caja":
            del self.lay["cajas"][self.sel[1]]
            self.sel = None
            self._mostrar_posicion()
            self.dibujar()
