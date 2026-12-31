"""Las demás páginas: Generaciones, las herramientas (buscar, verificar, repetidos, QR) y Personalizar."""
import os
import threading
import tkinter as tk
import zipfile
from datetime import date
from pathlib import Path
from tkinter import filedialog

from PIL import Image, ImageTk

import dibujo
import estilo as e
import fechas
import perfiles
import trabajos
from estilo import Boton, Campo, I, Interruptor, Segmentos, bloque, etiqueta, parrafo, px, renglon, tarjeta
from motor import buscar_numero, repetidos, validar_codigo
from pagina import ElegirGeneracion, recortar


class Pagina(tk.Frame):
    """Página con título, que se desplaza y no se estira de más en pantallas anchas. Lo suyo va en self.p."""

    def __init__(self, master, app, titulo, subtitulo, ancho=860):
        super().__init__(master, bg=e.FONDO)
        self.app = app
        self.zona = e.Desplazable(self)
        self.zona.pack(fill="both", expand=True)
        self.p = bloque(self.zona.interior)
        self.p.pack(fill="both", expand=True, padx=px(26), pady=(px(20), px(24)))
        self.zona.interior.bind("<Configure>", lambda ev: self.p.pack_configure(padx=(px(26), max(px(26), ev.width - px(ancho) - px(26)))), add="+")
        e.encabezado(self.p, titulo, subtitulo).pack(fill="x", pady=(0, px(14)))


# --- generaciones -------------------------------------------------------------------------------------------
class Generaciones(Pagina):
    TIPOS = {"Todas": None, "Generaciones": "Generación", "Mezcladas": "Mezclada", "Reimpresiones": "Reimpresión"}

    def __init__(self, master, app):
        super().__init__(master, app, "Generaciones", "Todo lo que ha impreso, en la carpeta donde lo guardó. Desde aquí se abre, se vuelve a imprimir o se mezcla.", 1000)
        self.haciendo = bloque(self.p)
        self.haciendo.pack(fill="x")
        self.filas = {}
        barra = bloque(self.p)
        barra.pack(fill="x", pady=(0, px(12)))
        self.tipo = Segmentos(barra, list(self.TIPOS), "Todas", lambda v: self.pintar())
        self.tipo.pack(side="left")
        self.busca = Campo(barra, "", "Buscar por nombre o carpeta", lambda t: self.pintar(), icono="buscar", ancho=26)
        self.busca.pack(side="right")
        self.lista = bloque(self.p)
        self.lista.pack(fill="x")
        self.ver, self._buscando, self._pintada, self._vez = 25, False, None, 0
        self.al_mostrar()

    def al_mostrar(self):
        self.avance(self.app.cola.lista)
        if self._huella() != self._pintada:  # si nada cambió, la lista ya está bien
            self.pintar()
        self._buscar_movidas()

    refrescar = al_mostrar

    def _huella(self):
        return [(g["carpeta"], g["hecha"], Path(g["carpeta"]).is_dir()) for g in self.app.ajustes.get("generaciones", [])]

    # las que se están haciendo
    def avance(self, trabajos_):
        for t in [t for t in self.filas if t not in trabajos_]:
            self.filas.pop(t)[0].destroy()
        if not trabajos_:
            self.haciendo.configure(height=1)  # al quedarse vacío, tk no lo encoge solo
        for t in trabajos_:
            if t not in self.filas:
                c = e.Caja(self.haciendo, e.SUPERFICIE, e.ACENTO_T, 10)
                c.pack(fill="x", pady=(0, px(8)))
                f = bloque(c)
                f.pack(fill="x", padx=px(18), pady=(px(12), px(6)))
                etiqueta(f, t.nombre, "semi").pack(side="left")
                pct = etiqueta(f, "", "semi", e.ACENTO_T)
                pct.pack(side="right")
                paso = etiqueta(f, "", "chico", e.TEXTO_2)
                paso.pack(side="left", padx=px(12))
                av = e.Avance(c, 200, 8)
                av.pack(fill="x", padx=px(18), pady=(0, px(14)))
                self.filas[t] = (c, paso, pct, av)
            _, paso, pct, av = self.filas[t]
            paso.configure(text=t.paso)
            pct.configure(text=f"{t.pct:.0f} %" if t.estado == "haciendo" else "")
            av.poner(t.pct)

    def _ordenadas(self):
        """Cada generación seguida de lo que tiene adentro: [(generación, va adentro de otra)]."""
        todas = self.app.ajustes.get("generaciones", [])
        por = {g["carpeta"]: g for g in todas}
        dentro = lambda g: str(Path(g["carpeta"]).parent) in por
        res = []
        for g in todas:
            if not dentro(g):
                res.append((g, False))
                res += [(h, True) for h in reversed(todas) if g["carpeta"] in map(str, Path(h["carpeta"]).parents)]
        ya = {id(g) for g, _ in res}
        return res + [(g, False) for g in todas if id(g) not in ya]

    def pintar(self):
        for w in self.lista.winfo_children():
            w.destroy()
        self._pintada, self._vez = self._huella(), self._vez + 1
        t, busca, vez = self.TIPOS[self.tipo.valor], e.sin_acentos(self.busca.valor), self._vez
        lista = [(g, d and not t) for g, d in self._ordenadas() if (not t or g["tipo"] == t) and busca in e.sin_acentos(g["nombre"] + g["carpeta"])]
        if not lista:
            vacio = "Nada con ese nombre." if busca or t else "Todavía no hay generaciones. Aparecen aquí al terminar de generar."
            parrafo(self.lista, vacio, "texto", e.TEXTO_2).pack(fill="x")
        for i, (g, dentro) in enumerate(lista[:self.ver]):
            if i < 7:
                self._fila(g, dentro)
            else:
                self.app.despues(lambda g=g, dentro=dentro: vez == self._vez and self.winfo_exists() and self._fila(g, dentro))
        self.app.despues(lambda: vez == self._vez and self.winfo_exists() and self._final(lista))

    def _final(self, lista):
        perdidas = [g for g, _ in lista if not Path(g["carpeta"]).is_dir()]
        if len(perdidas) > 2 and not self._buscando:
            Boton(self.lista, f"Quitar de la lista las {len(perdidas)} que ya no están", "quitar", lambda: self._quitar(*perdidas), "sutil").pack(pady=(px(4), px(8)))
        if len(lista) > self.ver:
            Boton(self.lista, f"Ver las otras {len(lista) - self.ver}", "abajo", lambda: (setattr(self, "ver", self.ver + 50), self.pintar())).pack(pady=px(8))

    def _fila(self, g, dentro):
        existe = Path(g["carpeta"]).is_dir()
        c = e.Caja(self.lista, e.SUPERFICIE, e.BORDE, 10)
        c.pack(fill="x", pady=(0, px(8)), padx=(px(30) if dentro else 0, 0))
        botones = bloque(c)
        botones.pack(side="right", padx=(px(8), px(12)))
        menu = [("quitar", "Quitar de la lista", lambda: self._quitar(g))]
        if existe:
            pdf, gnb = Path(g.get("pdf") or "-"), trabajos.archivo_gnb(g)
            if pdf.is_file():
                Boton(botones, "PDF", "documento", lambda: os.startfile(pdf), ayuda="Abrir el PDF para imprimir").pack(side="left", padx=(0, px(6)))
            Boton(botones, "Carpeta", "carpeta", lambda: os.startfile(g["carpeta"])).pack(side="left", padx=(0, px(6)))
            if gnb:
                menu = [("cargar", "Volver a imprimir", lambda: self.app.ir("cargar").origen.abrir(gnb)), ("mezclar", "Mezclar sus números", lambda: self.app.ir("mezclar").origen.abrir(gnb)),
                        ("buscar", "Buscar un número", lambda: self.app.ir("buscar").origen.abrir(gnb))] + menu
        else:
            Boton(botones, "Buscar carpeta", "buscar", lambda: self._elegir_movida(g)).pack(side="left", padx=(0, px(6)))
        mas = Boton(botones, "", "mas", lambda: e.menu(mas, menu), "sutil", "Más opciones")
        mas.pack(side="left")
        t = bloque(c)
        t.pack(side="left", fill="x", expand=True, padx=(px(18), 0), pady=px(11))
        fila = bloque(t)
        fila.pack(fill="x")
        etiqueta(fila, I[{"Mezclada": "mezclar", "Reimpresión": "cargar"}.get(g["tipo"], "generar")], "icono", e.ACENTO_T).pack(side="left", padx=(0, px(8)))
        etiqueta(fila, recortar(g["nombre"], e.F["semi"], px(380)), "semi").pack(side="left")
        etiqueta(fila, g["tipo"], "chico", e.TEXTO_3).pack(side="left", padx=px(10))
        etiqueta(t, f"{g['boletas']:,} boletas · {g['hojas']:,} hojas · {g['hecha']}", "chico", e.TEXTO_2).pack(anchor="w", pady=(px(3), 0))
        if g.get("revision"):
            etiqueta(t, f"Revisada: {g['revision']}", "chico", e.OK).pack(anchor="w", pady=(px(2), 0))
        ruta = etiqueta(t, "", "chico", e.TEXTO_3 if existe else e.AVISO, anchor="w", width=1)
        ruta.pack(fill="x", pady=(px(2), 0))
        antes = "" if existe else "Ya no está en "
        ruta.bind("<Configure>", lambda ev: ruta.configure(text=antes + self._ruta_corta(g["carpeta"], ev.width - e.F["chico"].measure(antes))))

    @staticmethod
    def _ruta_corta(ruta, ancho):
        """Se recorta por el principio: lo que importa es la última carpeta."""
        if e.F["chico"].measure(ruta) <= ancho:
            return ruta
        while ruta and e.F["chico"].measure("…" + ruta) > ancho:
            ruta = ruta[1:]
        return "…" + ruta

    def _buscar_movidas(self):
        """En segundo plano busca las carpetas que se renombraron o se movieron cerca, y corrige su ruta."""
        gens = self.app.ajustes.get("generaciones", [])
        if self._buscando or all(Path(g["carpeta"]).is_dir() for g in gens):
            return
        self._buscando, copia, res = True, [dict(g) for g in gens], {}

        def buscar():
            res.update(trabajos.buscar_movidas(copia, {g["carpeta"] for g in copia}))
        hilo = threading.Thread(target=buscar, daemon=True)
        hilo.start()

        def listo():
            if hilo.is_alive():
                return e.luego(self, 150, listo)
            self._buscando = False
            cambio = bool(res)
            for i, d in res.items():
                g = next((g for g in gens if g["carpeta"] == copia[i]["carpeta"] and g["hecha"] == copia[i]["hecha"]), None)
                if g:
                    trabajos.reubicar(g, d)
            if cambio:
                self.app.guardar()
            self.pintar()
        e.luego(self, 150, listo)

    def _elegir_movida(self, g):
        nueva = filedialog.askdirectory(parent=self, title=f"¿Dónde quedó la carpeta {g['nombre']}?", initialdir=self.app.carpeta("guardar"))
        if not nueva:
            return
        nombre = trabajos.huella(g)[0]
        if not (Path(nueva) / nombre).is_file():
            return self.app.avisar("Esa no es la carpeta", "error", detalle=f"Ahí no está el archivo «{nombre}»")
        trabajos.reubicar(g, Path(nueva))
        self.app.guardar()
        self.pintar()

    def _quitar(self, *cuales):
        antes, fuera = self.app.ajustes["generaciones"], {id(g) for g in cuales}

        def poner(lista):
            self.app.ajustes["generaciones"] = lista
            self.app.guardar()
            self.pintar()
        poner([g for g in antes if id(g) not in fuera])
        self.app.avisar("Se quitó de la lista" if len(cuales) == 1 else f"Se quitaron {len(cuales)} de la lista", detalle="Aquí solo se anotan: los archivos no se borran",
                        acciones=[("Deshacer", lambda: poner(antes))])


# --- herramientas ----------------------------------------------------------------------------------------------
class Buscar(Pagina):
    def __init__(self, master, app):
        super().__init__(master, app, "Buscar número", "En qué boleta, hoja y cuadro quedó un número. Se busca solo al terminar de escribirlo.")
        self.origen = ElegirGeneracion(self.p, app, lambda *_: self._buscar(self.num.valor))
        self.origen.pack(fill="x", pady=(0, px(12)))
        t, c, _ = tarjeta(self.p, "Número", "buscar")
        t.pack(fill="x")
        self.num = Campo(c, "", "Por ejemplo: 04512", self._buscar, self._buscar, ancho=16)
        self.num.pack(anchor="w")
        self.res = e.Estado(c)
        self.res.pack(fill="x", pady=(px(12), 0))
        self.cuadros = tk.Canvas(c, bg=e.fondo_de(c), highlightthickness=0, bd=0, height=1)
        self.cuadros.pack(fill="x", pady=(px(12), 0))
        self.origen.usar_abierta()

    def al_mostrar(self):
        if not self.origen.boletas:
            self.origen.usar_abierta()

    def _buscar(self, n):
        n, bs = n.strip(), self.origen.boletas
        self.cuadros.delete("all")
        self.cuadros.configure(height=1)
        if not bs:
            return self.res.mostrar("info", "Primero elija la generación")
        largo = len(bs[0]["grupos"][0][0])
        if not n.isdigit() or len(n) > largo:
            return self.res.mostrar("error" if n else "info", f"Escriba solo números, hasta {largo} dígitos" if n else "")
        if len(n) < largo and self.focus_get() is self.num.ent:
            return self.res.mostrar("info", f"Faltan {largo - len(n)} dígitos (o Enter para completar con ceros)")
        n = n.zfill(largo)
        r = buscar_numero(bs, n, self.origen.config.get("boletas_por_hoja", 4))
        if not r:
            return self.res.mostrar("error", f"El {n} no está en ninguna boleta")
        self.res.mostrar("ok", f"El {n} está en la hoja {r[1]:,}, boleta {r[0]:,}, cuadro {r[2]}")
        x, y, w = 0, 0, px(92)
        for i, g in enumerate(bs[r[0] - 1]["grupos"]):  # la boleta completa, para compararla con la de papel
            alto = px(20) * len(g) + px(16)
            e.marco(self.cuadros, x, y, x + w, y + alto, px(7), e.ELEVADO, e.ACENTO_T if i == r[2] - 1 else e.BORDE_CAMPO, tag=f"g{i}")
            for j, v in enumerate(g):
                self.cuadros.create_text(x + w / 2, y + px(18) + j * px(20), text=v, font=e.F["seccion" if v == n else "mono"], fill=e.ACENTO_T if v == n else e.TEXTO)
            x += w + px(10)
        self.cuadros.configure(height=alto + 2)


class Verificar(Pagina):
    def __init__(self, master, app):
        super().__init__(master, app, "Verificar código", "Revise que el código impreso en una boleta sea de la fecha de su sorteo. Sirve para reconocer boletas falsas.")
        t, c, _ = tarjeta(self.p, "Datos de la boleta", "verificar")
        t.pack(fill="x")
        c.columnconfigure((0, 1), weight=1, uniform="v")
        f = renglon(c, "Código", lambda m: Campo(m, "", "Los 17 dígitos", lambda _: self._revisar()))
        f.grid(row=0, column=0, sticky="we", padx=(0, px(8)))
        self.cod = f.pieza
        f = renglon(c, "Fecha del sorteo", lambda m: Campo(m, "", "dd/mm/aaaa", lambda _: self._revisar(), icono="fecha"))
        f.grid(row=0, column=1, sticky="we", padx=(px(8), 0))
        self.fecha = f.pieza
        self.res = e.Estado(c)
        self.res.grid(row=1, column=0, columnspan=2, sticky="we", pady=(px(14), 0))
        self.res.mostrar("info", "Escriba el código y la fecha")

    def _revisar(self):
        cod = self.cod.valor.replace(" ", "")
        if len(cod) != 17 or not cod.isdigit():
            return self.res.mostrar("info", f"Van {len(cod)} de 17 dígitos" if cod.isdigit() or not cod else "El código lleva solo números")
        try:
            f = fechas.leer(self.fecha.valor)
        except ValueError:
            return self.res.mostrar("info", "Escriba la fecha del sorteo")
        if validar_codigo(cod, f):
            self.res.mostrar("ok", f"Código bueno: es del {fechas.larga(f)}")
        else:
            self.res.mostrar("error", f"Ese código no es del {fechas.larga(f)}")


class Repetidos(Pagina):
    def __init__(self, master, app):
        super().__init__(master, app, "Revisar repetidos", "Confirma que ningún número esté en más de una boleta. Se revisa solo al elegir la generación.")
        self.origen = ElegirGeneracion(self.p, app, lambda *_: self._revisar())
        self.origen.pack(fill="x", pady=(0, px(12)))
        t, c, _ = tarjeta(self.p, "Resultado", "repetidos")
        t.pack(fill="x")
        cifras = bloque(c)
        cifras.pack(fill="x")
        cifras.columnconfigure((0, 1, 2), weight=1, uniform="c")
        self.cifras = []
        for i, texto in enumerate(("Boletas", "Números", "Repetidos")):
            f = bloque(cifras)
            f.grid(row=0, column=i, sticky="w")
            etiqueta(f, texto, "chico", e.TEXTO_2).pack(anchor="w")
            self.cifras.append(etiqueta(f, "—", "cifra"))
            self.cifras[-1].pack(anchor="w")
        self.res = e.Estado(c)
        self.res.pack(fill="x", pady=(px(12), 0))
        self.res.mostrar("info", "Elija una generación")
        self.txt = parrafo(c, "", "mono", e.TEXTO)
        self.txt.pack(fill="x", pady=(px(10), 0))
        self.origen.usar_abierta()

    def al_mostrar(self):
        if not self.origen.boletas:
            self.origen.usar_abierta()

    def _revisar(self):
        total, rep = repetidos(self.origen.boletas)
        for lb, v in zip(self.cifras, (len(self.origen.boletas), total, len(rep))):
            lb.configure(text=f"{v:,}")
        self.cifras[2].configure(fg=e.ERROR if rep else e.OK)
        self.res.mostrar("error" if rep else "ok", f"Hay {len(rep):,} números en más de una boleta" if rep else "Ningún número se repite")
        lineas = [f"{n}:  " + ",  ".join(f"boleta {b:,} cuadro {g}" for b, g in donde) for n, donde in sorted(rep.items())]
        self.txt.configure(text="\n".join(lineas[:200]) + (f"\n… y {len(lineas) - 200:,} más" if len(lineas) > 200 else ""))


class CodigoQR(Pagina):
    def __init__(self, master, app):
        super().__init__(master, app, "Código QR", "Un QR lleva el enlace adentro, así que no caduca: funciona mientras el enlace exista.")
        t, c, _ = tarjeta(self.p, "Enlace", "enlace", "Página, WhatsApp, Facebook o lo que quiera que se abra al escanearlo")
        t.pack(fill="x")
        self.link = Campo(c, next(iter(app.recientes("enlace")), ""), "https://", lambda _: self._pintar(), recientes=lambda: app.recientes("enlace"), olvidar=lambda v: app.olvidar("enlace", v))
        self.link.pack(fill="x")
        fila = bloque(c)
        fila.pack(fill="x", pady=(px(16), 0))
        self.foto = etiqueta(fila)
        self.foto.pack(side="left", padx=(0, px(22)))
        lado = bloque(fila)
        lado.pack(side="left", fill="both", expand=True)
        self.res = e.Estado(lado)
        self.res.pack(fill="x")
        self.b1 = Boton(lado, "Ponerlo en la boleta de Generar", "imagen", self._poner, "primario", "Después se acomoda arrastrándolo")
        self.b1.pack(anchor="w", pady=(px(14), px(8)))
        self.b2 = Boton(lado, "Guardar como imagen", "exportar", self._guardar)
        self.b2.pack(anchor="w")
        self._pintar()

    def _pintar(self):
        link = self.link.valor.strip()
        for b in (self.b1, self.b2):
            b.poner(activo=bool(link))
        try:
            im = dibujo.qr_imagen(link or "https://ejemplo.mx").convert("RGB").resize((px(210), px(210)), Image.BOX)
        except ValueError:  # enlace demasiado largo para un QR
            return self.res.mostrar("error", "Ese enlace es demasiado largo para un QR")
        self._im = ImageTk.PhotoImage(im if link else Image.blend(im, Image.new("RGB", im.size, e.fondo_de(self.foto)), .85))
        self.foto.configure(image=self._im)
        self.res.mostrar("ok" if link else "info", "Escanéelo con el celular para probarlo" if link else "Escriba un enlace para ver su QR")

    def _poner(self):
        self.app.recordar("enlace", self.link.valor)
        p = self.app.ir("generar")
        if not p.d["fondo"]:
            return p.principal()  # avisa que falta elegir la imagen
        lay = p.acomodo()
        lay["qr"]["link"] = self.link.valor.strip()
        p.d["layout"] = lay
        p.editar()
        self.app.editor.elegir(("qr", None))

    def _guardar(self):
        ruta = filedialog.asksaveasfilename(parent=self, defaultextension=".png", initialfile="codigo_qr.png", initialdir=self.app.carpeta("imagen"), filetypes=[("Imagen PNG", "*.png")])
        if ruta:
            dibujo.qr_imagen(self.link.valor.strip(), px=20).save(ruta)
            self.app.recordar("enlace", self.link.valor)
            self.app.avisar("Imagen del QR guardada", detalle=ruta, acciones=[("Abrirla", lambda: os.startfile(ruta))])


# --- personalizar -----------------------------------------------------------------------------------------------------
class Personalizar(Pagina):
    def __init__(self, master, app):
        super().__init__(master, app, "Personalizar", "Los cambios se ven al momento y se guardan solos.")
        self._aspecto()
        self._costumbres()
        self._carpetas()
        self._clave()
        self._todo()
        etiqueta(self.p, f"Generador de boletas {e.VERSION} · koy, software de libertad", "chico", e.TEXTO_3).pack(anchor="w", pady=(px(6), 0))

    def _aspecto(self):
        a = self.app.ajustes
        t, c, _ = tarjeta(self.p, "Aspecto", "color")
        t.pack(fill="x", pady=(0, px(12)))
        fila = bloque(c)
        fila.pack(fill="x")
        renglon(fila, "Tema", lambda m: Segmentos(m, [("Claro", "Claro", "sol"), ("Oscuro", "Oscuro", "estrella")], e.TEMA, lambda v: self.app.rehacer(tema=v))).pack(side="left", anchor="n")
        actual = a.get("acento", "Azul")

        def colores(m):
            f = bloque(m)
            for nombre, color in e.ACENTOS.items():
                cv = tk.Canvas(f, width=px(34), height=px(34), bg=e.fondo_de(f), highlightthickness=0, bd=0, cursor="hand2")
                cv.pack(side="left", padx=(0, px(6)))
                e.marco(cv, 0, 0, px(34), px(34), px(17), e.fondo_de(f), color if nombre == actual else None, g=px(2))
                e.marco(cv, px(5), px(5), px(29), px(29), px(12), color, tag="bola")
                cv.tag_raise("bola")
                cv.bind("<ButtonRelease-1>", lambda ev, n=nombre: self.app.rehacer(acento=n))
                e.globo(cv, nombre)
            return f
        renglon(fila, "Color", colores).pack(side="left", anchor="n", padx=(px(28), 0))
        zoom = min(e.ZOOMS, key=lambda z: abs(z - (a.get("zoom") or 100)))
        renglon(c, "Tamaño de letras y botones", lambda m: Segmentos(m, [(z, f"{z} %") for z in e.ZOOMS], zoom, lambda v: self.app.rehacer(zoom=v)),
                "En una laptop chica conviene 90 %. En pantallas grandes, 110 % o más.", 14).pack(fill="x")

    def _costumbres(self):
        a = self.app.ajustes
        t, c, _ = tarjeta(self.p, "Al trabajar", "varita")
        t.pack(fill="x", pady=(0, px(12)))
        for i, (k, texto, ayuda, normal) in enumerate((("fecha_sola", "Poner la fecha sola", "Al elegir un estilo de lunes pone el próximo lunes, sin tener que picarle al botón.", False),
                                                       ("abrir_pdf", "Abrir el PDF al terminar", "En cuanto acaba de generar.", False),
                                                       ("presentacion", "Mostrar la presentación al abrir", "El logo animado con el botón Comenzar. Sin ella se entra directo.", True))):
            Interruptor(c, texto, a.get(k, normal), lambda v, k=k: (a.update({k: v}), self.app.guardar())).pack(anchor="w", pady=(px(12) if i else 0, 0))
            parrafo(c, ayuda).pack(fill="x", padx=(px(48), 0))

    def _carpetas(self):
        t, c, _ = tarjeta(self.p, "Carpetas", "carpeta", "El programa recuerda la última que usó. Aquí las puede cambiar.")
        t.pack(fill="x", pady=(0, px(12)))
        c.columnconfigure(1, weight=1)
        self.rutas = {}
        for i, (k, texto, ruta) in enumerate((("guardar", "Generaciones", lambda: self.app.carpeta("guardar")), ("fondos", "Imágenes de boleta", self.app.fondos),
                                              ("estilos", "Estilos", lambda: perfiles.CARPETA))):
            etiqueta(c, texto).grid(row=i, column=0, sticky="w", pady=px(5))
            lb = etiqueta(c, "", "chico", e.TEXTO_2, anchor="w", width=1)
            lb.grid(row=i, column=1, sticky="we", padx=px(16))
            lb.bind("<Configure>", lambda ev, lb=lb, ruta=ruta: lb.configure(text=Generaciones._ruta_corta(str(ruta()), ev.width)))
            Boton(c, "Abrir", None, lambda ruta=ruta: (Path(ruta()).mkdir(parents=True, exist_ok=True), os.startfile(ruta())), "sutil", alto=30).grid(row=i, column=2, padx=(0, px(4)), pady=px(3))
            if k != "estilos":
                Boton(c, "Cambiar", None, lambda k=k, ruta=ruta, lb=lb: self._otra_carpeta(k, ruta, lb), alto=30).grid(row=i, column=3, pady=px(3))

    def _otra_carpeta(self, k, ruta, lb):
        nueva = filedialog.askdirectory(parent=self, title="Elija la carpeta", initialdir=ruta(), mustexist=True)
        if nueva:
            self.app.poner_carpeta(k, Path(nueva))
            if k == "guardar":
                self.app.recordar("guardar", str(Path(nueva)))
                for d in self.app.formas.values():
                    d["a_mano"] = False
            lb.configure(text=Generaciones._ruta_corta(str(ruta()), lb.winfo_width()))

    def _clave(self):
        t, c, _ = tarjeta(self.p, "Contraseña", "candado", "Si pone una, el programa la pide cada vez que se abre.")
        t.pack(fill="x", pady=(0, px(12)))
        fila = bloque(c)
        fila.pack(fill="x")
        hay = bool(self.app.ajustes.get("clave"))
        est = e.Estado(fila)
        est.mostrar("ok" if hay else "info", "El programa pide contraseña al abrir" if hay else "Sin contraseña")
        if hay:
            Boton(fila, "Quitar", None, lambda: self._pedir_clave(True), "peligro").pack(side="right", padx=(px(8), 0))
        Boton(fila, "Cambiar" if hay else "Poner contraseña", "candado", lambda: self._pedir_clave(False)).pack(side="right")
        est.pack(side="left", fill="x", expand=True)
        self._tarjeta_clave = t

    def _pedir_clave(self, quitar):
        a = self.app.ajustes
        d = e.Dialogo(self, "Quitar contraseña" if quitar else "Contraseña del programa", None if quitar else "Anótela en un lugar seguro: si la olvida no se puede recuperar.", 420)
        campos = ([("actual", "Contraseña actual")] if a.get("clave") else []) + ([] if quitar else [("nueva", "Contraseña nueva"), ("otra", "Escríbala otra vez")])
        c = {}
        for i, (k, texto) in enumerate(campos):
            f = renglon(d.cuerpo, texto, lambda m: Campo(m, "", secreto=True), arriba=10 if i else 0)
            f.pack(fill="x")
            c[k] = f.pieza
        malo = e.Estado(d.cuerpo)
        malo.pack(fill="x", pady=(px(10), 0))

        def listo(ev=None):
            if "actual" in c and not perfiles.clave_correcta(c["actual"].valor, a["clave"]):
                return malo.mostrar("error", "La contraseña actual no es esa")
            if quitar:
                a.pop("clave", None)
            elif not c["nueva"].valor:
                return malo.mostrar("error", "Escriba la contraseña nueva")
            elif c["nueva"].valor != c["otra"].valor:
                return malo.mostrar("error", "Las dos no son iguales")
            else:
                a["clave"] = perfiles.hash_clave(c["nueva"].valor)
            self.app.guardar()
            d.cerrar()
            self.app.rehacer()
            self.app.avisar("Contraseña quitada" if quitar else "Contraseña guardada")
        for x in c.values():
            x.ent.bind("<Return>", listo)
        d.boton("Quitar" if quitar else "Guardar", listo, "peligro" if quitar else "primario")
        d.boton("Cancelar", d.cerrar)
        next(iter(c.values())).ent.focus_set()

    # llevar todo
    def _todo(self):
        t, c, _ = tarjeta(self.p, "Llevar todo a otra computadora", "exportar", "Junta en una sola carpeta los estilos con sus carpetas, los fondos, los acomodos, la papelera, las ubicaciones, "
                          "lo que ha escrito, la contraseña y todos estos ajustes. En la otra computadora se importa y queda igual.")
        t.pack(fill="x", pady=(0, px(12)))
        fila = bloque(c)
        fila.pack(fill="x")
        Boton(fila, "Exportar todo", "exportar", self._exportar, "primario").pack(side="left")
        Boton(fila, "Importar todo", "importar", self._importar).pack(side="left", padx=px(8))
        self.en_zip = Interruptor(fila, "En un solo archivo .zip", self.app.ajustes.get("en_zip", False), lambda v: self.app.ajustes.update(en_zip=v))
        self.en_zip.pack(side="left", padx=px(10))
        fila = bloque(c)
        fila.pack(fill="x", pady=(px(14), 0))
        etiqueta(fila, "Solo los estilos:", "chico", e.TEXTO_2).pack(side="left")
        Boton(fila, "Exportar", None, self._exportar_estilos, "sutil", alto=28, letra="chico").pack(side="left", padx=px(4))
        Boton(fila, "Importar", None, self._importar_estilos, "sutil", alto=28, letra="chico").pack(side="left")

    def _con_espera(self, texto, hacer, listo):
        """Copiar fondos puede tardar: se hace aparte para que la ventana no se trabe."""
        d, res = e.Dialogo(self, texto, "Puede tardar un poco si hay muchas imágenes.", 380), {}

        def correr():
            try:
                res["bien"] = hacer()
            except (KeyError, zipfile.BadZipFile):
                res["mal"] = "Ese archivo está dañado o no es una copia del programa"
            except (ValueError, OSError) as ex:
                res["mal"] = perfiles.en_espanol(ex)
        hilo = threading.Thread(target=correr, daemon=True)
        hilo.start()

        def ver():
            if hilo.is_alive():
                return e.luego(self, 100, ver)
            d.cerrar()
            if "mal" in res:
                return self.app.avisar("No se pudo", "error", detalle=res["mal"])
            listo(res["bien"])
        e.luego(self, 100, ver)

    def _exportar(self):
        donde = filedialog.askdirectory(parent=self, title="¿Dónde se guarda la copia?", initialdir=self.app.carpeta("copia"), mustexist=True)
        if not donde:
            return
        self.app.poner_carpeta("copia", donde)
        self._con_espera("Exportando todo", lambda: perfiles.exportar_todo(donde, self.app.ajustes, self.app.fondos(), self.en_zip.valor),
                         lambda r: self.app.avisar("Copia completa guardada", detalle=str(r), acciones=[("Abrir carpeta", lambda: os.startfile(r.parent))], segundos=15))

    def _importar(self):
        def desde(ruta):
            if ruta:
                self._con_espera("Importando todo", lambda: perfiles.importar_todo(ruta, self.app.ajustes), self._importado)

        d = e.Dialogo(self, "Importar todo", "Elija la carpeta «Generador de boletas - mis datos» o su archivo .zip. Lo que hay ahora se guarda antes en la carpeta «respaldos», por si quiere regresar.", 480)
        donde = self.app.carpeta("copia")
        d.boton("Elegir carpeta", lambda: (d.cerrar(), desde(filedialog.askdirectory(parent=self, title="Carpeta con la copia", initialdir=donde, mustexist=True))), "primario", "carpeta")
        d.boton("Elegir .zip", lambda: (d.cerrar(), desde(filedialog.askopenfilename(parent=self, title="Copia en .zip", initialdir=donde, filetypes=[("Copia completa", "*.zip")]))))

    def _importado(self, r):
        self.app.ajustes, n, respaldo = r
        for k in ("recientes", "carpetas"):
            self.app.ajustes.setdefault(k, {})
        self.app.formas.clear()
        self.app.rehacer()
        self.app.avisar(f"Se importó todo: {n} estilos", detalle=f"Lo de antes está en {respaldo}", segundos=15)

    def _exportar_estilos(self):
        if not perfiles.listar():
            return self.app.avisar("Todavía no hay estilos", "info")
        ruta = filedialog.asksaveasfilename(parent=self, defaultextension=".zip", initialfile=f"estilos {date.today():%d-%m-%Y}.zip", initialdir=self.app.carpeta("copia"), filetypes=[("Copia de estilos", "*.zip")])
        if ruta:
            self._con_espera("Exportando estilos", lambda: perfiles.exportar(ruta), lambda n: self.app.avisar(f"{n} estilos guardados", detalle=ruta))

    def _importar_estilos(self):
        ruta = filedialog.askopenfilename(parent=self, initialdir=self.app.carpeta("copia"), filetypes=[("Copia de estilos", "*.zip")])
        if ruta:
            self._con_espera("Importando estilos", lambda: perfiles.importar(ruta),
                             lambda nombres: self.app.avisar(f"Se importaron {len(nombres)} estilos", detalle="Los que tenían el mismo nombre quedaron en la papelera"))


PAGINAS = {"generaciones": Generaciones, "buscar": Buscar, "verificar": Verificar, "repetidos": Repetidos, "qr": CodigoQR, "personalizar": Personalizar}
