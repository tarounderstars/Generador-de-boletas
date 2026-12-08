"""Tema visual (estilo Office/Windows 11): grises neutros, un solo color de acento, Segoe UI Variable
y los iconos Segoe Fluent Icons que ya trae Windows 11. Aquí viven los colores, letras e iconos y los
componentes que comparten la ventana principal y el editor."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from perfiles import cargar_ajustes

# --- colores: una rampa de grises y un acento (azul de Office) --------------------------------------
# El tema se lee al arrancar (los widgets toman estos colores al crearse); cambiarlo pide reiniciar.
TEMAS = {
    "Claro": dict(FONDO="#F3F3F3", LATERAL="#EBEBEB", SUPERFICIE="#FFFFFF", BORDE="#E1E1E1", BORDE_CAMPO="#C8C8C8",
                  TEXTO="#242424", TEXTO_2="#5C5C5C", TEXTO_3="#8A8A8A", ACENTO_SUAVE="#EBF3FC", HOVER="#E0E0E0",
                  OK="#107C10", ERROR="#C42B1C"),
    "Oscuro": dict(FONDO="#202020", LATERAL="#1A1A1A", SUPERFICIE="#2B2B2B", BORDE="#3B3B3B", BORDE_CAMPO="#555555",
                   TEXTO="#F2F2F2", TEXTO_2="#C8C8C8", TEXTO_3="#9A9A9A", ACENTO_SUAVE="#1F3A55", HOVER="#3A3A3A",
                   OK="#6CCB5F", ERROR="#FF99A4"),
}
TEMA = cargar_ajustes().get("tema", "Claro")
globals().update(TEMAS.get(TEMA, TEMAS["Claro"]))
ACENTO = "#0F6CBD"
ACENTO_HOVER = "#115EA3"
ACENTO_PRESION = "#0C3B5E"

# --- iconos (Segoe Fluent Icons) ---------------------------------------------------------------------
I = {
    "generar": "", "cargar": "", "buscar": "", "verificar": "", "repetidos": "",
    "numeros": "", "datos": "", "imagen": "", "carpeta": "", "siguiente": "",
    "fecha": "", "telefono": "", "imprimir": "", "ojo": "", "agregar": "",
    "quitar": "", "seleccion": "", "fuente": "", "color": "", "texto": "",
    "hoja": "", "perfil": "", "ok": "", "error": "", "info": "", "qr": "", "personalizar": "", "candado": "", "exportar": "", "importar": "", "documento": "",
}


def fuentes():
    fam = set(tkfont.families())
    txt = "Segoe UI Variable Text" if "Segoe UI Variable Text" in fam else "Segoe UI"
    semi = "Segoe UI Variable Text Semibold" if "Segoe UI Variable Text Semibold" in fam else "Segoe UI Semibold"
    disp = "Segoe UI Variable Display Semib" if "Segoe UI Variable Display Semib" in fam else "Segoe UI Semibold"
    ico = "Segoe Fluent Icons" if "Segoe Fluent Icons" in fam else "Segoe MDL2 Assets"
    return {"texto": (txt, 10), "chico": (txt, 9), "semi": (semi, 10), "seccion": (semi, 11),
            "titulo": (disp, 20), "cifra": (disp, 22), "icono": (ico, 12), "icono_g": (ico, 16), "icono_chico": (ico, 9)}


F = {}       # fuentes con nombre: al cambiar su tamaño se actualiza toda la ventana al instante
_BASE = {}   # tamaño de cada fuente al 100 %
ZOOMS = [80, 90, 100, 110, 125]


def cambiar_zoom(zoom):
    """Tamaño de la interfaz en %: cambia todas las letras e iconos sin reiniciar."""
    for k, f in F.items():
        f.configure(size=max(6, round(_BASE[k] * zoom / 100)))


def aplicar_tema(root, zoom=100):
    """Configura ttk (tema clam) con la paleta. Llamar una vez, después de crear la ventana."""
    for k, (familia, tam) in fuentes().items():
        _BASE[k] = tam
        F[k] = tkfont.Font(root, family=familia, size=tam)
    cambiar_zoom(zoom)
    root.configure(bg=FONDO)
    root.option_add("*Font", F["texto"])
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=SUPERFICIE, foreground=TEXTO, font=F["texto"], bordercolor=BORDE,
                lightcolor=SUPERFICIE, darkcolor=SUPERFICIE, troughcolor=FONDO, focuscolor=ACENTO)
    s.configure("TFrame", background=SUPERFICIE)
    s.configure("Fondo.TFrame", background=FONDO)
    s.configure("TLabel", background=SUPERFICIE, foreground=TEXTO)
    s.configure("Ayuda.TLabel", foreground=TEXTO_3, font=F["chico"])
    for w in ("TEntry", "TCombobox", "TSpinbox"):
        s.configure(w, fieldbackground=SUPERFICIE, background=SUPERFICIE, bordercolor=BORDE_CAMPO,
                    lightcolor=SUPERFICIE, darkcolor=SUPERFICIE, padding=(8, 5), arrowcolor=TEXTO_2,
                    selectbackground=ACENTO_SUAVE, selectforeground=TEXTO, insertcolor=TEXTO)
        s.map(w, bordercolor=[("focus", ACENTO)], lightcolor=[("focus", ACENTO)],
              fieldbackground=[("readonly", SUPERFICIE)], selectbackground=[("readonly", SUPERFICIE)],
              selectforeground=[("readonly", TEXTO)])
    root.option_add("*TCombobox*Listbox.background", SUPERFICIE)
    root.option_add("*TCombobox*Listbox.foreground", TEXTO)
    root.option_add("*TCombobox*Listbox.selectBackground", ACENTO_SUAVE)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXTO)
    root.option_add("*TCombobox*Listbox.font", F["texto"])
    # casilla estilo Windows 11: cuadro gris vacío o azul con palomita blanca
    root._casillas = (_casilla(root, False), _casilla(root, True))
    s.element_create("Fluent.indicator", "image", root._casillas[0], ("selected", root._casillas[1]))
    s.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Fluent.indicator", {"side": "left", "sticky": ""}),
        ("Checkbutton.label", {"side": "left", "sticky": "nswe", "expand": 1})]})])
    s.configure("TCheckbutton", background=SUPERFICIE, foreground=TEXTO, padding=(0, 2))
    s.map("TCheckbutton", background=[("active", SUPERFICIE)])
    s.configure("TButton", background=SUPERFICIE, bordercolor=BORDE_CAMPO, padding=(12, 5))
    s.map("TButton", background=[("pressed", HOVER), ("active", FONDO)])
    s.configure("Horizontal.TProgressbar", background=ACENTO, troughcolor=BORDE, bordercolor=BORDE,
                lightcolor=ACENTO, darkcolor=ACENTO, thickness=4)
    s.configure("Vertical.TScrollbar", background=FONDO, troughcolor=SUPERFICIE, bordercolor=SUPERFICIE,
                arrowcolor=TEXTO_3, lightcolor=FONDO, darkcolor=FONDO)


def _casilla(root, marcada, n=18):
    """Dibuja la casilla en una imagen de 18x18 (con 8 px a la derecha de separación del texto)."""
    img = tk.PhotoImage(master=root, width=n + 8, height=n)
    fondo, borde = (ACENTO, ACENTO) if marcada else (SUPERFICIE, TEXTO_3)
    img.put(SUPERFICIE, to=(0, 0, n + 8, n))
    img.put(borde, to=(1, 0, n - 1, n))
    img.put(borde, to=(0, 1, n, n - 1))  # esquinas recortadas: radio de 1 px
    img.put(fondo, to=(1, 1, n - 1, n - 1))
    if marcada:
        for x, y in [(4, 9), (5, 10), (6, 11), (7, 12), (8, 11), (9, 10), (10, 9), (11, 8), (12, 7), (13, 6)]:
            img.put("#FFFFFF", to=(x, y - 1, x + 1, y + 1))
    return img


# --- componentes ------------------------------------------------------------------------------------
class Boton(tk.Frame):
    """Botón con icono y texto. primario=True usa el acento (solo una acción principal por pantalla)."""

    def __init__(self, master, texto, icono=None, comando=None, primario=False):
        self.c = (ACENTO, ACENTO_HOVER, ACENTO_PRESION, "#FFFFFF") if primario else (SUPERFICIE, FONDO, HOVER, TEXTO)
        super().__init__(master, bg=self.c[0], highlightthickness=1, takefocus=1, cursor="hand2",
                         highlightbackground=ACENTO if primario else BORDE_CAMPO, highlightcolor=TEXTO)
        self.comando = comando
        self.partes = []
        if icono:
            self.partes.append(tk.Label(self, text=I[icono], font=F["icono"], bg=self.c[0], fg=self.c[3]))
        self.partes.append(tk.Label(self, text=texto, font=F["semi"] if primario else F["texto"], bg=self.c[0], fg=self.c[3]))
        for i, p in enumerate(self.partes):
            p.pack(side="left", padx=(12 if i == 0 else 8, 12 if i == len(self.partes) - 1 else 0), pady=6)
        for w in [self] + self.partes:
            w.bind("<Enter>", lambda e: self._pintar(1))
            w.bind("<Leave>", lambda e: self._pintar(0))
            w.bind("<ButtonPress-1>", lambda e: self._pintar(2))
            w.bind("<ButtonRelease-1>", self._soltar)
        self.bind("<Return>", lambda e: self.invoke())
        self.bind("<space>", lambda e: self.invoke())

    def _pintar(self, i):
        for w in [self] + self.partes:
            w.configure(bg=self.c[i])

    def _soltar(self, e):
        self._pintar(1)
        if self.winfo_containing(e.x_root, e.y_root) in [self] + self.partes:
            self.invoke()

    def invoke(self):
        if self.comando:
            self.comando()


def tarjeta(master, icono, titulo, descripcion=None):
    """Sección blanca con borde fino, icono y título. Devuelve (tarjeta, cuerpo) donde van los campos."""
    t = tk.Frame(master, bg=SUPERFICIE, highlightthickness=1, highlightbackground=BORDE)
    cab = tk.Frame(t, bg=SUPERFICIE)
    cab.pack(fill="x", padx=20, pady=(16, 0))
    tk.Label(cab, text=I[icono], font=F["icono"], fg=TEXTO_2, bg=SUPERFICIE).pack(side="left")
    tk.Label(cab, text=titulo, font=F["seccion"], fg=TEXTO, bg=SUPERFICIE).pack(side="left", padx=(10, 0))
    if descripcion:
        tk.Label(t, text=descripcion, font=F["chico"], fg=TEXTO_3, bg=SUPERFICIE, justify="left",
                 wraplength=420).pack(anchor="w", padx=(48, 20), pady=(2, 0))
    cuerpo = tk.Frame(t, bg=SUPERFICIE)
    cuerpo.pack(fill="both", expand=True, padx=20, pady=(12, 20))
    cuerpo.columnconfigure(1, weight=1)
    return t, cuerpo


def campo(cuerpo, fila, etiqueta, widget, ayuda=None):
    """Fila etiqueta + control (+ ayuda gris debajo) dentro de una tarjeta."""
    tk.Label(cuerpo, text=etiqueta, font=F["texto"], fg=TEXTO_2, bg=SUPERFICIE).grid(
        row=fila * 2, column=0, sticky="w", padx=(0, 16), pady=(0, 2 if ayuda else 8))
    widget.grid(row=fila * 2, column=1, sticky="we", pady=(0, 2 if ayuda else 8))
    if ayuda:
        tk.Label(cuerpo, text=ayuda, font=F["chico"], fg=TEXTO_3, bg=SUPERFICIE).grid(
            row=fila * 2 + 1, column=1, sticky="w", pady=(0, 8))
    return widget


def encabezado(master, titulo, subtitulo, bg=FONDO):
    f = tk.Frame(master, bg=bg)
    tk.Label(f, text=titulo, font=F["titulo"], fg=TEXTO, bg=bg).pack(anchor="w")
    tk.Label(f, text=subtitulo, font=F["texto"], fg=TEXTO_2, bg=bg, justify="left").pack(anchor="w", pady=(2, 0))
    return f


class Estado(tk.Frame):
    """Línea de resultado con icono: ok, error o info. Reemplaza las ventanas emergentes de resultados."""

    def __init__(self, master, bg=SUPERFICIE):
        super().__init__(master, bg=bg)
        self.ico = tk.Label(self, font=F["icono"], bg=bg)
        self.txt = tk.Label(self, font=F["texto"], bg=bg, justify="left", wraplength=560)
        self.ico.pack(side="left", anchor="n", pady=1)
        self.txt.pack(side="left", padx=(8, 0))

    def mostrar(self, tipo, texto):
        color = {"ok": OK, "error": ERROR, "info": TEXTO_2}[tipo]
        self.ico.configure(text=I[tipo], fg=color)
        self.txt.configure(text=texto, fg=TEXTO if tipo == "info" else color)


def pasos(master, actual):
    """Indicador de los 3 pasos del flujo: Datos, Plantilla, Guardar."""
    f = tk.Frame(master, bg=FONDO)
    for i, texto in enumerate(["Datos", "Plantilla", "Guardar"], 1):
        c = tk.Canvas(f, width=22, height=22, bg=FONDO, highlightthickness=0)
        hecho, lleno = i < actual, i == actual
        c.create_oval(1, 1, 21, 21, fill=ACENTO if lleno else FONDO, outline=ACENTO if (lleno or hecho) else TEXTO_3)
        if hecho:
            c.create_text(11, 12, text=I["ok"], fill=ACENTO, font=F["icono_chico"])
        else:
            c.create_text(11, 11, text=str(i), fill="#FFFFFF" if lleno else TEXTO_2, font=F["chico"])
        c.pack(side="left")
        tk.Label(f, text=texto, font=F["semi"] if lleno else F["texto"], fg=TEXTO if lleno else TEXTO_2,
                 bg=FONDO).pack(side="left", padx=(8, 0))
        if i < 3:
            tk.Frame(f, bg=ACENTO if hecho else BORDE_CAMPO, height=1, width=40).pack(side="left", padx=12)
    return f


class Desplazable(tk.Frame):
    """Columna con barra de desplazamiento y rueda del mouse. Los hijos van en .interior."""

    def __init__(self, master, ancho, bg=FONDO):
        super().__init__(master, bg=bg)
        self.cv = tk.Canvas(self, bg=bg, highlightthickness=0, width=ancho)
        barra = ttk.Scrollbar(self, orient="vertical", command=self.cv.yview)
        self.interior = tk.Frame(self.cv, bg=bg)
        ventana = self.cv.create_window(0, 0, window=self.interior, anchor="nw")
        self.interior.bind("<Configure>", lambda ev: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda ev: self.cv.itemconfigure(ventana, width=ev.width))
        self.cv.configure(yscrollcommand=barra.set)
        self.cv.pack(side="left", fill="both", expand=True)
        barra.pack(side="left", fill="y", padx=(4, 0))
        self.bind_all("<MouseWheel>", self._rueda, add="+")

    def _rueda(self, ev):
        w = self.winfo_containing(ev.x_root, ev.y_root)
        while w is not None:
            if w is self:
                return self.cv.yview_scroll(int(-ev.delta / 120), "units")
            w = w.master
