"""Generador de Boletas: ventana principal. Ejecutar: python app.py"""
import copy
import os
import random
import subprocess
import sys
import time
import zipfile
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import estilo as e
from editor import Editor
from estilo import Boton, Desplazable, Estado, aplicar_tema, campo, encabezado, pasos, tarjeta
from imagen import TIPOS
from impresion import exportar_pdf, generar_html
import perfiles
from perfiles import cargar_ajustes, guardar_ajustes
from imagen import qr_png_b64
from motor import (Motor, buscar_numero, cargar_generacion, guardar_generacion, guardar_sobrantes,
                   repetidos, validar_codigo)

# junto al .exe cuando está empaquetado (ahí viven fondos/ y los acomodos guardados), si no junto a este archivo
AQUI = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
RECURSOS = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "recursos"  # logo: va dentro del exe
INTRO_SEG = 2.5
VERSION = "1.0.0"


def carpeta_del_dia(base):
    """Crea dentro de base una carpeta con la fecha de hoy (06-12-2026, 06-12-2026 (2), ...)."""
    nombre = date.today().strftime("%d-%m-%Y")
    ruta, i = Path(base) / nombre, 2
    while ruta.exists():
        ruta, i = Path(base) / f"{nombre} ({i})", i + 1
    ruta.mkdir()
    return str(ruta)


def ajustar_a_pantalla(win, ancho, alto):
    """Tamaño deseado, pero nunca más grande que la pantalla (deja lugar para la barra de tareas)."""
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    w, h = min(ancho, sw - 40), min(alto, sh - 100)
    win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 30)}")


def leer_fecha(texto):
    return datetime.strptime(texto.strip(), "%d/%m/%Y").date()


SIN_ESTILO = "Sin estilo"
NAV = [("generar", "Generar boletas", "_pag_generar"), ("cargar", "Volver a imprimir", "_pag_cargar"),
       ("buscar", "Buscar número", "_pag_buscar"), ("verificar", "Verificar código", "_pag_verificar"),
       ("repetidos", "Revisar repetidos", "_pag_repetidos"), ("qr", "Código QR", "_pag_qr"),
       ("personalizar", "Personalizar", "_pag_personalizar")]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.ajustes = cargar_ajustes()
        # pantallas bajas (laptop): arranca un poco más chico si el usuario no ha elegido tamaño
        zoom = self.ajustes.get("zoom") or (90 if self.winfo_screenheight() < 800 else 100)
        aplicar_tema(self, zoom)
        self.title(f"Generador de boletas {VERSION}")
        self.withdraw()
        self.iconphoto(True, tk.PhotoImage(master=self, file=str(RECURSOS / "logo_220.png")))
        intro, inicio = self._intro(), time.monotonic()
        ajustar_a_pantalla(self, 1120, 860)
        self.minsize(720, 480)
        self.boletas, self.config_gen = [], {}

        lateral = tk.Frame(self, bg=e.LATERAL, width=248)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)
        marca = tk.Frame(lateral, bg=e.LATERAL)
        marca.pack(fill="x", padx=20, pady=(24, 20))
        self._logo_chico = tk.PhotoImage(master=self, file=str(RECURSOS / "logo_40.png"))
        tk.Label(marca, image=self._logo_chico, bg=e.LATERAL).pack(side="left", padx=(0, 10))
        textos = tk.Frame(marca, bg=e.LATERAL)
        textos.pack(side="left")
        tk.Label(textos, text="Generador de boletas", font=e.F["seccion"], fg=e.TEXTO, bg=e.LATERAL).pack(anchor="w")
        tk.Label(textos, text="koy · rifas y sorteos", font=e.F["chico"], fg=e.TEXTO_3, bg=e.LATERAL).pack(anchor="w")

        contenido = tk.Frame(self, bg=e.FONDO)
        contenido.pack(side="left", fill="both", expand=True)
        contenido.rowconfigure(0, weight=1)
        contenido.columnconfigure(0, weight=1)
        self.paginas, self.nav = {}, {}
        for clave, texto, crear in NAV:
            marco = Desplazable(contenido, 600)  # cada página se desplaza si no cabe en la pantalla
            marco.grid(row=0, column=0, sticky="nsew")
            pag = tk.Frame(marco.interior, bg=e.FONDO)
            pag.pack(fill="both", expand=True, padx=32, pady=28)
            getattr(self, crear)(pag)
            self.paginas[clave] = marco
            self.nav[clave] = self._item_nav(lateral, clave, texto)
        self._aplicar_perfil()
        self.ir("generar")
        while time.monotonic() - inicio < INTRO_SEG:  # la intro se queda lo suficiente para leerla
            self.update()
            time.sleep(0.02)
        intro.destroy()
        self.ok = self._pedir_clave()
        if self.ok:
            self.deiconify()

    def _intro(self):
        """Pantalla de carga: logo, nombre y frase mientras se arma la ventana."""
        w = tk.Toplevel(self, bg=e.SUPERFICIE, highlightthickness=1, highlightbackground=e.BORDE)
        w.overrideredirect(True)
        ancho, alto = 520, 470
        w.geometry(f"{ancho}x{alto}+{(w.winfo_screenwidth() - ancho) // 2}+{(w.winfo_screenheight() - alto) // 2}")
        self._logo_intro = tk.PhotoImage(master=self, file=str(RECURSOS / "logo_220.png"))
        tk.Label(w, image=self._logo_intro, bg=e.SUPERFICIE).pack(pady=(40, 20))
        tk.Label(w, text="koy - software de libertad", font=e.F["titulo"], fg=e.TEXTO, bg=e.SUPERFICIE).pack()
        tk.Label(w, text="El software debería ser para todos, no solo para quienes pueden pagarlo",
                 font=e.F["chico"], fg=e.TEXTO_3, bg=e.SUPERFICIE, wraplength=420, justify="center").pack(pady=(8, 0))
        tk.Label(w, text=f"versión {VERSION}", font=e.F["chico"], fg=e.TEXTO_3, bg=e.SUPERFICIE).pack(side="bottom", pady=(0, 16))
        barra = ttk.Progressbar(w, mode="indeterminate", length=160)
        barra.pack(side="bottom", pady=(0, 10))
        barra.start(12)
        w.update()
        return w

    def _pedir_clave(self):
        """Si el usuario puso contraseña, la pide antes de mostrar el programa. False si cancela."""
        guardada = self.ajustes.get("clave")
        if not guardada:
            return True
        aviso = "Escriba la contraseña:"
        while True:
            clave = simpledialog.askstring("Generador de boletas", aviso, show="*", parent=self)
            if clave is None:
                self.destroy()
                return False
            if perfiles.clave_correcta(clave, guardada):
                return True
            aviso = "Contraseña incorrecta. Intente otra vez:"

    # --- navegación ---------------------------------------------------------------------------
    def _item_nav(self, lateral, clave, texto):
        fila = tk.Frame(lateral, bg=e.LATERAL, cursor="hand2")
        fila.pack(fill="x", padx=8, pady=2)
        barra = tk.Frame(fila, bg=e.LATERAL, width=3)
        barra.pack(side="left", fill="y", pady=8)
        ico = tk.Label(fila, text=e.I[clave], font=e.F["icono"], fg=e.TEXTO_2, bg=e.LATERAL, width=2)
        ico.pack(side="left", padx=(10, 6), pady=7)
        lbl = tk.Label(fila, text=texto, font=e.F["texto"], fg=e.TEXTO, bg=e.LATERAL, anchor="w")
        lbl.pack(side="left", fill="x")
        partes = (fila, barra, ico, lbl)
        for w in partes:
            w.bind("<Button-1>", lambda ev: self.ir(clave))
            w.bind("<Enter>", lambda ev: self._pintar_nav(clave, hover=True))
            w.bind("<Leave>", lambda ev: self._pintar_nav(clave))
        return partes

    def _pintar_nav(self, clave, hover=False):
        fila, barra, ico, lbl = self.nav[clave]
        activo = clave == self.actual
        bg = e.SUPERFICIE if activo else (e.HOVER if hover else e.LATERAL)
        for w in (fila, ico, lbl):
            w.configure(bg=bg)
        barra.configure(bg=e.ACENTO if activo else bg)
        ico.configure(fg=e.ACENTO if activo else e.TEXTO_2)
        lbl.configure(font=e.F["semi"] if activo else e.F["texto"])

    def ir(self, clave):
        self.actual = clave
        self.paginas[clave].tkraise()
        for k in self.nav:
            self._pintar_nav(k)

    # --- utilidades ---------------------------------------------------------------------------
    def _combo(self, f, valores, inicial, ancho=20):
        c = ttk.Combobox(f, values=valores, width=ancho, state="readonly")
        c.set(inicial)
        return c

    # --- estilos guardados ---------------------------------------------------------------------
    def _selector_perfil(self, master, bg=e.FONDO):
        f = tk.Frame(master, bg=bg)
        tk.Label(f, text=e.I["perfil"], font=e.F["icono"], fg=e.TEXTO_2, bg=bg).pack(side="left")
        tk.Label(f, text="Estilo", font=e.F["texto"], fg=e.TEXTO_2, bg=bg).pack(side="left", padx=(8, 8))
        c = ttk.Combobox(f, textvariable=self.perfil, state="readonly", width=22,
                         postcommand=lambda: c.configure(values=[SIN_ESTILO] + perfiles.listar()))
        c.pack(side="left")
        c.bind("<<ComboboxSelected>>", lambda ev: self._aplicar_perfil())
        Boton(f, "Eliminar", "quitar", self._eliminar_perfil).pack(side="left", padx=(8, 0))
        return f

    def _aplicar_perfil(self):
        """Llena los datos de generación y la imagen con los del estilo elegido."""
        p = perfiles.cargar(self.perfil.get())
        if not p:
            self.perfil.set(SIN_ESTILO)
            return
        g = p["generar"]
        for combo, k in [(self.g_dig, "digitos"), (self.g_nb, "numeros"), (self.g_grupos, "grupos"),
                         (self.g_hoja, "por_hoja"), (self.g_modo, "modo"), (self.g_rep, "reparto")]:
            combo.set(g.get(k, combo.get()))
        self.g_sec.set(g.get("secuencia", True))
        for entrada, k in [(self.g_tel, "telefono"), (self.g_rifa, "rifa"), (self.g_cad, "caducidad")]:
            entrada.delete(0, "end")
            entrada.insert(0, g.get(k, ""))
        self.g_fondo.set(p["fondo"])
        self.c_fondo.set(p["fondo"])

    def _eliminar_perfil(self):
        nombre = self.perfil.get()
        if nombre == SIN_ESTILO:
            return
        if messagebox.askyesno("Eliminar estilo", f"¿Eliminar el estilo \"{nombre}\"? No se puede deshacer."):
            perfiles.eliminar(nombre)
            self.perfil.set(SIN_ESTILO)

    def _guardar_perfil(self, fondo, layout, por_hoja, parent):
        """Guarda lo que está en pantalla (datos + imagen + acomodo + hoja) como un estilo con nombre."""
        actual = self.perfil.get()
        nombre = simpledialog.askstring("Guardar como estilo", "Nombre del estilo:", parent=parent,
                                        initialvalue="" if actual == SIN_ESTILO else actual)
        if not nombre:
            return
        if nombre in perfiles.listar() and nombre != actual and not messagebox.askyesno(
                "Guardar como estilo", f"Ya existe \"{nombre}\". ¿Reemplazarlo?", parent=parent):
            return
        generar = {"digitos": self.g_dig.get(), "numeros": self.g_nb.get(), "grupos": self.g_grupos.get(),
                   "por_hoja": str(por_hoja), "secuencia": self.g_sec.get(), "modo": self.g_modo.get(),
                   "reparto": self.g_rep.get(), "telefono": self.g_tel.get(), "rifa": self.g_rifa.get(),
                   "caducidad": self.g_cad.get()}
        try:
            self.perfil.set(perfiles.guardar(nombre, generar, fondo, copy.deepcopy(layout)))
        except (ValueError, OSError) as ex:
            return messagebox.showerror("Error", f"No se pudo guardar el estilo.\n{ex}", parent=parent)
        messagebox.showinfo("Estilo guardado", f"Se guardó \"{self.perfil.get()}\". Elíjalo en Estilo para usarlo "
                            "las próximas veces.", parent=parent)

    def _layout_perfil(self, fondo):
        """El acomodo fijo del estilo, solo si se usa la imagen del estilo (otra imagen lleva otro acomodo)."""
        p = perfiles.cargar(self.perfil.get())
        if p and Path(fondo).resolve() == Path(p["fondo"]).resolve():
            return p["layout"]
        return None

    def _selector_fondo(self, cuerpo, var):
        fr = tk.Frame(cuerpo, bg=e.SUPERFICIE)
        ttk.Entry(fr, textvariable=var).pack(side="left", fill="x", expand=True)
        Boton(fr, "Examinar", "carpeta", lambda: self._elegir_fondo(var)).pack(side="left", padx=(8, 0))
        return fr

    def _elegir_fondo(self, var):
        ruta = filedialog.askopenfilename(initialdir=AQUI / "fondos", filetypes=TIPOS)
        if ruta:
            var.set(ruta)

    def _abrir_editor(self, fondo, grupos, nums_por_grupo, cols, por_hoja, siguiente):
        """Paso 2: ventana del editor de plantilla. siguiente(fondo, layout, cols, por_hoja) se llama al pulsar Generar."""
        layout = self._layout_perfil(fondo)
        win = tk.Toplevel(self)
        win.title("Acomodar plantilla")
        win.configure(bg=e.FONDO)
        ajustar_a_pantalla(win, 1180, 860)
        win.transient(self)

        def terminar(*args):
            win.destroy()
            siguiente(*args)

        ed = Editor(win, al_terminar=terminar,
                    al_guardar_estilo=lambda f, lay, ph: self._guardar_perfil(f, lay, ph, win))
        ed.pack(fill="both", expand=True)
        if not ed.preparar(fondo, grupos, nums_por_grupo, cols, por_hoja, layout):
            win.destroy()
            return
        if self.q_usar.get() and self.q_link.get().strip():  # el QR de la página Código QR va en la plantilla
            ed.vars[("qr", "link")].set(self.q_link.get().strip())
        win.grab_set()
        self.editor_win = ed  # para pruebas

    def _imprimir(self, boletas, fondo, cols, por_hoja, carpeta, layout=None):
        ruta = Path(carpeta) / "impresion.html"
        try:
            hojas = generar_html(boletas, fondo, ruta, cols, por_hoja, layout=layout)
            self.config(cursor="watch")
            self.update()
            pdf = ruta.with_suffix(".pdf")
            hay_pdf = exportar_pdf(ruta, pdf)
        except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            messagebox.showerror("Error", f"No se pudo generar la impresión.\n{e}")
            return
        finally:
            self.config(cursor="")
        if hay_pdf:
            texto = (f"Impresión de {hojas} hojas guardada en:\n{pdf}\n\nAl imprimir el PDF elija "
                     "'Tamaño real' (100%), no 'Ajustar'. ¿Desea abrirlo?")
        else:
            texto = (f"Impresión de {hojas} hojas guardada en:\n{ruta}\n\nNo se encontró Edge/Chrome para hacer el PDF. "
                     "Al imprimir elija Márgenes: Ninguno, Escala: 100% y Gráficos de fondo. ¿Desea abrirlo?")
        if messagebox.askyesno("Información", texto):
            os.startfile(pdf if hay_pdf else ruta)

    # --- página generar ------------------------------------------------------------------------
    def _pag_generar(self, p):
        encabezado(p, "Generar boletas", "Configure los números y los datos. Después acomodará la plantilla y "
                   "elegirá dónde guardar").pack(anchor="w")
        fila = tk.Frame(p, bg=e.FONDO)
        fila.pack(fill="x", pady=(16, 20))
        pasos(fila, 1).pack(side="left")
        self.perfil = tk.StringVar(value=SIN_ESTILO)
        self._selector_perfil(fila).pack(side="right")
        rejilla = tk.Frame(p, bg=e.FONDO)
        rejilla.pack(fill="x")
        rejilla.columnconfigure((0, 1), weight=1, uniform="col")

        t, c = tarjeta(rejilla, "numeros", "Números", "Cuántos números lleva cada boleta y cómo se reparten")
        t.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.g_dig = campo(c, 0, "Dígitos", self._combo(c, ["3", "4", "5"], "5"), "5 dígitos: del 00000 al 99999")
        self.g_nb = campo(c, 1, "Números por boleta", self._combo(c, [str(i) for i in range(1, 26)], "20"))
        self.g_grupos = campo(c, 2, "Grupos por boleta", self._combo(c, ["1", "2", "4"], "4"), "Un cuadro por grupo")
        self.g_hoja = campo(c, 3, "Boletas por hoja", self._combo(c, [str(i) for i in range(1, 31)], "8"))
        self.g_cols = self._combo(c, ["4"], "4")  # ya no se muestra: las columnas se calculan solas al imprimir
        self.g_sec = tk.BooleanVar(value=True)
        campo(c, 4, "Secuencia", ttk.Checkbutton(c, text="Generar números en secuencia", variable=self.g_sec))
        self.g_modo = campo(c, 5, "Secuencia en", self._combo(c, ["Primer número", "Todos"], "Primer número"))
        self.g_rep = campo(c, 6, "Reparto", self._combo(c, ["Normal", "Varios", "Tepito"], "Tepito"))

        t, c = tarjeta(rejilla, "datos", "Datos impresos en la boleta", "Se imprimen en cada boleta. Deje vacío lo que no use")
        t.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.g_fecha = campo(c, 0, "Fecha de generación", ttk.Entry(c), "Formato dd/mm/aaaa")
        self.g_fecha.insert(0, date.today().strftime("%d/%m/%Y"))
        self.g_tel = campo(c, 1, "Teléfono", ttk.Entry(c))
        self.g_rifa = campo(c, 2, "Nombre de la rifa", ttk.Entry(c))
        self.g_cad = campo(c, 3, "Caducidad", ttk.Entry(c), "Por ejemplo: 2 días")

        t, c = tarjeta(rejilla, "imagen", "Imagen de la boleta", "El diseño sobre el que se imprimen los números: jpg, jpeg, png o pdf")
        t.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(16, 0))
        self.g_fondo = tk.StringVar(value=str(AQUI / "fondos" / "verde" / "1_Amarillo.jpg"))
        campo(c, 0, "Archivo", self._selector_fondo(c, self.g_fondo))

        pie = tk.Frame(p, bg=e.FONDO)
        pie.pack(fill="x", pady=(20, 0))
        Boton(pie, "Siguiente: acomodar plantilla", "siguiente", self._generar, primario=True).pack(side="right")
        self.g_prog = ttk.Progressbar(pie, length=240)  # se muestra solo mientras genera

    def _motor(self, por_hoja):
        return Motor(int(self.g_dig.get()), int(self.g_nb.get()), por_hoja, int(self.g_grupos.get()),
                     secuencia=self.g_sec.get(), modo="todos" if self.g_modo.get() == "Todos" else "primer",
                     reparto=self.g_rep.get().lower(), rng=random.SystemRandom())

    def _generar(self):
        """Paso 1: revisa los datos y abre el editor; la generación se hace al terminar el editor."""
        try:
            leer_fecha(self.g_fecha.get())
            m = self._motor(int(self.g_hoja.get()))
        except ValueError as e:
            messagebox.showerror("Error", str(e) if "time data" not in str(e) else "Fecha inválida (dd/mm/aaaa)")
            return
        self._abrir_editor(self.g_fondo.get(), m.grupos, m.por_grupo, int(self.g_cols.get()), int(self.g_hoja.get()),
                           self._generar_final)

    def _generar_final(self, fondo, layout, cols, por_hoja):
        """Paso 3: elegir dónde guardar, generar e imprimir con la plantilla acomodada."""
        try:
            fecha = leer_fecha(self.g_fecha.get())
            motor = self._motor(por_hoja)
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return
        carpeta = filedialog.askdirectory(title="Paso 3 de 3: ¿Dónde crear la carpeta de esta generación?")
        if not carpeta:
            return
        carpeta = carpeta_del_dia(carpeta)

        self.g_prog.pack(side="right", padx=16)

        def progreso(i, total):
            if i % 200 == 0 or i == total:
                self.g_prog["value"] = 100 * i / total
                self.update_idletasks()

        boletas = motor.generar(fecha, self.g_tel.get(), self.g_rifa.get(), self.g_cad.get(), progreso)
        config = {"digitos": motor.d, "boletas_por_hoja": por_hoja, "columnas": cols}
        guardar_generacion(os.path.join(carpeta, "generacion.gnb"), boletas, config)
        guardar_sobrantes(os.path.join(carpeta, "sobrantes.txt"), motor.sobrantes(), fecha)
        self.boletas, self.config_gen = boletas, config
        self.g_prog.pack_forget()
        messagebox.showinfo("Informacion", f"Generación Terminada Exitosamente\n{len(boletas)} boletas, "
                                           f"{len(motor.sobrantes())} números sobrantes.")
        self._imprimir(boletas, fondo, cols, por_hoja, carpeta, layout)

    # --- página volver a imprimir ---------------------------------------------------------------
    def _pag_cargar(self, p):
        encabezado(p, "Volver a imprimir", "Abra una generación guardada e imprímala otra vez con los mismos números, "
                   "con la misma imagen u otra").pack(anchor="w", pady=(0, 20))
        t, c = tarjeta(p, "cargar", "Generación guardada", "El archivo generacion.gnb que está en la carpeta de cada generación")
        t.pack(fill="x")
        Boton(c, "Abrir archivo .gnb", "carpeta", self._cargar).grid(row=0, column=0, sticky="w")
        self.c_info = Estado(c)
        self.c_info.grid(row=1, column=0, columnspan=2, sticky="w", pady=(12, 0))
        self.c_info.mostrar("info", "Ninguna generación abierta")
        t, c = tarjeta(p, "imagen", "Imagen de la boleta", "Puede ser la misma de antes u otra")
        t.pack(fill="x", pady=(16, 0))
        self.c_fondo = tk.StringVar(value=str(AQUI / "fondos" / "verde" / "1_Amarillo.jpg"))
        campo(c, 0, "Archivo", self._selector_fondo(c, self.c_fondo))
        campo(c, 1, "Estilo", self._selector_perfil(c, e.SUPERFICIE), "Con un estilo, la impresión usa sus medidas guardadas")
        pie = tk.Frame(p, bg=e.FONDO)
        pie.pack(fill="x", pady=(20, 0))
        Boton(pie, "Siguiente: acomodar plantilla", "siguiente", self._reimprimir, primario=True).pack(side="right")

    def _cargar(self):
        ruta = filedialog.askopenfilename(filetypes=[("Generacion Boletas", "*.gnb")])
        if not ruta:
            return
        try:
            data = cargar_generacion(ruta)
        except (ValueError, OSError) as e:
            self.c_info.mostrar("error", f"No se pudo abrir el archivo: {e}")
            return
        self.boletas, self.config_gen, self.c_ruta = data["boletas"], data["config"], ruta
        self.c_info.mostrar("ok", f"{len(self.boletas):,} boletas abiertas de {Path(ruta).name}")

    def _reimprimir(self):
        if not self.boletas:
            self.c_info.mostrar("error", "Primero abra un archivo .gnb")
            return
        c, b = self.config_gen, self.boletas[0]["grupos"]

        def final(fondo, layout, cols, por_hoja):
            carpeta = filedialog.askdirectory(title="¿Dónde crear la carpeta de la impresión?")
            if carpeta:
                self._imprimir(self.boletas, fondo, cols, por_hoja, carpeta_del_dia(carpeta), layout)

        self._abrir_editor(self.c_fondo.get(), len(b), len(b[0]), c.get("columnas", 2), c.get("boletas_por_hoja", 4), final)

    # --- página buscar ---------------------------------------------------------------------------
    def _pag_buscar(self, p):
        encabezado(p, "Buscar número", "Encuentre en qué boleta, hoja y grupo quedó un número de la "
                   "generación abierta").pack(anchor="w", pady=(0, 20))
        t, c = tarjeta(p, "buscar", "Número")
        t.pack(fill="x")
        fila = tk.Frame(c, bg=e.SUPERFICIE)
        self.b_num = ttk.Entry(fila, width=24)
        self.b_num.pack(side="left")
        self.b_num.bind("<Return>", lambda ev: self._buscar())
        Boton(fila, "Buscar", "buscar", self._buscar, primario=True).pack(side="left", padx=(8, 0))
        campo(c, 0, "Número a buscar", fila)
        self.b_res = Estado(c)
        self.b_res.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def _buscar(self):
        n = self.b_num.get().strip()
        if not self.boletas:
            return self.b_res.mostrar("error", "No hay generación abierta. Genere boletas o ábralas en Volver a imprimir")
        if not n.isdigit():
            return self.b_res.mostrar("error", "Escriba solo dígitos")
        n = n.zfill(self.config_gen.get("digitos", 5))
        r = buscar_numero(self.boletas, n, self.config_gen.get("boletas_por_hoja", 4))
        if r:
            self.b_res.mostrar("ok", f"{n} está en la boleta {r[0]:,}, hoja {r[1]:,}, grupo {r[2]}")
        else:
            self.b_res.mostrar("error", f"{n} no está en ninguna boleta")

    # --- página verificar ------------------------------------------------------------------------
    def _pag_verificar(self, p):
        encabezado(p, "Verificar código", "Compruebe que el código impreso en una boleta corresponde a su fecha "
                   "de generación").pack(anchor="w", pady=(0, 20))
        t, c = tarjeta(p, "verificar", "Datos de la boleta")
        t.pack(fill="x")
        self.v_cod = campo(c, 0, "Código", ttk.Entry(c, width=28), "Los 17 dígitos impresos en la boleta")
        self.v_fecha = campo(c, 1, "Fecha de generación", ttk.Entry(c, width=28), "dd/mm/aaaa")
        self.v_fecha.bind("<Return>", lambda ev: self._verificar())
        fila = tk.Frame(c, bg=e.SUPERFICIE)
        fila.grid(row=4, column=1, sticky="w", pady=(4, 0))
        Boton(fila, "Verificar", "verificar", self._verificar, primario=True).pack(side="left")
        self.v_res = Estado(c)
        self.v_res.grid(row=5, column=0, columnspan=2, sticky="w", pady=(12, 0))

    def _verificar(self):
        try:
            ok = validar_codigo(self.v_cod.get(), leer_fecha(self.v_fecha.get()))
        except ValueError:
            return self.v_res.mostrar("error", "Fecha inválida. Use dd/mm/aaaa")
        self.v_res.mostrar("ok", "Código válido para esa fecha") if ok else \
            self.v_res.mostrar("error", "Código inválido para esa fecha")

    # --- página repetidos ------------------------------------------------------------------------
    def _pag_repetidos(self, p):
        encabezado(p, "Revisar repetidos", "Compruebe que ningún número aparezca en más de una boleta").pack(
            anchor="w", pady=(0, 20))
        acciones = tk.Frame(p, bg=e.FONDO)
        acciones.pack(fill="x")
        Boton(acciones, "Abrir archivo .gnb", "carpeta", lambda: self._revisar(True)).pack(side="left")
        Boton(acciones, "Usar la generación abierta", "documento", lambda: self._revisar(False)).pack(side="left", padx=(8, 0))
        cifras = tk.Frame(p, bg=e.FONDO)
        cifras.pack(fill="x", pady=(16, 0))
        cifras.columnconfigure((0, 1, 2), weight=1, uniform="c")
        self.r_cifras = {}
        for i, (k, texto) in enumerate([("boletas", "Boletas"), ("numeros", "Números impresos"), ("rep", "Repetidos")]):
            t = tk.Frame(cifras, bg=e.SUPERFICIE, highlightthickness=1, highlightbackground=e.BORDE)
            t.grid(row=0, column=i, sticky="nsew", padx=[(0, 6), (3, 3), (6, 0)][i])
            tk.Label(t, text=texto, font=e.F["texto"], fg=e.TEXTO_2, bg=e.SUPERFICIE).pack(anchor="w", padx=20, pady=(16, 0))
            self.r_cifras[k] = tk.Label(t, text="—", font=e.F["cifra"], fg=e.TEXTO, bg=e.SUPERFICIE)
            self.r_cifras[k].pack(anchor="w", padx=20, pady=(0, 16))
        t, c = tarjeta(p, "repetidos", "Resultado")
        t.pack(fill="both", expand=True, pady=(16, 0))
        self.r_estado = Estado(c)
        self.r_estado.pack(anchor="w")
        self.r_estado.mostrar("info", "Abra un archivo o use la generación abierta")
        self.r_txt = tk.Text(c, height=10, relief="flat", bg=e.FONDO, fg=e.TEXTO, font=("Cascadia Mono", 10),
                             padx=12, pady=8, highlightthickness=0)
        self.r_txt.pack(fill="both", expand=True, pady=(12, 0))

    def _revisar(self, de_archivo):
        boletas, nombre = self.boletas, "la generación abierta"
        if de_archivo:
            ruta = filedialog.askopenfilename(filetypes=[("Generacion Boletas", "*.gnb")])
            if not ruta:
                return
            try:
                boletas, nombre = cargar_generacion(ruta)["boletas"], Path(ruta).name
            except (ValueError, OSError, KeyError) as ex:
                return self.r_estado.mostrar("error", f"No se pudo abrir el archivo: {ex}")
        if not boletas:
            return self.r_estado.mostrar("error", "No hay generación abierta. Abra un archivo .gnb")
        total, rep = repetidos(boletas)
        self.r_cifras["boletas"]["text"] = f"{len(boletas):,}"
        self.r_cifras["numeros"]["text"] = f"{total:,}"
        self.r_cifras["rep"].configure(text=f"{len(rep):,}", fg=e.ERROR if rep else e.TEXTO)
        self.r_txt.delete("1.0", "end")
        if not rep:
            self.r_estado.mostrar("ok", f"Ningún número repetido en {nombre}")
            return
        self.r_estado.mostrar("error", (f"{len(rep):,} números aparecen" if len(rep) > 1 else "1 número aparece")
                             + f" más de una vez en {nombre}")
        self.r_txt.insert("1.0", "\n".join(f"{n}   " + ",  ".join(f"boleta {b:,} grupo {g}" for b, g in donde)
                                           for n, donde in sorted(rep.items())))

    # --- página código QR --------------------------------------------------------------------------
    def _pag_qr(self, p):
        encabezado(p, "Código QR", "Haga un QR con un enlace y póngalo en las boletas. El QR lleva el enlace "
                   "adentro, así que no caduca: funciona mientras el enlace exista").pack(anchor="w", pady=(0, 20))
        t, c = tarjeta(p, "qr", "Enlace", "Página, WhatsApp, Facebook o lo que quiera que abra al escanearlo")
        t.pack(fill="x")
        self.q_link = tk.StringVar(value=self.ajustes.get("qr_link", ""))
        campo(c, 0, "Enlace", ttk.Entry(c, textvariable=self.q_link), "Por ejemplo: https://wa.me/528711234567")
        self.q_usar = tk.BooleanVar(value=self.ajustes.get("qr_usar", False))
        campo(c, 1, "En las boletas", ttk.Checkbutton(c, text="Imprimir este QR en las boletas", variable=self.q_usar),
              "Su lugar y tamaño se acomodan en el paso Plantilla, y se guardan con el estilo")
        t, c = tarjeta(p, "ojo", "Vista previa", "Escanéelo con el celular para probarlo")
        t.pack(fill="x", pady=(16, 0))
        self.q_vista = tk.Label(c, bg=e.SUPERFICIE)
        self.q_vista.grid(row=0, column=0, sticky="w")
        self.q_estado = Estado(c)
        self.q_estado.grid(row=1, column=0, columnspan=2, sticky="w", pady=(12, 0))
        pie = tk.Frame(p, bg=e.FONDO)
        pie.pack(fill="x", pady=(20, 0))
        Boton(pie, "Guardar imagen del QR", "documento", self._guardar_qr).pack(side="right")

        def cambio(*_):
            self.ajustes.update(qr_link=self.q_link.get().strip(), qr_usar=self.q_usar.get())
            guardar_ajustes(self.ajustes)
            link = self.q_link.get().strip()
            if not link:
                self.q_vista.configure(image="", text="Escriba un enlace", fg=e.TEXTO_3)
                return self.q_estado.mostrar("info", "Sin enlace no se imprime QR")
            try:
                self._q_img = tk.PhotoImage(data=qr_png_b64(link, 200))
            except Exception as ex:  # enlace demasiado largo para un QR
                return self.q_estado.mostrar("error", f"No se pudo hacer el QR: {ex}")
            self.q_vista.configure(image=self._q_img, text="")
            self.q_estado.mostrar("ok", "Listo. " + ("Se imprimirá en las boletas" if self.q_usar.get()
                                                     else "Marque la casilla para imprimirlo en las boletas"))
        self.q_link.trace_add("write", cambio)
        self.q_usar.trace_add("write", cambio)
        cambio()

    def _guardar_qr(self):
        link = self.q_link.get().strip()
        if not link:
            return self.q_estado.mostrar("error", "Primero escriba un enlace")
        ruta = filedialog.asksaveasfilename(defaultextension=".png", initialfile="codigo_qr.png",
                                            filetypes=[("Imagen PNG", "*.png")])
        if ruta:
            import segno
            segno.make(link, error="m").save(ruta, scale=20, border=2)
            self.q_estado.mostrar("ok", f"Imagen guardada en {ruta}")

    # --- página personalizar ---------------------------------------------------------------------------
    def _pag_personalizar(self, p):
        encabezado(p, "Personalizar", "Apariencia del programa, contraseña y copia de sus estilos").pack(
            anchor="w", pady=(0, 20))
        t, c = tarjeta(p, "personalizar", "Apariencia")
        t.pack(fill="x")
        tema = campo(c, 0, "Tema", self._combo(c, list(e.TEMAS), e.TEMA, 14), "Al cambiarlo, el programa se reinicia")
        tema.bind("<<ComboboxSelected>>", lambda ev: self._cambiar_tema(tema.get()))
        zoom = campo(c, 1, "Tamaño de la interfaz", self._combo(c, [f"{z} %" for z in e.ZOOMS],
                                                                f"{self.ajustes.get('zoom') or 100} %", 14),
                     "Si el programa no cabe en la pantalla, elija uno más chico")

        def cambiar_zoom(ev):
            z = int(zoom.get().split()[0])
            e.cambiar_zoom(z)
            self.ajustes["zoom"] = z
            guardar_ajustes(self.ajustes)
        zoom.bind("<<ComboboxSelected>>", cambiar_zoom)

        t, c = tarjeta(p, "candado", "Contraseña", "Si pone una, el programa la pedirá cada vez que se abra")
        t.pack(fill="x", pady=(16, 0))
        self.p_clave = Estado(c)
        self.p_clave.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
        fila = tk.Frame(c, bg=e.SUPERFICIE)
        fila.grid(row=1, column=0, columnspan=2, sticky="w")
        Boton(fila, "Poner o cambiar contraseña", "candado", self._poner_clave).pack(side="left")
        Boton(fila, "Quitar contraseña", "quitar", self._quitar_clave).pack(side="left", padx=(8, 0))
        self._mostrar_clave()

        t, c = tarjeta(p, "perfil", "Copia de estilos", "Guarde todos sus estilos (con imagen, textos, posiciones, QR "
                       "y medidas) en un archivo .zip para pasarlos a otra computadora o a una instalación nueva")
        t.pack(fill="x", pady=(16, 0))
        fila = tk.Frame(c, bg=e.SUPERFICIE)
        fila.grid(row=0, column=0, columnspan=2, sticky="w")
        Boton(fila, "Exportar estilos", "exportar", self._exportar_estilos).pack(side="left")
        Boton(fila, "Importar estilos", "importar", self._importar_estilos).pack(side="left", padx=(8, 0))
        self.p_estilos = Estado(c)
        self.p_estilos.grid(row=1, column=0, columnspan=2, sticky="w", pady=(12, 0))
        self.p_estilos.mostrar("info", f"{len(perfiles.listar())} estilos guardados en esta computadora")

    def _cambiar_tema(self, tema):
        if tema == e.TEMA:
            return
        self.ajustes["tema"] = tema
        guardar_ajustes(self.ajustes)
        if messagebox.askyesno("Tema", f"Tema {tema.lower()} guardado. ¿Reiniciar el programa ahora para verlo?"):
            args = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)]
            subprocess.Popen(args)
            self.destroy()

    def _mostrar_clave(self):
        if self.ajustes.get("clave"):
            self.p_clave.mostrar("ok", "El programa pide contraseña al abrir")
        else:
            self.p_clave.mostrar("info", "Sin contraseña")

    def _confirmar_clave_actual(self):
        guardada = self.ajustes.get("clave")
        if not guardada:
            return True
        clave = simpledialog.askstring("Contraseña", "Contraseña actual:", show="*", parent=self)
        if clave is not None and not perfiles.clave_correcta(clave, guardada):
            messagebox.showerror("Contraseña", "La contraseña actual no es correcta")
            return False
        return clave is not None

    def _poner_clave(self):
        if not self._confirmar_clave_actual():
            return
        nueva = simpledialog.askstring("Contraseña", "Nueva contraseña:", show="*", parent=self)
        if not nueva:
            return
        if simpledialog.askstring("Contraseña", "Escríbala otra vez:", show="*", parent=self) != nueva:
            return messagebox.showerror("Contraseña", "No coinciden. No se cambió la contraseña")
        self.ajustes["clave"] = perfiles.hash_clave(nueva)
        guardar_ajustes(self.ajustes)
        self._mostrar_clave()

    def _quitar_clave(self):
        if self.ajustes.get("clave") and self._confirmar_clave_actual():
            del self.ajustes["clave"]
            guardar_ajustes(self.ajustes)
            self._mostrar_clave()

    def _exportar_estilos(self):
        if not perfiles.listar():
            return self.p_estilos.mostrar("error", "No hay estilos guardados. Se crean en el paso Plantilla")
        ruta = filedialog.asksaveasfilename(defaultextension=".zip", initialfile=f"estilos {date.today():%d-%m-%Y}.zip",
                                            filetypes=[("Copia de estilos", "*.zip")])
        if not ruta:
            return
        try:
            n = perfiles.exportar(ruta)
        except OSError as ex:
            return self.p_estilos.mostrar("error", f"No se pudo exportar: {ex}")
        self.p_estilos.mostrar("ok", f"{n} estilos guardados en {ruta}")

    def _importar_estilos(self):
        ruta = filedialog.askopenfilename(filetypes=[("Copia de estilos", "*.zip")])
        if not ruta:
            return
        try:
            nombres = perfiles.importar(ruta)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as ex:
            return self.p_estilos.mostrar("error", f"No se pudo importar: {ex}")
        self.p_estilos.mostrar("ok", f"Se importaron {len(nombres)} estilos: {', '.join(nombres)}. "
                                     "Elíjalos en Estilo, en Generar boletas")


if __name__ == "__main__":
    app = App()
    if app.ok:
        app.mainloop()
