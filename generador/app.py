"""Generador de Boletas: ventana principal. Ejecutar: python app.py"""
import copy
import ctypes
import os
import subprocess
import sys
import tkinter as tk
from collections import deque
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageTk

import estilo as e
import fechas
import paginas
import perfiles
import trabajos
from editor import Editor
from estilo import Boton, Campo, I, bloque, etiqueta, px
from imagen import limpiar_cache
from pagina import VACIO, PaginaBoletas
from presentacion import Presentacion

RECURSOS = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "recursos"  # logo: va dentro del exe
MENU = [("generar", "Generar boletas"), ("cargar", "Volver a imprimir"), ("mezclar", "Mezclar números"), ("generaciones", "Generaciones"), None,
        ("buscar", "Buscar número"), ("verificar", "Verificar código"), ("repetidos", "Revisar repetidos"), ("qr", "Código QR"), None,
        ("personalizar", "Personalizar")]


class App(tk.Tk):
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # nítido en laptops con la pantalla al 125 o 150 %
        except OSError:
            pass
        super().__init__(className="GeneradorBoletas")
        self.withdraw()
        self.ajustes = perfiles.cargar_ajustes()
        self._primera_vez()
        self.formas, self.cola, self.abierta, self.editor, self.paginas, self.actual = {}, trabajos.Cola(), {}, None, {}, "generar"
        self._luego, self._listos, self._chico = deque(), [], None
        self.after(4000, limpiar_cache)
        self._tema()
        self.title("Generador de boletas")
        self.iconbitmap(default=str(RECURSOS / "icono.ico"))
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.bind("<Control-Return>", lambda ev: self._principal())
        self.report_callback_exception = self._falla
        self.intro, self._normal, self._grande = None, None, False
        self.bind("<Configure>", self._cambio_tamano)
        self._tamano()
        if self.ajustes.get("clave"):
            self._candado()
        else:
            self._construir()
        if self.ajustes.get("presentacion", True):
            self.intro = Presentacion(self, RECURSOS / "logo.png", self._empezar)
        self.update_idletasks()
        self._mostrar(self.ajustes.get("ventana", {}).get("completa", self.winfo_screenheight() < 900))
        if self.intro:
            self.update()
            self.intro.arrancar()

    def _mostrar(self, completa):
        self.state("zoomed") if completa else self.deiconify()

    def _empezar(self):
        """Se picó Comenzar."""
        self.intro = None
        campo = getattr(self, "_campo_clave", None)
        (campo.ent if campo and campo.winfo_exists() else self).focus_set()

    # --- arranque ---------------------------------------------------------------------------------
    def _primera_vez(self):
        """Al venir de una versión anterior, arranca ya con lo que se ha usado: carpetas y teléfonos."""
        a = self.ajustes
        for k in ("recientes", "carpetas"):
            a.setdefault(k, {})
        gens = [g for g in a.get("generaciones", []) if g.get("tipo") == "Generación"]
        donde = list(dict.fromkeys(str(Path(g["carpeta"]).parent) for g in gens if Path(g["carpeta"]).parent.is_dir()))
        a["recientes"].setdefault("guardar", donde[:8])
        if donde:
            a["carpetas"].setdefault("guardar", donde[0])
        if "telefono" not in a["recientes"]:
            datos = [(perfiles.cargar(n) or {"generar": {}})["generar"] for n in perfiles.listar()]
            for k in trabajos.DATOS:
                a["recientes"][k] = list(dict.fromkeys(d[k] for d in datos if d.get(k)))[:12]
        if a.get("qr_link"):
            a["recientes"].setdefault("enlace", [a["qr_link"]])

    def _tema(self):
        a = self.ajustes
        e.aplicar_tema(self, a.get("tema", "Claro"), a.get("acento", "Azul"), self._zoom())

    def _pantalla(self):
        """La parte útil de la pantalla donde se dejó la ventana."""
        v = self.ajustes.get("ventana", {})
        return e.zona(v.get("x", 0) + 40, v.get("y", 0) + 20)

    def _zoom(self):
        """El tamaño elegido o, si no se ha elegido, el que mejor queda en esta pantalla. Nunca uno con el que la ventana no
        quepa: al viajar, los ajustes pueden venir de una pantalla más grande."""
        x0, y0, x1, y1 = self._pantalla()
        cabe = min((x1 - x0) / 920, (y1 - y0) / 600) * 9600 / self.winfo_fpixels("1i")
        return max(60, min(self.ajustes.get("zoom") or (100 if cabe >= 118 else 90), cabe))

    def _minimo(self):
        """Lo más chica que puede ser la ventana. Siempre deja acomodarla a media pantalla."""
        x0, y0, x1, y1 = self._pantalla()
        self.minsize(min(px(900), (x1 - x0) // 2 - 16), px(560))

    def _tamano(self):
        """La ventana queda como se dejó la última vez (chica, grande o a media pantalla), si esa pantalla sigue conectada."""
        self._minimo()
        v = self.ajustes.get("ventana", {})
        x0, y0, x1, y1 = self._pantalla()
        w, h = min(v.get("w", px(1320)), x1 - x0), min(v.get("h", px(860)), y1 - y0 - 40)
        x, y = v.get("x", x0 + (x1 - x0 - w) // 2), v.get("y", y0 + max(0, (y1 - y0 - h) // 2 - 20))
        x, y = max(x0, min(x, x1 - w)), max(y0, min(y, y1 - h))
        if {"x", "y", "w", "h"} <= set(v) and x0 - 12 <= v["x"] and y0 - 2 <= v["y"] and v["x"] + v["w"] <= x1 + 12 and v["y"] + v["h"] <= y1:
            x, y, w, h = (v[k] for k in "xywh")  # cabe tal cual; a media pantalla Windows la saca unos puntos de la orilla
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _logo_de(self, n, fijo=False):
        """El logo sin fondo, de n pixeles por lado (fijo: sin seguir el tamaño de la interfaz)."""
        n = n if fijo else px(n)
        with Image.open(RECURSOS / "logo.png") as im:
            return ImageTk.PhotoImage(im.convert("RGBa").resize((n, n), Image.LANCZOS).convert("RGBA"), master=self)

    def _candado(self):
        """Pide la contraseña antes de armar la ventana."""
        self._logo_candado = self._logo_de(200)
        c = bloque(self)
        c.place(relx=.5, rely=.45, anchor="center")
        etiqueta(c, image=self._logo_candado).pack(pady=(0, px(16)))
        etiqueta(c, "Generador de boletas", "titulo").pack(pady=(0, px(14)))
        campo = self._campo_clave = Campo(c, "", "Contraseña", secreto=True, ancho=24, icono="candado")
        campo.pack(fill="x")
        malo = etiqueta(c, "", "chico", e.ERROR)
        malo.pack(pady=(px(6), px(6)))

        def entrar(ev=None):
            if perfiles.clave_correcta(campo.valor, self.ajustes["clave"]):
                c.destroy()
                self._construir()
            else:
                malo.configure(text="Esa no es. Intente otra vez")
                campo.marcar(True)
                campo.ent.select_range(0, "end")
        campo.ent.bind("<Return>", entrar)
        Boton(c, "Entrar", None, entrar, "primario", alto=40).pack(fill="x")
        campo.ent.focus_set()

    def _construir(self):
        """Arma toda la ventana con los colores y el tamaño elegidos. Lo que se estaba llenando está en self.formas."""
        for w in self.winfo_children():
            w.destroy()
        e.Dialogo.abiertos.clear()
        e.Flotante.abierta = None
        self.paginas, self._chico = {}, None
        self.lateral = tk.Frame(self, bg=e.LATERAL)
        self.lateral.pack(side="left", fill="y")
        self.barra = tk.Frame(self, bg=e.SUPERFICIE)
        self._armar_barra()
        self.zona = tk.Frame(self, bg=e.FONDO)
        self.zona.pack(side="top", fill="both", expand=True)
        self._menu(self.winfo_width() < px(1180) if self.winfo_width() > 10 else False)
        self.ir(self.actual)

    def rehacer(self, **cambios):
        """Aplica otro tema, color o tamaño en el momento, sin reiniciar."""
        self.ajustes.update(cambios)
        self.guardar()
        self._tema()
        self._minimo()
        self._construir()

    # --- menú ---------------------------------------------------------------------------------------
    def _cambio_tamano(self, ev):
        if ev.widget is not self:
            return
        h, u = int(self.wm_frame(), 16), ctypes.windll.user32
        if self.winfo_viewable() and not u.IsIconic(h):  # minimizada no cuenta: se recuerda cómo estaba antes
            self._grande = bool(u.IsZoomed(h))
            if self._grande:
                self._zona_grande = e.zona(self.winfo_rootx() + self.winfo_width() // 2, self.winfo_rooty() + 40)
            else:
                self._normal = {"x": self.winfo_x(), "y": self.winfo_y(), "w": self.winfo_width(), "h": self.winfo_height()}
        if self._chico is not None and (ev.width < px(1180)) != self._chico:
            self._menu(ev.width < px(1180))

    def _menu(self, chico):
        """El menú de la izquierda. En ventanas angostas se queda en puros iconos para dejarle lugar a lo importante."""
        self._chico = chico
        for w in self.lateral.winfo_children():
            w.destroy()
        cab = bloque(self.lateral)
        cab.pack(fill="x", padx=px(12 if chico else 18), pady=(px(18), px(14)))
        self._logo = self._logo_de(44)
        etiqueta(cab, image=self._logo).pack(side="top" if chico else "left")
        if not chico:
            t = bloque(cab)
            t.pack(side="left", padx=(px(10), 0))
            etiqueta(t, "Generador de boletas", "semi").pack(anchor="w")
            etiqueta(t, "koy · rifas y sorteos", "chico", e.TEXTO_3).pack(anchor="w")
        self.nav = {}
        for item in MENU:
            if not item:
                tk.Frame(self.lateral, bg=e.BORDE, height=1).pack(fill="x", padx=px(16), pady=px(8))
                continue
            clave, texto = item
            c = tk.Canvas(self.lateral, bg=e.LATERAL, highlightthickness=0, bd=0, height=px(38), width=px(48 if chico else 206), cursor="hand2", takefocus=1)
            c.pack(padx=px(8), pady=px(1))
            c.bind("<ButtonRelease-1>", lambda ev, k=clave: self.ir(k))
            for t in ("<Return>", "<space>"):
                c.bind(t, lambda ev, k=clave: self.ir(k))
            for ev, si in (("<Enter>", True), ("<Leave>", False), ("<FocusIn>", False), ("<FocusOut>", False), ("<Configure>", False)):
                c.bind(ev, lambda ev, k=clave, si=si: self._pintar_nav(k, si), add="+")
            if chico:
                e.globo(c, texto)
            self.nav[clave] = c

    def _pintar_nav(self, clave, sobre=False):
        c, texto, es = self.nav[clave], dict(m for m in MENU if m)[clave], clave == self.actual
        W, H = c.winfo_width(), c.winfo_height()
        c.delete("all")
        if es or sobre:
            e.marco(c, 0, 0, W, H, px(7), e.SUPERFICIE if es else e.mezcla(e.LATERAL, e.HOVER, .7))
        if es:
            c.create_rectangle(0, H * .28, px(3), H * .72, fill=e.ACENTO_T, outline="")
        c.create_text(px(24), H / 2, text=I[clave], font=e.F["icono"], fill=e.ACENTO_T if es else e.TEXTO_2)
        if not self._chico:
            c.create_text(px(44), H / 2, text=texto, font=e.F["semi" if es else "texto"], fill=e.TEXTO, anchor="w")
        if e._teclado and c.focus_displayof() is c:
            c.create_rectangle(2, 2, W - 3, H - 3, outline=e.TEXTO)

    def ir(self, clave):
        """Cambia de página. Cada una se arma la primera vez que se abre."""
        antes, self.actual = self.actual, clave
        if clave not in self.paginas:
            self.zona.update_idletasks()
            clase = {"generar": PaginaBoletas, "cargar": PaginaBoletas, "mezclar": PaginaBoletas}.get(clave)
            self.paginas[clave] = clase(self.zona, self, clave) if clase else paginas.PAGINAS[clave](self.zona, self)
            self.paginas[clave].place(relwidth=1, relheight=1)
        elif antes != clave and hasattr(self.paginas[clave], "al_mostrar"):
            self.paginas[clave].al_mostrar()
        self.paginas[clave].lift()
        for k in self.nav:
            self._pintar_nav(k)
        return self.paginas[clave]

    def _principal(self):
        p = self.paginas.get(self.actual)
        if p and not self.intro and hasattr(p, "principal") and not self.editor and not e.Dialogo.abiertos:
            p.principal()

    # --- lo que se recuerda ----------------------------------------------------------------------------
    def forma(self, modo):
        """Lo que se va llenando en una página de imprimir. La de Generar empieza como se dejó la última vez."""
        if modo not in self.formas:
            d = self.formas[modo] = {**copy.deepcopy(VACIO), **(self.ajustes.get("ultimo", {}) if modo == "generar" else {"copias": int(modo == "mezclar")})}
            p = perfiles.cargar(d["estilo"]) if d["estilo"] else None
            if p:
                d.update(fondo=p["fondo"], layout=copy.deepcopy(p["layout"]))
            elif d["estilo"] or not os.path.exists(d["fondo"]):
                d.update(estilo="", fondo="", layout=None)
            try:
                if fechas.leer(d["fecha"]) < date.today():
                    raise ValueError
            except ValueError:
                d["fecha"] = f"{date.today():%d/%m/%Y}"
        return self.formas[modo]

    def renombrado(self, viejo, nuevo):
        """Un estilo cambió de nombre o de carpeta: las páginas que lo tienen elegido lo siguen teniendo."""
        p = perfiles.cargar(nuevo)
        for d in self.formas.values():
            if d["estilo"] == viejo:
                d.update(estilo=nuevo, fondo=p["fondo"], layout=copy.deepcopy(p["layout"]))

    def recientes(self, campo):
        return self.ajustes["recientes"].get(campo, [])

    def recordar(self, campo, valor):
        """Lo último escrito en un campo, sin repetir y lo más nuevo primero."""
        valor = valor.strip()
        if valor:
            self.ajustes["recientes"][campo] = [valor, *(v for v in self.recientes(campo) if v.lower() != valor.lower())][:12]

    def olvidar(self, campo, valor):
        self.ajustes["recientes"][campo] = [v for v in self.recientes(campo) if v != valor]
        self.guardar()

    def carpeta(self, clave, defecto=None):
        """La última carpeta usada para algo. Si ya no existe, la más cercana que sí."""
        r = self.ajustes["carpetas"].get(clave)
        if r:
            r = Path(r)
            while not r.is_dir() and r.parent != r:
                r = r.parent
            if r.is_dir() and r.parent != r:
                return r
        for r in (defecto, Path.home() / "Downloads", Path.home() / "Documents", Path.home()):
            if r and Path(r).is_dir():
                return Path(r)

    def poner_carpeta(self, clave, ruta):
        self.ajustes["carpetas"][clave] = str(ruta)
        self.guardar()

    def fondos(self):
        r = self.ajustes["carpetas"].get("fondos")
        return Path(r) if r and Path(r).is_dir() else perfiles.FONDOS

    def guardar(self):
        if "generar" in self.formas:
            self.ajustes["ultimo"] = {k: v for k, v in self.formas["generar"].items() if k not in ("origen", "a_mano", "guardar", "titulo", "nombres")}
        perfiles.guardar_ajustes(self.ajustes)

    # --- avisos y tareas chicas ---------------------------------------------------------------------------
    def avisar(self, texto, tipo="ok", acciones=(), detalle=None, segundos=None):
        e.Aviso(self, texto, tipo, acciones, segundos or (12 if tipo == "error" else 7), detalle)

    def despues(self, f):
        """Hace f cuando la ventana esté desocupada, de una en una (miniaturas): así nunca se traba."""
        self._luego.append(f)
        if len(self._luego) == 1:
            self.after(1, self._una)

    def _una(self):
        if self._luego:
            try:
                self._luego[0]()
            finally:
                self._luego.popleft()
                if self._luego:
                    self.after(1, self._una)

    def _falla(self, tipo, valor, traza):
        """Un error que no se esperaba: se anota y se avisa, sin cerrar el programa."""
        import traceback
        texto = "".join(traceback.format_exception(tipo, valor, traza))
        print(texto, file=sys.stderr) if sys.stderr else None
        try:
            with open(perfiles.BASE / "errores.txt", "a", encoding="utf-8") as fh:
                fh.write(f"--- {datetime.now():%d/%m/%Y %H:%M} · versión {e.VERSION}\n{texto}\n")
        except OSError:
            pass
        self.avisar("Algo no salió bien", "error", detalle="Puede seguir trabajando. Quedó anotado en errores.txt, junto al programa")

    def editar(self, pagina, vista="boleta", estado=None):
        self.editor = Editor(self, pagina, vista, estado)

    # --- impresiones en proceso ------------------------------------------------------------------------------
    def _armar_barra(self):
        b = self.barra
        self.b_txt = etiqueta(b, "", "semi")
        self.b_txt.pack(side="left", padx=(px(20), px(14)), pady=px(12))
        Boton(b, "Cancelar", None, self._cancelar, "sutil", alto=30).pack(side="right", padx=px(12))
        self.b_pct = etiqueta(b, "0 %", "seccion", e.ACENTO_T, width=6, anchor="e")
        self.b_pct.pack(side="right", padx=(px(10), 0))
        self.b_av = e.Avance(b, 200, 10)
        self.b_av.pack(side="left", fill="x", expand=True)

    def encolar(self, lista, estilo=""):
        for t in lista:
            t.estilo = estilo
        self._total = len(lista) + (self._total if self.cola.lista else 0)
        self.cola.agregar(lista)
        self.guardar()
        self._vigilar()

    def _vigilar(self):
        """Diez veces por segundo mira el avance, anota las que terminan y avisa al acabar todas."""
        if getattr(self, "_vigia", None):
            self.after_cancel(self._vigia)
            self._vigia = None
        for t in self.cola.recoger():
            if t.estado == "listo":
                self.ajustes.setdefault("generaciones", []).insert(0, {**trabajos.registro(t, f"{datetime.now():%d/%m/%Y %H:%M}"), "estilo": t.estilo})
                self.abierta = {"ruta": str(t.archivos["gnb"]), "boletas": t.resultado[0], "config": t.resultado[1]}
                t.resultado = None
            self._listos.append(t)
            self.guardar()
        lista = self.cola.lista
        if lista:
            t = lista[0]
            n = self._total - len(lista) + 1
            self.b_txt.configure(text=f"{t.nombre}  ·  {t.paso}" + (f"  ·  {n} de {self._total}" if self._total > 1 else ""))
            self.b_av.poner(t.pct)
            self.b_pct.configure(text=f"{t.pct:.0f} %")
            if not self.barra.winfo_manager():
                self.barra.pack(side="bottom", fill="x", before=self.zona)
        else:
            self.barra.pack_forget()
        if "generaciones" in self.paginas:
            self.paginas["generaciones"].avance(lista)
        if lista:
            self._vigia = self.after(100, self._vigilar)
        elif self._listos:
            self._terminadas()

    def _terminadas(self):
        """Un solo aviso cuando acaba toda la cola."""
        todos, self._listos = self._listos, []
        bien, mal = [t for t in todos if t.estado == "listo"], [t for t in todos if t.estado == "error"]
        for p in self.paginas.values():
            if hasattr(p, "refrescar"):
                p.refrescar()
        if mal:
            return self.avisar(f"No se pudo terminar {mal[0].nombre}", "error", detalle=mal[0].error, segundos=20)
        if not bien:
            return self.avisar("Impresión cancelada", "info")
        t = bien[0]
        abrir = lambda ruta: lambda: os.startfile(ruta)
        imprimir = "Al imprimir, que diga «Tamaño real» y no «Ajustar»."
        if len(bien) == 1:
            self.avisar(f"Listo: {t.nombre}", detalle=f"{t.hojas:,} hojas. {imprimir}", acciones=[("Abrir PDF", abrir(t.archivos["pdf"])), ("Abrir carpeta", abrir(t.carpeta))], segundos=15)
        else:
            self.avisar(f"Listas {len(bien)} impresiones", detalle=f"{sum(x.hojas for x in bien):,} hojas. {imprimir}",
                        acciones=[("Abrir carpeta", abrir(t.carpeta)), ("Verlas", lambda: self.ir("generaciones"))], segundos=15)
        if self.ajustes.get("abrir_pdf"):
            os.startfile(t.archivos["pdf"])

    def _cancelar(self):
        for t in self.cola.lista:
            t.cancelar = True

    def _cerrar(self):
        if self.cola.lista:
            return e.confirmar(self, "Todavía se está imprimiendo", "Si sale ahora, lo que falta no se termina.", "Salir de todos modos", self._salir)
        if self.editor and self.editor.cambiado():
            return e.confirmar(self, "Hay cambios sin guardar en la plantilla", "Si sale ahora se pierden.", "Salir sin guardar", self._salir)
        self._salir()

    def _salir(self):
        v = self._normal or {k: v for k, v in self.ajustes.get("ventana", {}).items() if k in ("x", "y", "w", "h")}
        if self._grande:  # que abra completa en la misma pantalla donde estaba
            x0, y0, x1, y1 = self._zona_grande
            if v and not (x0 - 12 <= v["x"] + 40 < x1 and y0 <= v["y"] + 20 < y1):
                v = {**v, "x": x0 + 40, "y": y0 + 20}
            v = v or {"x": x0 + 40, "y": y0 + 20, "w": px(1320), "h": px(860)}
        if v:
            self.ajustes["ventana"] = {**v, "completa": self._grande}
        self.guardar()
        self.destroy()

    def destroy(self):
        for pendiente in self.tk.splitlist(self.tk.call("after", "info")):
            self.after_cancel(pendiente)
        super().destroy()


def otra_copia():
    """Abre otra vez el programa (después de importar todo, para que arranque limpio)."""
    subprocess.Popen([sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)])


if __name__ == "__main__":
    App().mainloop()
