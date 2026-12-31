"""Tema visual y piezas de la ventana: colores, letras, iconos, botones, campos, listas, avisos y paneles.
Todo se dibuja aquí para que se vea igual en toda la ventana, a cualquier tamaño y en cualquier pantalla.
La rueda del mouse solo mueve la página: ningún campo cambia su valor con ella."""
import ctypes
import functools
import math
import tkinter as tk
import unicodedata
from ctypes import wintypes
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageGrab, ImageTk

VERSION = "2.1.0"

# --- colores: una rampa de grises y un acento ----------------------------------------------------------
TEMAS = {
    "Claro": dict(FONDO="#F3F4F6", LATERAL="#E9EBEE", SUPERFICIE="#FFFFFF", ELEVADO="#FFFFFF", HOVER="#EEF0F3", PRESION="#E1E4E8",
                  BORDE="#DEE1E5", BORDE_CAMPO="#C3C8CE", TEXTO="#1D2023", TEXTO_2="#4D545B", TEXTO_3="#6C737A",
                  OK="#18794E", ERROR="#C4291C", AVISO="#8A5A00", MESA="#DADDE1"),
    "Oscuro": dict(FONDO="#1B1D1F", LATERAL="#151719", SUPERFICIE="#25282B", ELEVADO="#2E3236", HOVER="#393E43", PRESION="#454B51",
                   BORDE="#33373B", BORDE_CAMPO="#4B5157", TEXTO="#F0F2F3", TEXTO_2="#BCC1C6", TEXTO_3="#939AA1",
                   OK="#63CF8D", ERROR="#FF8F85", AVISO="#F0C050", MESA="#121315"),
}
ACENTOS = {"Azul": "#1F6FD0", "Verde": "#1B7F4B", "Dorado": "#DBA52B", "Morado": "#7A4FD0", "Rojo": "#C2382E", "Grafito": "#5B636B"}
ZOOMS = [80, 90, 100, 110, 125, 140]
globals().update(TEMAS["Claro"])
TEMA, ACENTO, SOBRE_ACENTO, ACENTO_T, ACENTO_SUAVE, ESCALA = "Claro", ACENTOS["Azul"], "#FFFFFF", ACENTOS["Azul"], "#E3EDFA", 1.0
F = {}  # letras de la ventana

I = {k: chr(int(v, 16)) for k, v in (x.split() for x in """generar E8A9|cargar E8EE|mezclar E8B1|generaciones E81C|buscar E721
verificar E9D5|repetidos E8C9|qr ED14|personalizar E713|editar E70F|copiar E8C8|quitar E74D|deshacer E7A7|rehacer E7A6|mas E712
carpeta E8B7|carpeta_nueva E8F4|mover E8DE|renombrar E8AC|fecha E787|telefono E717|abajo E70D|arriba E70E|izq E76B|der E76C
agregar E710|menos E738|cerrar E711|ok E73E|ojo E890|oculto ED1A|error E783|aviso E7BA|info E946|imprimir E749|acercar E8A3
alejar E71F|ajustar E9A6|gotero EF3C|candado E72E|guardar E74E|historial E81C|volver E72B|siguiente E72A|exportar E898
importar E896|centro_h E8E3|imagen E8B9|numeros E8EF|texto E8D2|hoja E7C3|restaurar E777|documento E8A5|abrir E8E5|color E790
sol E706|enlace E71B|varita E945|pantalla E7F4|datos E8F1|lista E8FD|reloj E823|estrella E734""".replace("\n", "|").split("|"))}


def mezcla(a, b, t):
    """Color entre a y b: t=0 es a, t=1 es b."""
    return "#" + "".join(f"{round(p + (q - p) * t):02X}" for p, q in zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:])))


def contraste(a, b):
    """Qué tanto se distinguen dos colores (4.5 o más se lee bien)."""
    def luz(c):
        r, g, b = (v / 3294.6 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4 for v in bytes.fromhex(c[1:]))
        return .2126 * r + .7152 * g + .0722 * b
    x, y = sorted((luz(a), luz(b)))
    return (y + .05) / (x + .05)


def px(n):
    """Pixeles según el tamaño de la interfaz y la pantalla."""
    return max(1, round(n * ESCALA)) if n else 0


def aplicar_tema(raiz, tema="Claro", acento="Azul", zoom=100):
    """Prepara colores, letras y medidas. Las piezas los toman al crearse: al cambiarlos hay que rehacer la ventana."""
    global TEMA, ESCALA, ACENTO, SOBRE_ACENTO, ACENTO_T, ACENTO_SUAVE
    TEMA = tema if tema in TEMAS else "Claro"
    globals().update(TEMAS[TEMA])
    ACENTO = ACENTOS.get(acento, ACENTOS["Azul"])
    SOBRE_ACENTO = "#FFFFFF" if contraste("#FFFFFF", ACENTO) >= 4 else "#16181B"
    ACENTO_T = ACENTO  # el acento para letras y líneas: se aclara u oscurece hasta que se lea sobre la ventana
    while contraste(ACENTO_T, ELEVADO) < 4.6:
        ACENTO_T = mezcla(ACENTO_T, TEXTO, .1)
    ACENTO_SUAVE = mezcla(SUPERFICIE, ACENTO, .3 if TEMA == "Oscuro" else .13)
    ESCALA = raiz.winfo_fpixels("1i") / 96 * zoom / 100
    fam = set(tkfont.families(raiz))
    hay = lambda *n: next((x for x in n if x in fam), n[-1])
    txt, semi = hay("Segoe UI Variable Text", "Segoe UI"), hay("Segoe UI Variable Text Semibold", "Segoe UI Variable Text Semibol", "Segoe UI Semibold")
    disp, ico = hay("Segoe UI Variable Display Semib", "Segoe UI Semibold"), hay("Segoe Fluent Icons", "Segoe MDL2 Assets")
    for k, (familia, tam) in {"texto": (txt, 14), "chico": (txt, 12), "semi": (semi, 14), "chico_semi": (semi, 12), "seccion": (semi, 16),
                              "titulo": (disp, 25), "cifra": (disp, 26), "mono": (hay("Cascadia Mono", "Consolas"), 13),
                              "icono": (ico, 16), "icono_g": (ico, 22), "icono_m": (ico, 13), "icono_chico": (ico, 11)}.items():
        if k in F:
            F[k].configure(family=familia, size=-px(tam))
        else:
            F[k] = tkfont.Font(raiz, family=familia, size=-px(tam))
    _esquinas.cache_clear()
    raiz.configure(bg=FONDO)
    raiz.option_add("*Font", F["texto"])
    barra_titulo(raiz)
    if not getattr(raiz, "_con_piezas", False):
        raiz._con_piezas = True
        raiz.bind_all("<MouseWheel>", _rueda)
        raiz.bind_all("<KeyPress-Tab>", lambda ev: _con_teclado(True), add="+")
        raiz.bind_all("<ButtonPress>", lambda ev: _con_teclado(False), add="+")
        raiz.bind_class("Entry", "<Control-a>", lambda ev: (ev.widget.select_range(0, "end"), ev.widget.icursor("end"), "break")[-1])


_teclado = False  # el contorno de "aquí estoy" solo se dibuja a quien se mueve con Tab


def _con_teclado(si):
    global _teclado
    _teclado = si


def barra_titulo(win):
    """La barra de arriba de Windows con el color de la ventana (Windows 11) o al menos oscura (Windows 10)."""
    try:
        win.update_idletasks()
        poner = lambda k, v: ctypes.windll.dwmapi.DwmSetWindowAttribute(int(win.wm_frame(), 16), k, ctypes.byref(ctypes.c_int(v)), 4)
        poner(20, TEMA == "Oscuro")
        poner(35, int(LATERAL[5:7] + LATERAL[3:5] + LATERAL[1:3], 16))
    except (OSError, ValueError, tk.TclError):
        pass


def zona(x, y):
    """La parte útil (sin la barra de tareas) de la pantalla donde está ese punto: (x0, y0, x1, y1)."""
    class Info(ctypes.Structure):
        _fields_ = [("tam", wintypes.DWORD), ("todo", wintypes.RECT), ("util", wintypes.RECT), ("marcas", wintypes.DWORD)]
    u = ctypes.windll.user32
    u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [wintypes.POINT, wintypes.DWORD], ctypes.c_void_p
    u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    i = Info(ctypes.sizeof(Info))
    u.GetMonitorInfoW(u.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2), ctypes.byref(i))
    return i.util.left, i.util.top, i.util.right, i.util.bottom


def fondo_de(w):
    """El color que hay detrás de lo que se ponga dentro de w."""
    return getattr(w, "relleno", None) or w.cget("bg")


def luego(w, ms, f):
    """Hace f dentro de ms milisegundos (0: en cuanto se pueda), solo si w sigue abierto. Devuelve la clave para no_luego()."""
    raiz = w._root()
    hacer = lambda: w.winfo_exists() and f()
    return raiz.after(ms, hacer) if ms else raiz.after_idle(hacer)


def no_luego(w, clave):
    if clave:
        w._root().after_cancel(clave)


def sin_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


# --- dibujo de rectángulos redondeados --------------------------------------------------------------------
@functools.lru_cache(maxsize=800)
def _esquinas(r, relleno, borde, fuera, g):
    """Las 4 esquinas suavizadas: noroeste, noreste, suroeste, sureste."""
    k = 6
    n = 2 * r * k
    im = Image.new("RGB", (n, n), fuera)
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, n - 1, n - 1), fill=borde)
    d.ellipse((g * k, g * k, n - 1 - g * k, n - 1 - g * k), fill=relleno)
    im = im.resize((2 * r, 2 * r), Image.BOX)
    return [ImageTk.PhotoImage(im.crop((x, y, x + r, y + r))) for y in (0, r) for x in (0, r)]


def marco(cv, x0, y0, x1, y1, r, relleno, borde=None, fuera=None, g=1, tag="marco"):
    """Rectángulo redondeado en un canvas, detrás de lo demás."""
    cv.delete(tag)
    r = int(min(r, (x1 - x0) // 2, (y1 - y0) // 2))
    if r < 1:
        return
    borde = borde or relleno
    rect = lambda a, b, c, d, color: cv.create_rectangle(a, b, c, d, fill=color, outline="", width=0, tags=tag)
    rect(x0 + r, y0, x1 - r, y1, borde)
    rect(x0, y0 + r, x1, y1 - r, borde)
    rect(x0 + r, y0 + g, x1 - r, y1 - g, relleno)
    rect(x0 + g, y0 + r, x1 - g, y1 - r, relleno)
    for img, x, y in zip(_esquinas(r, relleno, borde, fuera or cv["bg"], g), (x0, x1 - r, x0, x1 - r), (y0, y0, y1 - r, y1 - r)):
        cv.create_image(x, y, image=img, anchor="nw", tags=tag)
    cv.tag_lower(tag)


class Caja(tk.Canvas):
    """Rectángulo redondeado con cosas adentro (se acomodan con pack o grid, como en un Frame)."""

    def __init__(self, master, relleno=None, borde=None, radio=8, **kw):
        self.relleno, self.borde, self.radio, self.g = relleno or SUPERFICIE, borde, px(radio), 1
        super().__init__(master, bg=fondo_de(master), highlightthickness=0, bd=0, **kw)
        self.bind("<Configure>", lambda ev: self.pintar())

    def pintar(self, **cambios):
        for k, v in cambios.items():
            setattr(self, k, v)
        marco(self, 0, 0, self.winfo_width(), self.winfo_height(), self.radio, self.relleno, self.borde, g=self.g)


def bloque(master, **kw):
    """Frame del mismo color que lo que tiene detrás."""
    return tk.Frame(master, bg=kw.pop("bg", None) or fondo_de(master), **kw)


def etiqueta(master, texto="", letra="texto", color=None, **kw):
    return tk.Label(master, text=texto, font=F[letra], fg=color or TEXTO, bg=kw.pop("bg", None) or fondo_de(master), **{"bd": 0, "padx": 0, "pady": 0, **kw})


def parrafo(master, texto="", letra="chico", color=None, **kw):
    """Texto que se parte en renglones según el ancho que le den (fill="x"). No pide ancho: si no, empuja a la página y nunca acaba de acomodarse."""
    lb = etiqueta(master, texto, letra, color or TEXTO_3, justify="left", anchor="w", **{"width": 1, **kw})
    lb.bind("<Configure>", lambda ev: ev.width > 60 and abs(int(str(lb["wraplength"])) - ev.width) > 2 and lb.configure(wraplength=ev.width))
    return lb


# --- botones -------------------------------------------------------------------------------------------------
class Boton(tk.Canvas):
    """tipo: "normal", "primario" (la acción principal), "sutil" (sin borde), "peligro" (borrar) o "elegido"."""

    def __init__(self, master, texto="", icono=None, comando=None, tipo="normal", ayuda=None, alto=34, ancho=0, letra=None):
        super().__init__(master, bg=fondo_de(master), highlightthickness=0, bd=0, cursor="hand2", takefocus=1, height=px(alto))
        self.texto, self.icono, self.comando, self.tipo, self.activo, self._e = texto, icono, comando, tipo, True, 0
        self.minimo, self.letra = px(ancho), letra or ("semi" if tipo == "primario" else "texto")
        self._medir()
        self.bind("<Configure>", lambda ev: self._pintar())
        self.bind("<Enter>", lambda ev: self._estado(1))
        self.bind("<Leave>", lambda ev: self._estado(0))
        self.bind("<ButtonPress-1>", lambda ev: self._estado(2))
        self.bind("<ButtonRelease-1>", self._soltar)
        for tecla in ("<Return>", "<space>"):
            self.bind(tecla, lambda ev: self.invoke() or "break")
        self.bind("<FocusIn>", lambda ev: self._pintar())
        self.bind("<FocusOut>", lambda ev: self._pintar())
        if ayuda:
            globo(self, ayuda)

    def _medir(self):
        alto = int(self["height"])
        w = F[self.letra].measure(self.texto) if self.texto else 0
        w += (px(18) + (px(8) if self.texto else 0)) if self.icono else 0
        self.configure(width=max(self.minimo, w + px(28) if self.texto else alto))

    def poner(self, texto=None, icono=None, tipo=None, activo=None, comando=None):
        """Cambia lo que se le pida y se vuelve a dibujar."""
        self.texto = self.texto if texto is None else texto
        self.icono, self.tipo, self.comando = icono or self.icono, tipo or self.tipo, comando or self.comando
        if activo is not None:
            self.activo = activo
            self.configure(cursor="hand2" if activo else "arrow", takefocus=int(activo))
        self._medir()
        self._pintar()

    def _colores(self):
        tras = self["bg"]
        if not self.activo:
            return (mezcla(ELEVADO, tras, .5),) * 3, mezcla(TEXTO_3, tras, .35), None if self.tipo in ("sutil", "primario") else BORDE
        if self.tipo == "primario":
            hacia = TEXTO if SOBRE_ACENTO != "#FFFFFF" else "#000000"
            return (ACENTO, mezcla(ACENTO, hacia, .14), mezcla(ACENTO, hacia, .28)), SOBRE_ACENTO, None
        if self.tipo == "sutil":
            return (tras, HOVER if tras != ELEVADO else PRESION, PRESION), TEXTO_2, None
        if self.tipo == "elegido":
            return (ACENTO_SUAVE, mezcla(ACENTO_SUAVE, ACENTO, .15), mezcla(ACENTO_SUAVE, ACENTO, .25)), ACENTO_T, ACENTO_T
        return (ELEVADO, HOVER, PRESION), ERROR if self.tipo == "peligro" else TEXTO, BORDE_CAMPO

    def _pintar(self):
        W, H = self.winfo_width(), self.winfo_height()
        if W < 4:
            return
        fondos, letra, borde = self._colores()
        foco = _teclado and self.focus_get_seguro() is self
        marco(self, 0, 0, W, H, px(6), fondos[self._e if self.activo else 0], TEXTO if foco else borde, g=px(2) if foco else 1)
        self.delete("txt")
        ancho = (px(18) if self.icono else 0) + (px(8) if self.icono and self.texto else 0) + (F[self.letra].measure(self.texto) if self.texto else 0)
        x = (W - ancho) / 2
        if self.icono:
            self.create_text(x + px(9), H / 2, text=I[self.icono], font=F["icono"], fill=letra, tags="txt")
            x += px(26)
        if self.texto:
            self.create_text(x, H / 2, text=self.texto, font=F[self.letra], fill=letra, anchor="w", tags="txt")

    def focus_get_seguro(self):
        try:
            return self.focus_get()
        except KeyError:  # el foco está en una ventana de Windows que tk no conoce
            return None

    def _estado(self, e):
        self._e = e
        self._pintar()

    def _soltar(self, ev):
        dentro = 0 <= ev.x < self.winfo_width() and 0 <= ev.y < self.winfo_height()
        self._estado(int(dentro))
        if dentro:
            self.invoke()

    def invoke(self):
        if self.activo and self.comando:
            self.comando()


def globo(w, texto):
    """Ayuda que aparece al dejar el mouse encima. texto: el texto o una función que lo da."""
    estado = {"id": None, "win": None}

    def mostrar():
        t = texto() if callable(texto) else texto
        if not t or not w.winfo_exists():
            return
        g = estado["win"] = tk.Toplevel(w, bg=BORDE_CAMPO)
        g.overrideredirect(True)
        g.attributes("-topmost", True)
        tk.Label(g, text=t, font=F["chico"], fg=TEXTO, bg=ELEVADO, padx=px(8), pady=px(4), justify="left", wraplength=px(320)).pack(padx=1, pady=1)
        g.update_idletasks()
        x0, y0, x1, y1 = zona(w.winfo_rootx(), w.winfo_rooty())
        y = w.winfo_rooty() + w.winfo_height() + px(6)
        y = y if y + g.winfo_reqheight() < y1 else w.winfo_rooty() - g.winfo_reqheight() - px(6)
        g.geometry(f"+{max(x0, min(w.winfo_rootx(), x1 - g.winfo_reqwidth() - 4))}+{y}")

    def entrar(ev):
        salir(ev)
        estado["id"] = luego(w, 550, mostrar)

    def salir(ev):
        no_luego(w, estado["id"])
        if estado["win"]:
            estado["win"].destroy()
        estado.update(id=None, win=None)

    w.bind("<Enter>", entrar, add="+")
    for ev in ("<Leave>", "<ButtonPress>", "<Destroy>"):
        w.bind(ev, salir, add="+")


# --- ventanitas que se abren junto a un control ---------------------------------------------------------------
class Flotante(tk.Toplevel):
    """Base de listas, calendario y colores. Se cierra al hacer clic afuera, con Esc o al cambiar de ventana."""
    abierta = None

    def __init__(self, ancla, al_cerrar=None):
        if Flotante.abierta:
            Flotante.abierta.cerrar()
        super().__init__(ancla.winfo_toplevel(), bg=ELEVADO, highlightthickness=1, highlightbackground=BORDE_CAMPO)
        self.withdraw()
        self.overrideredirect(True)
        self.ancla, self.al_cerrar, self._antes = ancla, al_cerrar, self.grab_current()
        self.relleno = ELEVADO
        Flotante.abierta = self
        self.bind("<Escape>", lambda ev: self.cerrar())
        self.bind("<ButtonPress>", self._clic)
        self.bind("<FocusOut>", lambda ev: luego(self, 80, self._sin_foco))

    def mostrar(self, ancho=0, x=None, y=None):
        self.update_idletasks()
        a = self.ancla
        w, h = max(self.winfo_reqwidth(), ancho), self.winfo_reqheight()
        x, abajo = a.winfo_rootx() if x is None else x, a.winfo_rooty() + a.winfo_height() + px(4) if y is None else y
        x0, y0, x1, y1 = zona(x, abajo)
        if abajo + h > y1:
            abajo = max(y0, (a.winfo_rooty() if y is None else y) - h - px(4))
        self.geometry(f"{w}x{h}+{max(x0, min(x, x1 - w))}+{abajo}")
        self.deiconify()
        self.lift()
        try:  # esquinas redondas y sombra de Windows 11
            ctypes.windll.dwmapi.DwmSetWindowAttribute(int(self.wm_frame(), 16), 33, ctypes.byref(ctypes.c_int(3)), 4)
        except OSError:
            pass
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _clic(self, ev):
        x, y = ev.x_root - self.winfo_rootx(), ev.y_root - self.winfo_rooty()
        if not (0 <= x < self.winfo_width() and 0 <= y < self.winfo_height()):
            self.cerrar()

    def _sin_foco(self):
        try:
            if self.winfo_exists() and self.focus_displayof() is None:
                self.cerrar()
        except (KeyError, tk.TclError):
            pass

    def cerrar(self):
        if Flotante.abierta is self:
            Flotante.abierta = None
        if not self.winfo_exists():
            return
        self.grab_release()
        self.destroy()
        if self._antes is not None and self._antes.winfo_exists():
            self._antes.grab_set()
        if self.ancla.winfo_exists():
            self.ancla.focus_set()
        if self.al_cerrar:
            self.al_cerrar()


class Lista(Flotante):
    """Lista para elegir. opciones: [(valor, texto, detalle, icono)] (detalle e icono pueden faltar).
    buscar: con cuadro para escribir. borrar(valor): pone una x en cada renglón. letras: son nombres de letras y a la derecha
    se ven unos números escritos con cada una."""

    def __init__(self, ancla, opciones, elegir, actual=None, buscar=False, borrar=None, letras=False, ancho=0, filas=9, x=None, y=None, al_cerrar=None):
        super().__init__(ancla, al_cerrar)
        self.todas = [(*o, None, None)[:4] if isinstance(o, tuple) else (o, o, None, None) for o in opciones]
        self.ops, self.elegir, self.actual, self.borrar, self.letras = self.todas, elegir, actual, borrar, letras
        self.alto, self.pos, self.en = px(34), 0.0, next((i for i, o in enumerate(self.todas) if o[0] == actual), 0 if buscar else -1)
        self.filas = min(filas, max(1, len(self.todas)))
        mide = F["texto"].measure
        w = max([ancho] + [mide(o[1]) + (px(100) if letras else mide(o[2]) + px(24) if o[2] else 0) + (px(28) if o[3] else 0) + (px(28) if borrar else 0) + px(40) for o in self.todas[:200]])
        self.busca = None
        if buscar:
            self.busca = Campo(self, sugerencia="Buscar", icono="buscar", al_cambiar=self._filtrar)
            self.busca.pack(fill="x", padx=px(6), pady=(px(6), 0))
        self.cv = tk.Canvas(self, bg=ELEVADO, highlightthickness=0, bd=0, width=min(w, px(560)), height=self.filas * self.alto + px(8))
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Configure>", lambda ev: self._pintar())
        self.cv.bind("<Motion>", self._mover)
        self.cv.bind("<ButtonRelease-1>", self._soltar)
        self.cv.rodar = self.rodar
        self.bind("<Down>", lambda ev: self._paso(1))
        self.bind("<Up>", lambda ev: self._paso(-1))
        self.bind("<Next>", lambda ev: self._paso(self.filas))
        self.bind("<Prior>", lambda ev: self._paso(-self.filas))
        self.bind("<Return>", lambda ev: self._tomar(self.en))
        if not buscar:
            self.bind("<Key>", self._tecla)
        self._ver()
        self.mostrar(ancho, x, y)
        if buscar:
            self.busca.ent.focus_force()

    def _filtrar(self, t):
        t = sin_acentos(t)
        self.ops = [o for o in self.todas if t in sin_acentos(o[1])] if t else self.todas
        self.en, self.pos = 0 if self.ops else -1, 0
        self._pintar()

    def _tecla(self, ev):
        """Escribir una letra salta al siguiente renglón que empieza con ella."""
        c = sin_acentos(ev.char)
        if c.strip():
            orden = list(range(self.en + 1, len(self.ops))) + list(range(self.en + 1))
            self.en = next((i for i in orden if sin_acentos(self.ops[i][1]).startswith(c)), self.en)
            self._ver()

    def _paso(self, d):
        if self.ops:
            self.en = max(0, min(len(self.ops) - 1, self.en + d))
            self._ver()
        return "break"

    def _ver(self):
        if self.en >= 0:
            self.pos = min(max(self.pos, self.en - self.filas + 1), self.en)
        self._pintar()

    def rodar(self, d):
        self.pos = max(0, min(len(self.ops) - self.filas, self.pos + d / self.alto))
        self._pintar()
        return True

    def _pintar(self):
        cv, W = self.cv, self.cv.winfo_width()
        cv.delete("all")
        if W < 10:
            return
        if not self.ops:
            cv.create_text(px(16), px(4) + self.alto / 2, text="Nada con ese nombre", font=F["texto"], fill=TEXTO_3, anchor="w")
        self.pos = max(0, min(self.pos, len(self.ops) - self.filas))
        for i in range(int(self.pos), min(len(self.ops), int(self.pos) + self.filas + 1)):
            valor, texto, detalle, icono = self.ops[i]
            y = px(4) + (i - self.pos) * self.alto
            es, sobre = valor == self.actual, i == self.en
            tras = HOVER if sobre else ELEVADO
            if sobre:
                marco(cv, px(4), round(y), W - px(4), round(y + self.alto), px(5), HOVER, tag=f"f{i}")
            if es:
                cv.create_rectangle(px(4), y + px(9), px(7), y + self.alto - px(9), fill=ACENTO_T, outline="")
            x = px(16)
            if icono:
                cv.create_text(x + px(8), y + self.alto / 2, text=I[icono], font=F["icono"], fill=TEXTO_2)
                x += px(28)
            cv.create_text(x, y + self.alto / 2, text=texto, font=F["semi" if es else "texto"], fill=TEXTO, anchor="w")
            if self.letras:
                cv.create_text(W - px(16), y + self.alto / 2, text="12345", font=(valor, -px(18), "bold"), fill=TEXTO, anchor="e")
            if detalle:
                cv.create_text(W - px(16), y + self.alto / 2, text=detalle, font=F["chico"], fill=TEXTO_3, anchor="e")
            if self.borrar and sobre:
                cv.create_rectangle(W - px(36), y + 2, W - px(8), y + self.alto - 2, fill=tras, outline="")
                cv.create_text(W - px(22), y + self.alto / 2, text=I["cerrar"], font=F["icono_chico"], fill=TEXTO_2)
        if len(self.ops) > self.filas:
            alto, n = self.cv.winfo_height() - px(8), len(self.ops)
            y = px(4) + alto * self.pos / n
            cv.create_rectangle(W - px(5), y, W - px(2), y + max(px(20), alto * self.filas / n), fill=BORDE_CAMPO, outline="")

    def _fila(self, ev):
        i = int((ev.y - px(4)) / self.alto + self.pos)
        return i if 0 <= ev.x < self.cv.winfo_width() and 0 <= ev.y < self.cv.winfo_height() and 0 <= i < len(self.ops) else -1

    def _mover(self, ev):
        i = self._fila(ev)
        if i >= 0 and i != self.en:
            self.en = i
            self._pintar()

    def _soltar(self, ev):
        i = self._fila(ev)
        if i < 0:
            return
        if self.borrar and ev.x > self.cv.winfo_width() - px(36):
            valor = self.ops[i][0]
            self.borrar(valor)
            self.todas = [o for o in self.todas if o[0] != valor]
            self.ops = [o for o in self.ops if o[0] != valor]
            if not self.todas:
                return self.cerrar()
            return self._pintar()
        self._tomar(i)

    def _tomar(self, i):
        if 0 <= i < len(self.ops):
            valor = self.ops[i][0]
            self.cerrar()
            self.elegir(valor)


def menu(ancla, acciones, x=None, y=None):
    """Menú de acciones: [(icono, texto, función)]."""
    return Lista(ancla, [(i, t, None, ico) for i, (ico, t, _) in enumerate(acciones)], lambda i: acciones[i][2](), x=x, y=y, filas=12)


# --- campos ------------------------------------------------------------------------------------------------------
class Campo(Caja):
    """Cuadro para escribir. recientes(): da lo último que se escribió, para elegirlo con la flechita; olvidar(texto): lo quita."""

    def __init__(self, master, valor="", sugerencia="", al_cambiar=None, al_confirmar=None, recientes=None, olvidar=None, icono=None,
                 ancho=12, secreto=False, centrado=False):
        super().__init__(master, ELEVADO, BORDE_CAMPO, 6)
        self.al_cambiar, self.al_confirmar, self.recientes, self.olvidar, self._callado, self.malo = al_cambiar, al_confirmar, recientes, olvidar, False, False
        self._var = tk.StringVar(self, valor)
        if icono:
            etiqueta(self, I[icono], "icono", TEXTO_3).pack(side="left", padx=(px(10), 0))
        self.ent = tk.Entry(self, textvariable=self._var, font=F["texto"], fg=TEXTO, bg=ELEVADO, relief="flat", bd=0, highlightthickness=0,
                            insertbackground=TEXTO, selectbackground=ACENTO, selectforeground=SOBRE_ACENTO, width=ancho,
                            disabledbackground=ELEVADO, show="•" if secreto else "", justify="center" if centrado else "left")
        self.ent.pack(side="left", fill="x", expand=True, padx=(px(10), px(10)), pady=px(7))
        if recientes:
            self.ent.pack_configure(padx=(px(10), 0))
            self.flecha = etiqueta(self, I["abajo"], "icono_chico", TEXTO_3, cursor="hand2")
            self.flecha.pack(side="right", padx=(px(4), px(10)), fill="y", pady=px(3))
            self.flecha.bind("<Button-1>", lambda ev: self.ver_recientes())
            self.ent.bind("<Down>", lambda ev: self.ver_recientes())
        self.guia = etiqueta(self.ent, sugerencia, "texto", mezcla(TEXTO_3, ELEVADO, .25), cursor="xterm")
        self.guia.bind("<Button-1>", lambda ev: self.ent.focus_set())
        self._var.trace_add("write", self._cambio)
        self.ent.bind("<FocusIn>", lambda ev: self._borde())
        self.ent.bind("<FocusOut>", lambda ev: (self._borde(), self._confirmar()))
        self.ent.bind("<Return>", lambda ev: self._confirmar())
        self._guia()

    @property
    def valor(self):
        return self._var.get()

    def poner(self, texto):
        """Cambia el texto sin avisar a al_cambiar."""
        self._callado = True
        self._var.set(texto)
        self._callado = False

    def marcar(self, malo):
        self.malo = malo
        self._borde()

    def ver_recientes(self):
        lista = [t for t in self.recientes() if t]
        if lista:
            Lista(self, lista, self._elegir, self.valor, borrar=self.olvidar, ancho=self.winfo_width())
        else:
            Lista(self, [("", "Aquí aparecerá lo último que escriba")], lambda v: None, ancho=self.winfo_width())
        return "break"

    def _elegir(self, t):
        self._var.set(t)
        self.ent.icursor("end")
        self._confirmar()

    def _guia(self):
        if self.valor or not self.guia["text"]:
            self.guia.place_forget()
        else:
            self.guia.place(x=0, rely=.5, anchor="w")

    def _cambio(self, *_):
        self._guia()
        if self.al_cambiar and not self._callado:
            self.al_cambiar(self.valor)

    def _confirmar(self):
        if self.al_confirmar:
            self.al_confirmar(self.valor)

    def _borde(self):
        try:
            foco = self.focus_get() is self.ent
        except KeyError:
            foco = False
        self.pintar(borde=ERROR if self.malo else ACENTO_T if foco else BORDE_CAMPO, g=px(1.5) if foco or self.malo else 1)


class Contador(Caja):
    """Número con botones − y + (dejarlos apretados avanza rápido). También se puede escribir. La rueda no lo cambia."""

    def __init__(self, master, valor, desde, hasta, paso=1, al_cambiar=None, decimales=0, sufijo="", ancho=5):
        super().__init__(master, ELEVADO, BORDE_CAMPO, 6)
        self.desde, self.hasta, self.paso, self.al_cambiar, self.dec, self.sufijo = desde, hasta, paso, al_cambiar, decimales, sufijo
        self.numero, self._id = valor, None
        self._boton("menos", -1).pack(side="left", fill="y", padx=(2, 0), pady=2)
        self._var = tk.StringVar(self)
        self.ent = tk.Entry(self, textvariable=self._var, font=F["semi"], fg=TEXTO, bg=ELEVADO, relief="flat", bd=0, highlightthickness=0, justify="center",
                            width=ancho, insertbackground=TEXTO, selectbackground=ACENTO, selectforeground=SOBRE_ACENTO)
        self.ent.pack(side="left", fill="x", expand=True, pady=px(7))
        self._boton("agregar", 1).pack(side="right", fill="y", padx=(0, 2), pady=2)
        self.ent.bind("<Up>", lambda ev: self.mover(1))
        self.ent.bind("<Down>", lambda ev: self.mover(-1))
        self.ent.bind("<FocusIn>", lambda ev: (self.pintar(borde=ACENTO_T, g=px(1.5)), self._var.set(self._texto(False)), luego(self, 0, lambda: self.ent.select_range(0, "end"))))
        self.ent.bind("<FocusOut>", lambda ev: (self.pintar(borde=BORDE_CAMPO, g=1), self._escrito()))
        self.ent.bind("<Return>", lambda ev: self._escrito())
        self.ent.bind("<KeyRelease>", lambda ev: self._escrito(False))
        self.poner(valor)

    def _boton(self, icono, d):
        b = etiqueta(self, I[icono], "icono_m", TEXTO_2, padx=px(11), cursor="hand2")
        b.bind("<ButtonPress-1>", lambda ev: self._apretar(b, d))
        b.bind("<ButtonRelease-1>", lambda ev: self._soltar(b))
        b.bind("<Enter>", lambda ev: b.configure(bg=HOVER))
        b.bind("<Leave>", lambda ev: b.configure(bg=ELEVADO))
        return b

    def _apretar(self, b, d, veces=0):
        b.configure(bg=PRESION)
        if veces == 0:
            self._escrito()
        self.mover(d * (1 if veces < 15 else 5 if veces < 45 else 20))
        self._id = luego(self, 380 if veces == 0 else 55, lambda: self._apretar(b, d, veces + 1))

    def _soltar(self, b):
        b.configure(bg=HOVER)
        no_luego(self, self._id)
        self._id = None

    def _texto(self, con_sufijo=True):
        t = f"{self.numero:.{self.dec}f}"
        return t + (self.sufijo if con_sufijo else "")

    @property
    def valor(self):
        return self.numero

    def poner(self, valor):
        """Cambia el número sin avisar."""
        self.numero = max(self.desde, min(self.hasta, round(valor, self.dec) if self.dec else round(valor)))
        self._var.set(self._texto())

    def limites(self, desde, hasta, paso):
        self.desde, self.hasta, self.paso = desde, hasta, paso
        self.poner(self.numero)

    def mover(self, d):
        antes, k = self.numero, self.numero / self.paso
        # con enteros va de múltiplo en múltiplo: de 7 con paso 4 sigue 8, no 11
        self.poner(self.numero + d * self.paso if self.dec else ((math.floor(k) if d > 0 else math.ceil(k)) + d) * self.paso)
        if self.numero != antes and self.al_cambiar:
            self.al_cambiar(self.numero)
        return "break"

    def _escrito(self, final=True):
        try:
            v = float(self._var.get().replace(self.sufijo.strip() or "\0", "").replace(",", ".").strip())
        except ValueError:
            return self._var.set(self._texto()) if final else None
        if not final and not self.desde <= v <= self.hasta:
            return  # va a medio escribir
        antes = self.numero
        self.numero = max(self.desde, min(self.hasta, round(v, self.dec) if self.dec else round(v / self.paso) * self.paso))
        if final:
            try:
                foco = self.focus_get() is self.ent
            except KeyError:
                foco = False
            self._var.set(self._texto(not foco))
        if self.numero != antes and self.al_cambiar:
            self.al_cambiar(self.numero)


class Selector(Caja):
    """Campo que abre una lista. opciones: textos o (valor, texto[, detalle[, icono]]); puede ser una función que las da."""

    def __init__(self, master, opciones, valor=None, al_cambiar=None, buscar=False, letras=False, ancho=12, icono=None, vacio=""):
        super().__init__(master, ELEVADO, BORDE_CAMPO, 6, takefocus=1, cursor="hand2")
        self.opciones, self.valor, self.al_cambiar, self.buscar, self.letras, self.vacio = opciones, valor, al_cambiar, buscar, letras, vacio
        if icono:
            etiqueta(self, I[icono], "icono", TEXTO_3).pack(side="left", padx=(px(10), 0))
        self.lbl = etiqueta(self, "", anchor="w", width=ancho)
        self.lbl.pack(side="left", fill="x", expand=True, padx=(px(10), 0), pady=px(7))
        etiqueta(self, I["abajo"], "icono_chico", TEXTO_3).pack(side="right", padx=px(10))
        for w in (self, *self.winfo_children()):
            w.bind("<ButtonRelease-1>", lambda ev: self.abrir())
            w.bind("<Enter>", lambda ev: self.pintar(borde=TEXTO_3), add="+")
            w.bind("<Leave>", lambda ev: self.pintar(borde=BORDE_CAMPO), add="+")
        for t in ("<Return>", "<space>", "<Down>"):
            self.bind(t, lambda ev: self.abrir())
        self.bind("<FocusIn>", lambda ev: _teclado and self.pintar(borde=ACENTO_T, g=px(1.5)))
        self.bind("<FocusOut>", lambda ev: self.pintar(borde=BORDE_CAMPO, g=1))
        self.poner(valor)

    def _ops(self):
        return self.opciones() if callable(self.opciones) else self.opciones

    def poner(self, valor):
        self.valor = valor
        texto = next((o[1] for o in self._ops() if isinstance(o, tuple) and o[0] == valor), None)
        texto = texto if texto is not None else valor if valor not in (None, "") else self.vacio
        self.lbl.configure(text=texto, fg=TEXTO if valor not in (None, "") else TEXTO_3)

    def abrir(self):
        Lista(self, self._ops(), self._elegir, self.valor, self.buscar, letras=self.letras, ancho=self.winfo_width())
        return "break"

    def _elegir(self, v):
        self.poner(v)
        if self.al_cambiar:
            self.al_cambiar(v)


class Segmentos(tk.Canvas):
    """Opciones en fila, siempre a la vista. opciones: textos o (valor, texto[, icono])."""

    def __init__(self, master, opciones, valor=None, al_cambiar=None, alto=34):
        super().__init__(master, bg=fondo_de(master), highlightthickness=0, bd=0, height=px(alto), cursor="hand2", takefocus=1)
        self.ops = [(*o, None)[:3] if isinstance(o, tuple) else (o, str(o), None) for o in opciones]
        self.valor, self.al_cambiar, self._sobre = valor, al_cambiar, -1
        self.anchos = [F["semi"].measure(t) + px(26) + (px(24 if t else 0) + 0 if i else 0) for _, t, i in self.ops]
        self.configure(width=sum(self.anchos) + px(6))
        self.bind("<Configure>", lambda ev: self._pintar())
        self.bind("<Motion>", lambda ev: self._encima(self._cual(ev.x)))
        self.bind("<Leave>", lambda ev: self._encima(-1))
        self.bind("<ButtonRelease-1>", lambda ev: self._elegir(self._cual(ev.x)))
        self.bind("<Left>", lambda ev: self._paso(-1))
        self.bind("<Right>", lambda ev: self._paso(1))
        self.bind("<FocusIn>", lambda ev: self._pintar())
        self.bind("<FocusOut>", lambda ev: self._pintar())

    def _lugares(self):
        """(x inicial, x final) de cada opción; si sobra ancho se reparte."""
        extra, x, res = (self.winfo_width() - px(6) - sum(self.anchos)) / len(self.ops), px(3), []
        for a in self.anchos:
            res.append((x, x + a + extra))
            x += a + extra
        return res

    def _cual(self, x):
        return next((i for i, (a, b) in enumerate(self._lugares()) if a <= x < b), -1)

    def _encima(self, i):
        if i != self._sobre:
            self._sobre = i
            self._pintar()

    def _paso(self, d):
        i = next((i for i, o in enumerate(self.ops) if o[0] == self.valor), 0) + d
        if 0 <= i < len(self.ops):
            self._elegir(i)

    def _elegir(self, i):
        if i >= 0 and self.ops[i][0] != self.valor:
            self.poner(self.ops[i][0])
            if self.al_cambiar:
                self.al_cambiar(self.valor)

    def poner(self, valor):
        self.valor = valor
        self._pintar()

    def _pintar(self):
        W, H = self.winfo_width(), self.winfo_height()
        if W < 10:
            return
        self.delete("all")
        riel = mezcla(FONDO, TEXTO, .06)
        for i, ((a, b), (v, t, ico)) in enumerate(zip(self._lugares(), self.ops)):
            es, a, b = v == self.valor, round(a), round(b)
            if es or i == self._sobre:
                marco(self, a, px(3), b, H - px(3), px(5), (ACENTO_SUAVE if es else HOVER), ACENTO_T if es else None, riel, tag=f"s{i}")
            color, x = ACENTO_T if es else TEXTO_2, (a + b) / 2
            if ico:
                self.create_text(x - (F["semi"].measure(t) / 2 + px(4) if t else 0), H / 2, text=I[ico], font=F["icono"], fill=color)
                x += px(12) if t else 0
            self.create_text(x, H / 2, text=t, font=F["semi" if es else "texto"], fill=color)
        marco(self, 0, 0, W, H, px(8), riel, TEXTO if _teclado and self.focus_displayof() is self else None)


class Interruptor(tk.Canvas):
    """Sí o no, con su texto."""

    def __init__(self, master, texto="", valor=False, al_cambiar=None):
        super().__init__(master, bg=fondo_de(master), highlightthickness=0, bd=0, height=px(26), cursor="hand2", takefocus=1,
                         width=px(44) + (F["texto"].measure(texto) + px(12) if texto else 0))
        self.texto, self.valor, self.al_cambiar = texto, bool(valor), al_cambiar
        self.bind("<Configure>", lambda ev: self._pintar())
        self.bind("<ButtonRelease-1>", lambda ev: self.cambiar())
        for t in ("<space>", "<Return>"):
            self.bind(t, lambda ev: self.cambiar())
        for ev in ("<FocusIn>", "<FocusOut>"):
            self.bind(ev, lambda ev: self._pintar())

    def poner(self, valor):
        self.valor = bool(valor)
        self._pintar()

    def cambiar(self):
        self.poner(not self.valor)
        if self.al_cambiar:
            self.al_cambiar(self.valor)
        return "break"

    def _pintar(self):
        self.delete("all")
        H, w, h = self.winfo_height(), px(38), px(20)
        y = (H - h) // 2
        relleno = ACENTO if self.valor else ELEVADO
        foco = _teclado and self.focus_displayof() is self
        r, x = px(6), w - px(10) if self.valor else px(10)
        self._bola = _circulo(r, SOBRE_ACENTO if self.valor else TEXTO_3, relleno)
        self.create_image(x, H // 2, image=self._bola)
        marco(self, 0, y, w, y + h, h // 2, relleno, TEXTO if foco else ACENTO if self.valor else TEXTO_3, g=px(2) if foco else px(1))
        self.create_text(w + px(10), H / 2, text=self.texto, font=F["texto"], fill=TEXTO, anchor="w")


@functools.lru_cache(maxsize=200)
def _bola(r, color, fuera, borde):
    im = Image.new("RGB", (12 * r, 12 * r), fuera)
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, 12 * r - 1, 12 * r - 1), fill=borde)
    d.ellipse((9, 9, 12 * r - 10, 12 * r - 10), fill=color)
    return im.resize((2 * r, 2 * r), Image.BOX)


def _circulo(r, color, fuera, borde=None):
    return ImageTk.PhotoImage(_bola(r, color, fuera, borde or color))


class Deslizador(tk.Canvas):
    """Barra para ajustar un valor arrastrando. Con las flechas del teclado avanza de paso en paso."""

    def __init__(self, master, valor, desde, hasta, paso=.1, al_cambiar=None, ancho=120):
        super().__init__(master, bg=fondo_de(master), highlightthickness=0, bd=0, width=px(ancho), height=px(26), cursor="hand2", takefocus=1)
        self.valor, self.desde, self.hasta, self.paso, self.al_cambiar = valor, desde, hasta, paso, al_cambiar
        self.bind("<Configure>", lambda ev: self._pintar())
        for ev in ("<ButtonPress-1>", "<B1-Motion>"):
            self.bind(ev, self._arrastrar)
        self.bind("<Left>", lambda ev: self._a(self.valor - self.paso))
        self.bind("<Right>", lambda ev: self._a(self.valor + self.paso))
        for ev in ("<FocusIn>", "<FocusOut>"):
            self.bind(ev, lambda ev: self._pintar())

    def poner(self, valor, desde=None, hasta=None):
        self.desde, self.hasta = self.desde if desde is None else desde, self.hasta if hasta is None else hasta
        self.valor = valor
        self._pintar()

    def _arrastrar(self, ev):
        self.focus_set()
        r, W = px(8), self.winfo_width()
        self._a(self.desde + (self.hasta - self.desde) * (ev.x - r) / max(1, W - 2 * r))

    def _a(self, v):
        v = max(self.desde, min(self.hasta, round(round(v / self.paso) * self.paso, 3)))
        if v != self.valor:
            self.poner(v)
            if self.al_cambiar:
                self.al_cambiar(v)

    def _pintar(self):
        W, H, r = self.winfo_width(), self.winfo_height(), px(8)
        if W < 3 * r:
            return
        self.delete("all")
        t = (max(self.desde, min(self.hasta, self.valor)) - self.desde) / (self.hasta - self.desde)
        x, h = r + t * (W - 2 * r), px(2)
        self.create_rectangle(r, H // 2 - h, W - r, H // 2 + h, fill=BORDE_CAMPO, outline="")
        self.create_rectangle(r, H // 2 - h, x, H // 2 + h, fill=ACENTO_T, outline="")
        self._im = _circulo(r, ACENTO_T, self["bg"], TEXTO if _teclado and self.focus_displayof() is self else mezcla(ACENTO_T, self["bg"], .55))
        self.create_image(x, H // 2, image=self._im)


# --- secciones ------------------------------------------------------------------------------------------------------
def tarjeta(master, titulo, icono=None, ayuda=None):
    """Sección con título. Devuelve (tarjeta, cuerpo, lugar para botones a la derecha del título)."""
    t = Caja(master, SUPERFICIE, BORDE, 10)
    cab = bloque(t)
    cab.pack(fill="x", padx=px(18), pady=(px(14), 0))
    if icono:
        etiqueta(cab, I[icono], "icono", ACENTO_T).pack(side="left", padx=(0, px(10)))
    etiqueta(cab, titulo, "seccion").pack(side="left")
    extra = bloque(cab)
    extra.pack(side="right")
    if ayuda:
        parrafo(t, ayuda).pack(fill="x", padx=px(18), pady=(px(3), 0))
    cuerpo = bloque(t)
    cuerpo.pack(fill="both", expand=True, padx=px(18), pady=(px(12), px(18)))
    return t, cuerpo, extra


def renglon(master, texto, pieza, ayuda=None, arriba=0):
    """Etiqueta encima y control debajo (con ayuda gris si hace falta). pieza: función que crea el control en su lugar."""
    f = bloque(master)
    etiqueta(f, texto, "chico_semi", TEXTO_2).pack(anchor="w", pady=(px(arriba), px(5)))
    w = pieza(f)
    w.pack(fill="x")
    if ayuda:
        parrafo(f, ayuda).pack(fill="x", pady=(px(4), 0))
    f.pieza = w
    return f


def encabezado(master, titulo, subtitulo=None):
    f = bloque(master)
    etiqueta(f, titulo, "titulo").pack(anchor="w")
    if subtitulo:
        parrafo(f, subtitulo, "texto", TEXTO_2).pack(fill="x", pady=(px(2), 0))
    return f


class Estado(tk.Frame):
    """Línea de resultado con icono: ok, error, aviso o info."""

    def __init__(self, master):
        super().__init__(master, bg=fondo_de(master))
        self.ico, self.txt = etiqueta(self, letra="icono"), parrafo(self, letra="texto")
        self.ico.pack(side="left", anchor="n", pady=px(2))
        self.txt.pack(side="left", padx=(px(8), 0), fill="x", expand=True)

    def mostrar(self, tipo, texto):
        color = {"ok": OK, "error": ERROR, "aviso": AVISO, "info": TEXTO_2}[tipo]
        self.ico.configure(text=I[tipo] if texto else "", fg=color)
        self.txt.configure(text=texto, fg=TEXTO_2 if tipo == "info" else color)


class Flujo(tk.Frame):
    """Acomoda sus hijos en fila y baja al siguiente renglón cuando ya no caben."""

    def __init__(self, master, sep=8, bajo=None):
        super().__init__(master, bg=fondo_de(master), height=1)
        self.sep, self.bajo, self._ancho = px(sep), px(sep if bajo is None else bajo), 0
        self.bind("<Configure>", lambda ev: ev.width != self._ancho and self.acomodar())

    def acomodar(self):
        self._ancho = W = self.winfo_width()
        if W < 20:
            return
        x = y = alto = 0
        for h in self.winfo_children():
            w, al = h.winfo_reqwidth(), h.winfo_reqheight()
            if x and x + w > W:
                x, y, alto = 0, y + alto + self.bajo, 0
            h.place(x=x, y=y)
            x, alto = x + w + self.sep, max(alto, al)
        self.configure(height=max(1, y + alto))


# --- desplazamiento ---------------------------------------------------------------------------------------------------
class Desplazable(tk.Frame):
    """Zona que se desplaza con la rueda, el panel táctil o su barra. Las cosas van en .interior."""

    def __init__(self, master, ancho=1, alto=1):
        super().__init__(master, bg=fondo_de(master))
        self.cv = tk.Canvas(self, bg=self["bg"], highlightthickness=0, bd=0, width=ancho, height=alto)
        self.barra = tk.Canvas(self, bg=self["bg"], highlightthickness=0, bd=0, width=px(10))
        self.interior = tk.Frame(self.cv, bg=self["bg"])
        self._v = self.cv.create_window(0, 0, window=self.interior, anchor="nw")
        self.interior.bind("<Configure>", lambda ev: self._medir())
        self.cv.bind("<Configure>", lambda ev: (self.cv.itemconfigure(self._v, width=ev.width), self._medir()))
        self.cv.configure(yscrollcommand=lambda a, b: self._barra(float(a), float(b)))
        self.barra.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self._ini = None
        self.barra.bind("<ButtonPress-1>", self._tomar)
        self.barra.bind("<B1-Motion>", self._jalar)
        self.barra.bind("<Configure>", lambda ev: self._barra(*self.cv.yview()))

    def _medir(self):
        alto = max(self.interior.winfo_reqheight(), 1)
        self.cv.configure(scrollregion=(0, 0, 1, alto))
        if alto <= self.cv.winfo_height():
            self.cv.yview_moveto(0)

    def _barra(self, a, b):
        self.barra.delete("all")
        H = self.barra.winfo_height()
        if b - a < .999 and H > 10:
            y0, y1 = round(a * H), round(max(b * H, a * H + px(28)))
            marco(self.barra, px(3), min(y0, H - px(28)), px(9), min(y1, H), px(3), BORDE_CAMPO)

    def rodar(self, d):
        """Mueve d pixeles. False si ya no hay para dónde (así la rueda sigue con la zona de afuera)."""
        total, a, b = max(1, self.interior.winfo_reqheight()), *self.cv.yview()
        if b - a >= .999 or (d < 0 and a <= 0) or (d > 0 and b >= 1):
            return False
        self.cv.yview_moveto(a + d / total)
        return True

    def ver(self, w):
        """Se mueve hasta que w quede a la vista."""
        self.update_idletasks()
        total, alto = max(1, self.interior.winfo_reqheight()), self.cv.winfo_height()
        y, arriba = w.winfo_rooty() - self.interior.winfo_rooty(), self.cv.yview()[0] * total
        if y < arriba:
            self.cv.yview_moveto((y - px(12)) / total)
        elif y + w.winfo_height() > arriba + alto:
            self.cv.yview_moveto((y + w.winfo_height() - alto + px(12)) / total)

    def _tomar(self, ev):
        self._ini = (ev.y, self.cv.yview()[0])

    def _jalar(self, ev):
        self.cv.yview_moveto(self._ini[1] + (ev.y - self._ini[0]) / max(1, self.barra.winfo_height()))


def _rueda(ev):
    """Una sola regla para la rueda: mover la zona desplazable que está bajo el mouse. Sirve también con panel táctil."""
    try:
        w = ev.widget.winfo_containing(ev.x_root, ev.y_root)
    except (AttributeError, KeyError, tk.TclError):
        return
    if Flotante.abierta and w is not None and w.winfo_toplevel() is not Flotante.abierta:
        return Flotante.abierta.cerrar()
    while w is not None:
        rodar = getattr(w, "rodar", None)
        if rodar and rodar(-ev.delta * px(96) / 120):
            return "break"
        w = w.master


# --- paneles y avisos -----------------------------------------------------------------------------------------------------
class Dialogo(tk.Frame):
    """Panel al centro de la ventana, con lo de atrás oscurecido. El contenido va en .cuerpo y los botones en .pie."""
    abiertos = []

    def __init__(self, master, titulo, texto=None, ancho=460, alto=None, al_cerrar=None):
        raiz = master.winfo_toplevel()
        raiz.update_idletasks()
        super().__init__(raiz, bg=mezcla(FONDO, "#000000", .45))
        try:
            foto = ImageGrab.grab(window=raiz.winfo_id()).convert("RGB")
            self._foto_pil = Image.blend(foto, Image.new("RGB", foto.size, "#000000"), .5)
        except (OSError, ValueError):
            self._foto_pil = None  # sin la foto queda el fondo liso
        if self._foto_pil:
            self._foto = ImageTk.PhotoImage(self._foto_pil)
            tk.Label(self, image=self._foto, bd=0).place(x=0, y=0)
        self.al_cerrar, self._antes, self._foco = al_cerrar, raiz.grab_current(), raiz.focus_get() if raiz.focus_displayof() else None
        self.caja = Caja(self, SUPERFICIE, BORDE_CAMPO, 12)
        self.caja.bind("<Configure>", lambda ev: self._esquinas_foto(), add="+")
        W, H = raiz.winfo_width(), raiz.winfo_height()
        medidas = {"width": min(px(ancho), W - px(24))}
        if alto:
            medidas["height"] = min(px(alto), H - px(24))
        self.caja.place(relx=.5, rely=.5, anchor="center", **medidas)
        cab = bloque(self.caja)
        cab.pack(fill="x", padx=(px(22), px(12)), pady=(px(14), 0))
        etiqueta(cab, titulo, "seccion").pack(side="left")
        Boton(cab, "", "cerrar", self.cerrar, "sutil", "Cerrar (Esc)").pack(side="right")
        if texto:
            parrafo(self.caja, texto, "texto", TEXTO_2).pack(fill="x", padx=px(22), pady=(px(4), 0))
        self.pie = bloque(self.caja)
        self.pie.pack(side="bottom", fill="x", padx=px(22), pady=(0, px(20)))
        self.cuerpo = bloque(self.caja)
        self.cuerpo.pack(fill="both", expand=True, padx=px(22), pady=px(14))
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        Dialogo.abiertos.append(self)
        self.bind_all("<Escape>", lambda ev: Dialogo.abiertos and not Flotante.abierta and Dialogo.abiertos[-1].cerrar())
        self.bind_all("<FocusIn>", self._cuidar_foco, add="+")
        luego(self, 0, self._tomar)

    def _tomar(self):
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _esquinas_foto(self):
        """Las esquinas redondas del panel dejan ver lo que hay atrás."""
        c, r = self.caja, px(12)
        W, H, x0, y0 = c.winfo_width(), c.winfo_height(), c.winfo_x(), c.winfo_y()
        if not self._foto_pil or W < 3 * r:
            return
        n, k = 2 * r, 6
        fuera, dentro = (Image.new("L", (n * k, n * k), 0) for _ in range(2))
        ImageDraw.Draw(fuera).ellipse((0, 0, n * k - 1, n * k - 1), fill=255)
        ImageDraw.Draw(dentro).ellipse((k, k, n * k - 1 - k, n * k - 1 - k), fill=255)
        fuera, dentro = fuera.resize((n, n), Image.BOX), dentro.resize((n, n), Image.BOX)
        self._puntas = []
        for i, (x, y) in enumerate(((0, 0), (W - r, 0), (0, H - r), (W - r, H - r))):
            m = (i % 2 * r, i // 2 * r, i % 2 * r + r, i // 2 * r + r)
            im = self._foto_pil.crop((x0 + x, y0 + y, x0 + x + r, y0 + y + r))
            im.paste(BORDE_CAMPO, mask=fuera.crop(m))
            im.paste(SUPERFICIE, mask=dentro.crop(m))
            self._puntas.append(ImageTk.PhotoImage(im))
            c.create_image(x, y, image=self._puntas[-1], anchor="nw")

    def _cuidar_foco(self, ev):
        """Con Tab no se sale del panel hacia lo que está tapado."""
        if Dialogo.abiertos and Dialogo.abiertos[-1] is self and not Flotante.abierta:
            w = ev.widget
            while w is not None and w is not self:
                w = getattr(w, "master", None)
            if w is None:
                primero = self.caja.tk_focusNext()
                if primero and str(primero).startswith(f"{self}."):  # recién abierto todavía da uno de atrás
                    primero.focus_set()

    def boton(self, texto, comando, tipo="normal", icono=None):
        b = Boton(self.pie, texto, icono, comando, tipo, alto=36)
        b.pack(side="right", padx=(px(8), 0))
        return b

    def cerrar(self):
        if self in Dialogo.abiertos:
            Dialogo.abiertos.remove(self)
        if not self.winfo_exists():
            return
        self.grab_release()
        self.destroy()
        for w, hacer in ((self._antes, "grab_set"), (self._foco, "focus_set")):
            if w is not None and w.winfo_exists():
                getattr(w, hacer)()
        if self.al_cerrar:
            self.al_cerrar()


def pedir_texto(master, titulo, valor, aceptar, texto=None, boton="Guardar", sugerencia="", secreto=False):
    """Pregunta un texto. aceptar(texto) lo recibe; si lanza ValueError se muestra ahí mismo y se puede corregir."""
    d = Dialogo(master, titulo, texto)
    c = Campo(d.cuerpo, valor, sugerencia, secreto=secreto, ancho=30)
    c.pack(fill="x")
    malo = Estado(d.cuerpo)
    malo.pack(fill="x", pady=(px(8), 0))

    def listo(ev=None):
        try:
            aceptar(c.valor.strip())
        except (ValueError, OSError) as ex:
            c.marcar(True)
            return malo.mostrar("error", str(ex) if isinstance(ex, ValueError) else "Windows no dejó hacer el cambio. Intente otra vez")
        d.cerrar()

    d.boton(boton, listo, "primario")
    d.boton("Cancelar", d.cerrar)
    c.ent.bind("<Return>", listo)
    c.ent.focus_set()
    c.ent.select_range(0, "end")
    return d


def confirmar(master, titulo, texto, boton, hacer, tipo="peligro"):
    """Solo para lo que no tiene regreso; lo demás se hace y se puede deshacer."""
    d = Dialogo(master, titulo, texto)
    b = d.boton(boton, lambda: (d.cerrar(), hacer()), tipo)
    d.boton("Cancelar", d.cerrar)
    b.focus_set()
    return d


class Aviso(Caja):
    """Mensaje abajo de la ventana que se quita solo. acciones: [(texto, función)], por ejemplo Deshacer."""
    actual = None

    def __init__(self, raiz, texto, tipo="ok", acciones=(), segundos=7, detalle=None):
        if Aviso.actual is not None and Aviso.actual.winfo_exists():
            Aviso.actual.destroy()
        super().__init__(raiz, ELEVADO, BORDE_CAMPO, 10)
        Aviso.actual = self
        color = {"ok": OK, "error": ERROR, "aviso": AVISO, "info": ACENTO_T}[tipo]
        etiqueta(self, I[tipo], "icono_g", color).pack(side="left", padx=(px(16), 0), pady=px(12))
        t = bloque(self)
        t.pack(side="left", padx=px(12), pady=px(12))
        etiqueta(t, texto, "semi", justify="left", wraplength=px(460)).pack(anchor="w")
        if detalle:
            etiqueta(t, detalle, "chico", TEXTO_2, justify="left", wraplength=px(460)).pack(anchor="w", pady=(px(2), 0))
        for i, (nombre, hacer) in enumerate(acciones):
            Boton(self, nombre, None, lambda hacer=hacer: (self.destroy(), hacer()), "primario" if i == 0 else "normal").pack(side="left", padx=(0, px(8)))
        Boton(self, "", "cerrar", self.destroy, "sutil").pack(side="left", padx=(0, px(8)))
        self.place(relx=.5, rely=1, y=-px(20), anchor="s")
        tk.Misc.lift(self)  # el lift de un Canvas es para sus dibujos
        if segundos:
            luego(self, segundos * 1000, self.destroy)


class Avance(tk.Canvas):
    """Barra que se llena del 0 al 100 %."""

    def __init__(self, master, ancho=200, alto=8):
        super().__init__(master, bg=fondo_de(master), highlightthickness=0, bd=0, width=px(ancho), height=px(alto))
        self.pct = 0
        self.bind("<Configure>", lambda ev: self.poner(self.pct))

    def poner(self, pct):
        self.pct = max(0, min(100, pct))
        W, H = self.winfo_width(), self.winfo_height()
        self.delete("lleno")
        marco(self, 0, 0, W, H, H // 2, mezcla(BORDE_CAMPO, self["bg"], .4))
        x = round(W * self.pct / 100)
        if x >= H:
            marco(self, 0, 0, x, H, H // 2, ACENTO_T, fuera=mezcla(BORDE_CAMPO, self["bg"], .4), tag="lleno")
            self.tag_raise("lleno")
