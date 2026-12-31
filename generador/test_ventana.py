"""Pruebas de la ventana con clics y teclas. Usa carpetas temporales y datos inventados, y la ventana no se ve en pantalla.
Ejecutar: python test_ventana.py [nombre de una prueba]"""
import ctypes
import json
import sys
import tempfile
import time
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

import app
import estilo as e
import fechas
import pagina
import paginas
import perfiles
import trabajos
from impresion import completar

ELEGIDO = {}  # lo que "contestan" las ventanas de Windows para elegir archivos
for modulo in (pagina, paginas):
    modulo.filedialog = SimpleNamespace(**{f: lambda f=f, **kw: ELEGIDO.pop(f) for f in ("askopenfilename", "askopenfilenames", "askdirectory", "asksaveasfilename")})
tk.Misc.focus_force = tk.Misc.focus_set  # no le quita el teclado a quien esté usando la computadora
e.Flotante._sin_foco = lambda self: None
ABIERTOS = []
app.os.startfile = pagina.os.startfile = paginas.os.startfile = lambda r: ABIERTOS.append(Path(r))


def _invisible(win):
    win.attributes("-alpha", 0)
    win.update_idletasks()
    h, u = int(win.wm_frame(), 16), ctypes.windll.user32
    u.SetWindowLongW(h, -20, u.GetWindowLongW(h, -20) | 0x80000 | 0x20 | 0x08000000)


_mostrar = e.Flotante.mostrar
e.Flotante.mostrar = lambda self, *a, **k: (_invisible(self), _mostrar(self, *a, **k), _invisible(self))


class Prueba(app.App):
    def _mostrar(self, completa):
        _invisible(self)
        super()._mostrar(completa)
        _invisible(self)

    def _falla(self, tipo, valor, traza):  # cualquier error dentro de un clic tira la prueba
        self.fallas = getattr(self, "fallas", []) + [valor]
        sys.__excepthook__(tipo, valor, traza)


def plantilla(ruta, color="#0A2A8C", W=600, H=840):
    """Una boleta inventada: 4 recuadros blancos y un renglón para el teléfono, como las de verdad."""
    im = Image.new("RGB", (W, H), color)
    d = ImageDraw.Draw(im)
    for x0, y0, x1, y1 in ((.06, .16, .35, .43), (.65, .16, .94, .43), (.06, .65, .35, .95), (.65, .65, .94, .95), (.38, .08, .62, .115)):
        d.rounded_rectangle((x0 * W, y0 * H, x1 * W, y1 * H), 14, "white")
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    im.save(ruta)
    return str(ruta)


def abrir(base=None, **ajustes):
    base = Path(base or tempfile.mkdtemp())
    perfiles.usar_base(base)
    for guardado in (e.F, pagina.Miniatura.fotos):  # letras e imágenes de la ventana de la prueba anterior
        guardado.clear()
    e.Aviso.actual = None
    if not (base / "ajustes.json").exists():
        for i, dia in enumerate(("LUNES", "MARTES", "VIERNES")):
            perfiles.guardar(dia, {"digitos": "4", "numeros": "8", "grupos": "4", "por_hoja": "8", "secuencia": True, "modo": "Primer número", "telefono": f"871000000{i}"},
                             plantilla(base / "fondos" / "semana" / f"{dia}.png", ("#0A2A8C", "#8C0A3A", "#0A6C2A")[i]), completar({"campos": {"telefono": [50, 11], "fecha": None, "codigo": None}}))
        (base / "salida").mkdir()
        a = {"presentacion": False, "tema": "Oscuro", "zoom": 100, "carpetas": {"guardar": str(base / "salida")}, "ventana": {"x": 40, "y": 20, "w": 1300, "h": 820, "completa": False}, **ajustes}
        (base / "ajustes.json").write_text(json.dumps(a), encoding="utf-8")
    v = Prueba()
    v.base = base
    esperar(v)
    return v


def esperar(v, hasta=None, tope=20):
    """Deja correr la ventana hasta que se cumpla algo (o un momento)."""
    t = time.monotonic()
    while time.monotonic() - t < (tope if hasta else .12) or v._luego:
        v.update()
        if hasta and hasta():
            return
        time.sleep(.003)
    assert not hasta, "se tardó demasiado"


def clic(w, x=None, y=None, boton=1):
    """Un clic de verdad en un punto del control (al centro si no se dice)."""
    w.update_idletasks()
    x, y = w.winfo_width() // 2 if x is None else x, w.winfo_height() // 2 if y is None else y
    w.event_generate("<Enter>", x=x, y=y)
    w.event_generate("<Motion>", x=x, y=y)
    w.event_generate(f"<ButtonPress-{boton}>", x=x, y=y)
    w.event_generate(f"<ButtonRelease-{boton}>", x=x, y=y)
    w.winfo_exists() and w.update()


def tecla(w, t):
    w.focus_set()
    w.update()
    w.event_generate(t)
    w.update()


def escribir(campo, texto):
    campo.ent.focus_set()
    campo.update()
    campo.ent.delete(0, "end")
    campo.ent.insert(0, texto)
    campo.ent.event_generate("<Return>")
    campo.update()


def todos(w, clase):
    return [x for h in w.winfo_children() for x in ([h] if isinstance(h, clase) else []) + todos(h, clase)]


def boton(w, texto):
    """El botón que dice eso (o empieza así) dentro de w."""
    w.update()
    return next(b for b in todos(w, e.Boton) if b.texto.startswith(texto) and b.winfo_ismapped())


def rueda(w, delta=-120):
    """La rueda sobre un control: se manda al control y a la regla general, como hace Windows."""
    w.event_generate("<MouseWheel>", delta=delta, x=5, y=5)
    e._rueda(SimpleNamespace(widget=SimpleNamespace(winfo_containing=lambda x, y: w), x_root=0, y_root=0, delta=delta))
    w.update()


def aviso(v):
    a = e.Aviso.actual
    return " ".join(x["text"] for x in todos(a, tk.Label)) if a is not None and a.winfo_exists() else ""


def cerrar(v):
    assert not getattr(v, "fallas", None), v.fallas
    v.destroy()


# ------------------------------------------------------------------------------------------------------------------
def test_generar_completo():
    v = abrir()
    p, salida = v.paginas["generar"], v.base / "salida"
    # sin plantilla no sale ninguna ventana de error: lo dice ahí mismo
    assert not p.d["fondo"]
    clic(p.boton)
    assert "Primero elija" in p.estado.txt["text"] and p.estado.winfo_ismapped() and not e.Dialogo.abiertos and not v.cola.lista
    clic(p.galeria.tiles["LUNES"])
    assert p.d["estilo"] == "LUNES" and p.d["telefono"] == "8710000000" and not p.estado.winfo_ismapped() and p.galeria.tiles["LUNES"].elegida
    # el botón para actualizar la fecha al próximo lunes
    lunes = fechas.proximo(0)
    assert p.fecha.boton.winfo_ismapped() and p.fecha.boton.texto == f"Actualizar a {fechas.corta(lunes)}"
    clic(p.fecha.boton)
    assert p.d["fecha"] == f"{lunes:%d/%m/%Y}" and not p.fecha.boton.winfo_ismapped()
    # dos copias mezcladas con el botón +
    mas = [w for w in p.copias.winfo_children() if isinstance(w, tk.Label)][-1]
    clic(mas)
    clic(mas)
    assert p.d["copias"] == 2 and "3 impresiones" in p.resumen["text"]
    escribir(todos(p.lista_copias, e.Campo)[1], "Juan")
    vistos = []
    clic(p.boton)
    assert v.barra.winfo_ismapped()
    esperar(v, lambda: (vistos.append(v.b_pct["text"]), not v.cola.lista)[1])
    assert len(set(vistos)) > 1 and all(x.endswith("%") for x in vistos), set(vistos)
    esperar(v)
    dia = f"{lunes:%d-%m-%Y}"
    assert sorted(d.name for d in salida.iterdir()) == [dia]
    assert sorted(d.name for d in (salida / dia).iterdir() if d.is_dir()) == sorted([f"{dia} WEB", f"mezclada 1 ({dia})", f"mezclada 2 Juan ({dia})"])
    assert "Listas 3 impresiones" in aviso(v) and not v.barra.winfo_ismapped()
    gens = v.ajustes["generaciones"]
    assert [g["tipo"] for g in gens] == ["Mezclada", "Mezclada", "Generación"] and all(g["estilo"] == "LUNES" and Path(g["pdf"]).is_file() for g in gens)
    # otra igual: avisa antes que ya hay una de ese día y no la pisa
    assert "ya hay una" in p.ruta["text"]
    p.copias.poner(0)
    p._otras_copias(0)
    clic(p.boton)
    esperar(v, lambda: not v.cola.lista)
    esperar(v)
    assert (salida / f"{dia} (2)").is_dir() and f"Listo: {dia}" in aviso(v)
    clic(boton(e.Aviso.actual, "Abrir PDF"))
    assert ABIERTOS.pop() == salida / f"{dia} (2)" / f"impresion {dia}.pdf"
    # al volver a abrir el programa se acuerda de todo
    cerrar_bien = v.base
    v._salir()
    v = abrir(cerrar_bien)
    d = v.paginas["generar"].d
    assert d["estilo"] == "LUNES" and d["fecha"] == f"{lunes:%d/%m/%Y}" and d["guardar"] == str(salida) and "8710000000" in v.recientes("telefono") and v.recientes("copia") == ["Juan"]
    cerrar(v)


def test_la_rueda_no_cambia_nada():
    v = abrir()
    p = v.paginas["generar"]
    clic(p.galeria.tiles["LUNES"])
    p._ver_numeros()
    v.geometry("1300x600")
    esperar(v)
    antes = json.dumps(p.d, default=str)
    for w in (*p.piezas.values(), p.copias, p.destino, p.fecha.tira, *p.campos.values()):
        for x in (w, *todos(w, tk.Widget)):
            rueda(x, -120)
            rueda(x, 120)
    assert json.dumps(p.d, default=str) == antes
    p.zona.cv.yview_moveto(0)
    rueda(p.piezas["por_hoja"].ent, -120)
    assert p.zona.cv.yview()[0] > 0 and p.d["por_hoja"] == 8  # bajó la página y el número sigue igual
    y = p.zona.cv.yview()[0]
    rueda(p.piezas["por_hoja"].ent, -30)  # panel táctil de laptop: manda pasos chiquitos
    assert p.zona.cv.yview()[0] > y
    p.editar()
    esperar(v)
    ed = v.editor
    ed.elegir(("caja", 0))
    esperar(v)
    antes = json.dumps(ed.lay)
    for x in todos(ed.der, tk.Widget):
        rueda(x)
    ed.cambiar_vista("hoja")
    esperar(v)
    for x in todos(ed.der, tk.Widget):
        rueda(x)
    assert json.dumps(ed.lay) == antes and ed.por_hoja == 8
    cerrar(v)


def test_numeros_siempre_validos():
    v = abrir()
    p = v.paginas["generar"]
    p._ver_numeros()
    esperar(v)
    for grupos in (1, 2, 4):
        for sec in (True, False):
            p._otro_numero(grupos=grupos, secuencia=sec)
            for escrito in ("1", "7", "13", "25", "99", "0", "abc", ""):
                escribir(p.piezas["numeros"], escrito)
                trabajos.motor_de(p.d)  # lanza ValueError si no se pueden repartir
                assert p.d["numeros"] == p.piezas["numeros"].valor
    c = p.piezas["numeros"]
    p._otro_numero(grupos=4, secuencia=True, numeros=8)
    c.mover(1)
    assert p.d["numeros"] == 12
    c.mover(-1)
    c.mover(-1)
    assert p.d["numeros"] == 4
    tecla(p.por_hoja.ent, "<Up>")
    assert p.d["por_hoja"] == 9
    cerrar(v)


def test_fecha():
    v = abrir()
    p, hoy = v.paginas["generar"], date.today()
    escribir(p.fecha.campo, "mañana")
    assert p.d["fecha"] == f"{hoy + timedelta(1):%d/%m/%Y}" == p.fecha.campo.valor
    escribir(p.fecha.campo, "31/02/2027")
    assert p.fecha.campo.malo and "no existe" in p.fecha.larga["text"]
    clic(p.galeria.tiles["MARTES"])
    clic(p.boton)
    assert not v.cola.lista  # con la fecha mal escrita no imprime
    clic(p.fecha.tira, 5, 20)  # hoy
    assert p.d["fecha"] == f"{hoy:%d/%m/%Y}" and not p.fecha.campo.malo
    clic(p.fecha.ver)
    cal = e.Flotante.abierta
    tecla(cal, "<Down>")
    tecla(cal, "<Return>")
    assert p.d["fecha"] == f"{hoy + timedelta(7):%d/%m/%Y}" and e.Flotante.abierta is None
    v.ajustes["fecha_sola"] = True
    clic(p.galeria.tiles["VIERNES"])
    assert p.d["fecha"] == f"{fechas.proximo(4):%d/%m/%Y}"
    cerrar(v)


def test_estilos_carpetas_papelera():
    v = abrir()
    p = v.paginas["generar"]
    g = p.galeria
    clic(p.galeria.tiles["LUNES"])
    clic(boton(g, "Nueva carpeta"))
    d = e.Dialogo.abiertos[-1]
    escribir(todos(d, e.Campo)[0], "imagenes")
    assert e.Dialogo.abiertos and "Elija otro" in todos(d, e.Estado)[0].txt["text"]
    escribir(todos(d, e.Campo)[0], "Centro")
    assert not e.Dialogo.abiertos and g.carpeta == "Centro" and not g.tiles
    g.abrir(None)
    # mover LUNES a la carpeta y cambiarle nombre y día
    g.cambiar("LUNES")
    d = e.Dialogo.abiertos[-1]
    esperar(v)
    clic(boton(d, "Centro"))
    escribir_sin_enter(d.nombre, "JUEVES grande")
    assert d.dia == 3  # tomó el día del nombre
    clic(boton(d, "Guardar"))
    assert perfiles.listar("Centro") == ["Centro/JUEVES grande"] and p.d["estilo"] == "Centro/JUEVES grande" and Path(p.d["fondo"]).is_file()
    g.abrir("Centro")
    assert list(g.tiles) == ["Centro/JUEVES grande"]
    # eliminar y deshacer
    g.eliminar("Centro/JUEVES grande")
    assert not perfiles.listar("Centro") and p.d["fondo"] == "" and "papelera" in aviso(v)
    clic(boton(e.Aviso.actual, "Deshacer"))
    assert perfiles.listar("Centro") == ["Centro/JUEVES grande"] == [p.d["estilo"]] and Path(p.d["fondo"]).is_file()
    # menú de los tres puntos con clic derecho
    esperar(v)
    clic(g.tiles["Centro/JUEVES grande"], boton=3)
    lista = e.Flotante.abierta
    assert [o[1] for o in lista.ops] == ["Editar acomodo", "Nombre, carpeta y día", "Duplicar", "Seleccionar varios", "Eliminar"]
    lista._tomar(2)
    assert perfiles.listar("Centro") == ["Centro/JUEVES grande", "Centro/JUEVES grande (2)"]
    # eliminar la carpeta completa, verla en la papelera y regresar uno
    b = next(b for b in todos(g.barra, e.Boton) if b.texto.startswith("Centro"))
    clic(b, boton=3)
    e.Flotante.abierta._tomar(1)
    assert perfiles.carpetas() == [] and len(perfiles.papelera()) == 2
    clic(boton(g, "Papelera"))
    esperar(v)
    clic(todos(g.zona, pagina.Miniatura)[0])
    assert len(perfiles.papelera()) == 1 and len(perfiles.listar("Centro")) == 1
    g.abrir("*")
    esperar(v)
    clic(next(m for m in todos(g.zona, pagina.Miniatura) if m.texto == "Vaciar papelera"))
    clic(boton(e.Dialogo.abiertos[-1], "Vaciar papelera"))
    assert perfiles.papelera() == [] and g.carpeta is None
    cerrar(v)


def test_agregar_varias_imagenes():
    v = abrir()
    p = v.paginas["generar"]
    g, fondos = p.galeria, v.base / "fondos"
    colores = {"Eco_01_Lunes_Azul": "#0A2A8C", "Eco_02_Martes_Rojo": "#8C1A0A", "Eco_03_Miercoles_Verde": "#0A6C2A", "Eco_04_Especial": "#5A0A8C"}
    for n, color in colores.items():
        plantilla(fondos / "eco" / f"{n}.png", color)
    # una de ellas ya se había acomodado: las demás tienen los recuadros en el mismo lugar y toman su acomodo
    lay = completar({"cajas": [[7, 14, 34, 45], [66, 14, 93, 45], [7, 63, 34, 97], [66, 63, 93, 97]], "campos": {"telefono": [51, 11], "fecha": None, "codigo": None},
                     "numeros": {"fuente": "Georgia", "tamano": 7.7, "color": "#8C1A0A", "negrita": True}})
    (fondos / "eco" / "Eco_02_Martes_Rojo.json").write_text(json.dumps(lay), encoding="utf-8")
    perfiles.crear_carpeta("Centro")
    g.abrir("Centro")
    esperar(v)
    assert not any(any(ch.isdigit() for ch in b.texto) for b in todos(g.barra, e.Boton))  # sin números en las carpetas
    clic(next(m for m in todos(g.zona, pagina.Miniatura) if m.texto == "Agregar"))
    d = e.Dialogo.abiertos[-1]
    esperar(v)
    assert not d.agregar.activo and d.destino == "Centro"
    clic(boton(d, "eco"))
    esperar(v)
    clic(boton(d, "Elegir todas"))
    assert len(d.marcadas) == 4 and d.agregar.texto == "Agregar 4 imágenes"
    clic(d.tiles[fondos / "eco" / "Eco_04_Especial.png"])
    clic(boton(d, "semana"))
    clic(boton(d, "eco"))  # al cambiar de carpeta no se pierde lo marcado
    esperar(v)
    assert len(d.marcadas) == 3 and [m.marcada for m in d.tiles.values()] == [True, True, True, False]
    clic(d.agregar)
    nombres = ["Centro/LUNES", "Centro/MARTES", "Centro/MIÉRCOLES"]
    assert not e.Dialogo.abiertos and perfiles.listar("Centro") == nombres == list(g.tiles) and p.d["estilo"] == nombres[0] and "3 estilos en «Centro»" in aviso(v)
    for n in nombres:
        s = perfiles.cargar(n)
        assert s["layout"]["cajas"] == lay["cajas"] and s["layout"]["numeros"]["fuente"] == "Georgia" and Path(s["fondo"]).parent == perfiles.IMAGENES / "Centro"
    tinta = [perfiles.cargar(n)["layout"]["numeros"]["color"] for n in nombres]
    assert tinta[1] == "#8C1A0A" and len(set(tinta)) == 3 and int(tinta[0][5:], 16) > int(tinta[0][1:3], 16)  # cada una con su color
    clic(boton(e.Aviso.actual, "Deshacer"))
    assert perfiles.listar("Centro") == [] and perfiles.papelera() == [] and p.d["estilo"] == "" and len(list((fondos / "eco").glob("*.png"))) == 4
    # desde la computadora, con una dañada y a otra carpeta
    mala = v.base / "mala.png"
    mala.write_bytes(b"no soy una imagen")
    g.abrir(None)
    clic(boton(p, "Agregar imágenes"))
    d = e.Dialogo.abiertos[-1]
    esperar(v)
    assert d.destino == ""
    todos(d.pie, e.Selector)[0]._elegir("Centro")
    ELEGIDO["askopenfilenames"] = (str(fondos / "eco" / "Eco_04_Especial.png"), str(mala))
    clic(boton(d, "Buscar en la computadora"))
    assert perfiles.listar("Centro") == ["Centro/Eco 04 Especial"] and "mala.png" in aviso(v) and v.carpeta("imagen") == fondos / "eco"
    # sin una hermana conocida busca los recuadros
    raro = plantilla(v.base / "otras" / "Raro.png", "#444400", 700, 840)
    p._agregar([Path(raro)], "", lambda i: None)()
    assert abs(perfiles.cargar("Raro")["layout"]["cajas"][0][0] - 6) < 2.5
    cerrar(v)


def test_varios_estilos_a_la_vez():
    v = abrir()
    p = v.paginas["generar"]
    g = p.galeria
    perfiles.crear_carpeta("Centro")
    clic(g.tiles["MARTES"])
    clic(boton(p, "Seleccionar varios"))
    esperar(v)
    assert not boton(g, "Eliminar").activo and p.d["estilo"] == "MARTES"
    clic(g.tiles["LUNES"])
    clic(g.tiles["MARTES"])
    clic(g.tiles["VIERNES"])
    clic(g.tiles["VIERNES"])
    assert g.varios == {"LUNES", "MARTES"} and p.d["estilo"] == "MARTES"
    esperar(v)
    clic(boton(g, "Mover a"))
    assert [o[1] for o in e.Flotante.abierta.ops] == ["Sin carpeta", "Centro", "Nueva carpeta"]
    e.Flotante.abierta._tomar(1)
    assert perfiles.listar("Centro") == ["Centro/LUNES", "Centro/MARTES"] and g.carpeta == "Centro" and p.d["estilo"] == "Centro/MARTES" and g.varios is None
    clic(boton(e.Aviso.actual, "Deshacer"))
    assert perfiles.listar("") == ["LUNES", "MARTES", "VIERNES"] and p.d["estilo"] == "MARTES"
    # moverlos a una carpeta nueva y eliminarlos juntos
    g.abrir(None)
    g.seleccionar()
    esperar(v)
    clic(boton(g, "Elegir todos"))
    esperar(v)
    clic(boton(g, "Mover a"))
    e.Flotante.abierta._tomar(2)
    esperar(v)
    d = e.Dialogo.abiertos[-1]
    assert str(v.tk.call("focus", "-lastfor", v)) == str(todos(d, e.Campo)[0].ent)  # se puede escribir luego luego
    escribir(todos(d, e.Campo)[0], "Norte")
    assert len(perfiles.listar("Norte")) == 3 and g.carpeta == "Norte"
    # el mismo acomodo para toda la carpeta, cada uno con su color
    s = perfiles.cargar("Norte/LUNES")
    s["layout"]["campos"]["telefono"], s["layout"]["numeros"]["color"] = [40, 12], "#112233"
    perfiles.guardar("Norte/LUNES", s["generar"], s["fondo"], s["layout"])
    g.copiar_acomodo("Norte/LUNES")
    m = perfiles.cargar("Norte/MARTES")
    assert m["layout"]["campos"]["telefono"] == [40, 12] and m["layout"]["numeros"]["color"] == "#000000" and m["generar"]["telefono"] == "8710000001"
    clic(boton(e.Aviso.actual, "Deshacer"))
    assert perfiles.cargar("Norte/MARTES")["layout"]["campos"]["telefono"] == [50, 11]
    esperar(v)
    g.tiles["Norte/VIERNES"].event_generate("<Control-ButtonRelease-1>", x=20, y=20)
    v.update()
    assert g.varios == {"Norte/VIERNES"}
    clic(g.tiles["Norte/MARTES"])
    esperar(v)
    clic(boton(g, "Eliminar"))
    assert perfiles.listar() == ["Norte/LUNES"] and len(perfiles.papelera()) == 2 and p.d["estilo"] == "" and "2 estilos están en la papelera" in aviso(v)
    # regresarlos juntos desde la papelera
    clic(boton(g, "Papelera"))
    esperar(v)
    clic(boton(p, "Seleccionar varios"))
    esperar(v)
    clic(boton(g, "Elegir todos"))
    esperar(v)
    clic(boton(g, "Regresar a su lugar"))
    assert perfiles.papelera() == [] and len(perfiles.listar("Norte")) == 3 and g.carpeta == "Norte"
    cerrar(v)


def escribir_sin_enter(campo, texto):
    campo.ent.delete(0, "end")
    campo.ent.insert(0, texto)
    campo.update()


def arrastrar(cv, x0, y0, x1, y1, pasos=6, estado=0):
    cv.event_generate("<Motion>", x=x0, y=y0)
    cv.event_generate("<ButtonPress-1>", x=x0, y=y0)
    for i in range(1, pasos + 1):
        cv.event_generate("<B1-Motion>", x=x0 + (x1 - x0) * i // pasos, y=y0 + (y1 - y0) * i // pasos, state=0x100 | estado)
        cv.update()
    cv.event_generate("<ButtonRelease-1>", x=x1, y=y1)
    cv.update()


def test_editor():
    v = abrir()
    p = v.paginas["generar"]
    clic(p.galeria.tiles["LUNES"])
    clic(boton(p, "Acomodar"))
    esperar(v)
    ed = v.editor
    inicial = json.dumps(ed.lay)
    punto = lambda x, y: (round(x * ed.W / 100 - ed.cv.canvasx(0)), round(y * ed.H / 100 - ed.cv.canvasy(0)))
    # arrastrar el cuadro 1 (sin imán) lo mueve justo lo que se movió el mouse
    r = ed.rect(("caja", 0))
    cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    ed.cv.event_generate("<ButtonPress-1>", x=punto(cx, cy)[0], y=punto(cx, cy)[1])
    ed.cv.event_generate("<ButtonRelease-1>", x=punto(cx, cy)[0], y=punto(cx, cy)[1])
    assert ed.sel == ("caja", 0) and json.dumps(ed.lay) == inicial and not ed._hechos  # un clic solo elige
    esperar(v)
    ed._iman = lambda r: (0, 0)
    arrastrar(ed.cv, *punto(cx, cy), punto(cx, cy)[0] + 40, punto(cx, cy)[1] + 25)
    n = ed.rect(("caja", 0))
    assert abs(n[0] - r[0] - 40 * 100 / ed.W) < .02 and abs(n[1] - r[1] - 25 * 100 / ed.H) < .02 and abs((n[2] - n[0]) - (r[2] - r[0])) < .02
    assert len(ed._hechos) == 1  # todo el arrastre se deshace de una vez
    tecla(ed.cv, "<Control-z>")
    assert json.dumps(ed.lay) == inicial and not ed._hechos
    tecla(ed.cv, "<Control-y>")
    assert abs(ed.rect(("caja", 0))[0] - n[0]) < .02
    del ed._iman
    # la esquina cambia el tamaño
    r = ed.rect(("caja", 0))
    x, y = punto(r[2], r[3])
    arrastrar(ed.cv, x, y, x + 30, y + 20)
    n = ed.rect(("caja", 0))
    assert n[2] > r[2] + 2 and n[3] > r[3] + 1 and n[:2] == r[:2]
    # flechas del teclado
    r = ed.rect(("caja", 0))
    tecla(ed.cv, "<Right>")
    tecla(ed.cv, "<Shift-Down>")
    n = ed.rect(("caja", 0))
    assert abs(n[0] - r[0] - .1) < .011 and abs(n[1] - r[1] - 1) < .011
    # acomodar solo: cada columna de números queda centrada en su recuadro blanco
    clic(boton(ed, "Acomodar solo"))
    for i, (x0, y0, x1, y1) in enumerate(((6, 16, 35, 43), (65, 16, 94, 43), (6, 65, 35, 95), (65, 65, 94, 95))):
        c = ed.rect(("caja", i))
        assert abs((c[0] + c[2]) / 2 - (x0 + x1) / 2) < .6 and abs((c[1] + c[3]) / 2 - (y0 + y1) / 2) < .6, (i, c)
    t = ed.rect(("campo", "telefono"))
    assert abs((t[0] + t[2]) / 2 - 50) < .6 and abs((t[1] + t[3]) / 2 - 9.75) < .8, t
    # imán: al soltar cerca del centro del recuadro se pega a él
    ed._en(("campo", "telefono"), t[0] + 3, t[1] + .8)
    ed.elegir(None)
    ed.pintar()
    r = ed.rect(("campo", "telefono"))
    x, y = punto((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    arrastrar(ed.cv, x, y, x - round(2.6 * ed.W / 100), y - round(.6 * ed.H / 100))
    r = ed.rect(("campo", "telefono"))
    assert abs((r[0] + r[2]) / 2 - 50) < .3 and abs((r[1] + r[3]) / 2 - 9.75) < .8, r
    # texto nuevo
    clic(boton(ed, "Agregar texto"))
    escribir_sin_enter(ed._controles["texto"], "Suerte ★")
    assert ed.lay["libres"][0]["texto"] == "Suerte ★" and ed.nombre(ed.sel) == "Suerte ★"
    ed._controles["fuente"]._elegir("Georgia")
    ed._controles["negrita"].cambiar()
    ed._controles["color"]._elegir("#AA0000")
    ed._controles["tamano_d"]._a(6.5)
    assert {k: ed.lay["libres"][0][k] for k in ("fuente", "color", "tamano")} == {"fuente": "Georgia", "color": "#AA0000", "tamano": 6.5} and ed._controles["tamano_n"].valor == 6.5
    assert ed.lay["estilos"].get("telefono", {}).get("fuente") != "Georgia" and v.recientes("fuente")[0] == "Georgia"
    clic(boton(ed, "Usar esta letra"))
    assert ed._letra(("campo", "telefono"))["fuente"] == "Georgia" and ed.lay["numeros"]["fuente"] == "Arial"
    tecla(ed.cv, "<Control-d>")
    assert len(ed.lay["libres"]) == 2
    tecla(ed.cv, "<Delete>")
    assert len(ed.lay["libres"]) == 1 and ed.sel is None
    # gotero: copia el color de la plantilla
    ed.elegir(("caja", 0))
    esperar(v)
    clic(boton(ed, "Tomar de la imagen"))
    x, y = punto(50, 55)
    ed.cv.event_generate("<Motion>", x=x, y=y)
    ed.cv.event_generate("<ButtonPress-1>", x=x, y=y)
    ed.cv.event_generate("<ButtonRelease-1>", x=x, y=y)
    assert ed.lay["numeros"]["color"] == "#0A2A8C" and ed.sel == ("caja", 0)
    # QR
    ed.lista._sobre = -1
    ed.ver_u_ocultar(("qr", None))
    escribir_sin_enter(ed._controles["link"], "https://wa.me/528710000000")
    assert ed.visible(("qr", None))
    ed.ver_u_ocultar(("qr", None))
    ed.ver_u_ocultar(("qr", None))
    assert ed.lay["qr"]["link"] == "https://wa.me/528710000000"  # el ojo lo quita y lo regresa
    # cambiar el teléfono desde aquí
    ed.elegir(("campo", "telefono"))
    escribir_sin_enter(ed._controles["valor"], "555")
    # zoom
    W = ed.W
    ed._rueda_zoom(SimpleNamespace(delta=120, x=300, y=300))
    assert ed.W > W
    tecla(ed.cv, "<Control-Key-0>")
    assert ed.W == W
    # guardar: queda en la página y en el estilo, y se puede deshacer
    antes = perfiles.cargar("LUNES")
    tecla(ed.cv, "<Control-s>")
    assert v.editor is None and p.d["telefono"] == "555" == p.campos["telefono"].valor
    nuevo = perfiles.cargar("LUNES")
    assert nuevo["layout"]["libres"][0]["texto"] == "Suerte ★" and nuevo["generar"]["telefono"] == "555" and "Cambios guardados" in aviso(v)
    clic(boton(e.Aviso.actual, "Deshacer"))
    assert perfiles.cargar("LUNES") == antes and p.d["telefono"] == "8710000000"
    # salir sin guardar: se puede recuperar
    p.editar()
    esperar(v)
    v.editor.elegir(("caja", 1))
    tecla(v.editor.cv, "<Shift-Left>")
    movido = json.dumps(v.editor.lay)
    v.editor.elegir(None)
    tecla(v.editor.cv, "<Escape>")
    assert v.editor is None and perfiles.cargar("LUNES") == antes and "No se guardaron" in aviso(v)
    clic(boton(e.Aviso.actual, "Recuperarlos"))
    esperar(v)
    assert json.dumps(v.editor.lay) == movido
    v.editor.salir()
    cerrar(v)


def test_hoja():
    v = abrir()
    p = v.paginas["generar"]
    clic(p.galeria.tiles["LUNES"])
    clic(boton(p, "Ver hoja"))
    esperar(v)
    ed = v.editor
    assert ed.vista == "hoja" and "4 columnas × 2 filas" in ed.plan.txt["text"]
    segs = todos(ed.der, e.Segmentos)
    segs[0]._elegir(1)  # Oficio
    segs[1]._elegir(1)  # Vertical
    cont = todos(ed.der, e.Contador)
    cont[0].mover(1)
    cont[1].mover(2)
    assert ed.lay["hoja"]["papel"] == "Oficio" and ed.lay["hoja"]["orientacion"] == "Vertical" and ed.por_hoja == 9
    assert abs(ed.lay["hoja"]["margen"] - (.38 + .1) / 2.54) < .003
    todos(ed.der, e.Interruptor)[0].cambiar()
    assert ed.lay["hoja"]["centrar"] is True
    segs[2]._elegir(1)  # a mi medida
    esperar(v)
    assert ed.lay["hoja"]["ancho"] > 0
    escribir(todos(ed.der, e.Contador)[3], "40")
    assert "no caben" in ed.plan.txt["text"]
    segs[2]._elegir(0)
    assert ed.lay["hoja"]["ancho"] == 0 and "no caben" not in ed.plan.txt["text"]
    while ed._hechos:
        ed.deshacer()
    assert not ed.cambiado()
    ed.salir()
    assert "No se guardaron" not in aviso(v)
    cerrar(v)


def test_guardar_como_estilo_e_imagenes():
    v = abrir()
    p = v.paginas["generar"]
    clic(boton(p, "Cambiar imagen"))
    esperar(v)
    d = e.Dialogo.abiertos[-1]
    clic(next(m for m in todos(d, pagina.Miniatura) if m.texto == "MARTES"))
    assert p.d["fondo"].endswith("MARTES.png") and p.d["estilo"] == "" and not e.Dialogo.abiertos
    p.editar()
    esperar(v)
    clic(boton(v.editor, "Guardar como estilo"))
    esperar(v)
    d = e.Dialogo.abiertos[-1]
    clic(boton(d, "Guardar"))
    assert "Escriba un nombre" in d.estado.txt["text"]
    escribir_sin_enter(d.nombre, "VIERNES")
    assert "reemplazar" in d.estado.txt["text"]
    escribir_sin_enter(d.nombre, "Especial")
    d.seg._elegir(6)  # sábado
    clic(boton(d, "Guardar"))
    assert v.editor is None and p.d["estilo"] == "Especial" and perfiles.cargar("Especial")["dia"] == 5 and p.fecha.propuesta == fechas.proximo(5)
    # buscar en la computadora recuerda la carpeta
    otra = plantilla(v.base / "descargas" / "nueva.jpg", "#444400")
    p.elegir_imagen()
    ELEGIDO["askopenfilename"] = otra
    clic(boton(e.Dialogo.abiertos[-1], "Buscar en la computadora"))
    assert p.d["fondo"] == otra and v.carpeta("imagen") == v.base / "descargas"
    # con un estilo elegido, la imagen nueva es solo para esta vez: generar no la mete al estilo
    assert "solo para esta vez" in aviso(v)
    a = e.Aviso.actual
    p.guardar_en_estilo(avisar=False)
    assert perfiles.cargar("Especial")["fondo"].endswith("Especial.png") and not perfiles.papelera()
    # si se pide, sí entra, y la de antes queda en la papelera
    clic(boton(a, "Dejarla en «Especial»"))
    assert perfiles.cargar("Especial")["fondo"].endswith("Especial.jpg") and len(perfiles.papelera()) == 1
    clic(boton(e.Aviso.actual, "Deshacer"))
    assert perfiles.cargar("Especial")["fondo"].endswith("Especial.png") and Path(p.d["fondo"]).is_file()
    # una imagen dañada no rompe nada
    mala = v.base / "mala.png"
    mala.write_bytes(b"no soy una imagen")
    p.usar_imagen(str(mala))
    assert "No se puede usar" in aviso(v) and p.d["fondo"].endswith("Especial.png")
    cerrar(v)


def test_reimprimir_mezclar_y_herramientas():
    v = abrir()
    p = v.paginas["generar"]
    clic(p.galeria.tiles["LUNES"])
    clic(p.fecha.boton)
    clic(p.boton)
    esperar(v, lambda: not v.cola.lista)
    gen = v.ajustes["generaciones"][0]
    v.ir("generaciones")
    esperar(v)
    c = v.ir("cargar")
    clic(c.boton)
    assert "Primero elija la generación" in c.origen.info.txt["text"]
    clic(c.origen.sel)
    e.Flotante.abierta._tomar(0)
    assert len(c.boletas) == 1250 and c.d["estilo"] == "LUNES" and c.d["guardar"] == gen["carpeta"] and c.d["fecha"] == p.d["fecha"]
    escribir_sin_enter(c.campos["telefono"], "999")
    clic(c.boton)
    esperar(v, lambda: not v.cola.lista)
    r = v.ajustes["generaciones"][0]
    assert r["tipo"] == "Reimpresión" and Path(r["carpeta"]).parent == Path(gen["carpeta"])
    # imprimir de 6 por hoja no le cambia nada al estilo
    c.cambio(por_hoja=6)
    clic(c.boton)
    esperar(v, lambda: not v.cola.lista)
    assert perfiles.cargar("LUNES")["generar"]["por_hoja"] == "8" and perfiles.cargar("LUNES")["generar"]["telefono"] == "8710000000"
    v.ajustes["generaciones"].pop(0)
    # cambiarle el nombre al estilo en una página no lo pierde en las otras, ni eliminarlo las rompe
    c.galeria.cambiar("LUNES")
    escribir_sin_enter(e.Dialogo.abiertos[-1].nombre, "LUNES nuevo")
    clic(boton(e.Dialogo.abiertos[-1], "Guardar"))
    assert v.formas["generar"]["estilo"] == "LUNES nuevo" and v.ir("generar").galeria.tiles["LUNES nuevo"].elegida
    m = v.ir("mezclar")
    m.origen.abrir(gen["gnb"])
    m.usar_estilo("LUNES nuevo")
    assert m.copias.valor == 1 and m.d["guardar"] == gen["carpeta"]
    f = fechas.leer(m.d["fecha"])
    m._poner_fecha(f + timedelta(2))  # para otro sorteo ya no va adentro de esa carpeta
    assert m.d["guardar"] == str(v.base / "salida")
    m._poner_fecha(f)
    clic(m.boton)
    esperar(v, lambda: not v.cola.lista)
    esperar(v)
    z = v.ajustes["generaciones"][0]
    assert z["tipo"] == "Mezclada" and Path(z["carpeta"]).parent == Path(gen["carpeta"]) and "0 repetidos" in z["revision"]
    # generaciones: las de adentro salen debajo de la suya
    g = v.ir("generaciones")
    assert [(x["tipo"], d) for x, d in g._ordenadas()] == [("Generación", False), ("Reimpresión", True), ("Mezclada", True)]
    g._quitar(z)
    assert len(v.ajustes["generaciones"]) == 2
    clic(boton(e.Aviso.actual, "Deshacer"))
    assert len(v.ajustes["generaciones"]) == 3
    # se renombra la carpeta por fuera y el programa la encuentra
    nueva = Path(gen["carpeta"]).rename(v.base / "salida" / "Renombrada")
    v.ir("generar")
    v.ir("generaciones")
    esperar(v, lambda: not g._buscando)
    esperar(v)
    assert v.ajustes["generaciones"][2]["carpeta"] == str(nueva)
    # herramientas
    b = v.ir("buscar")
    b.origen.abrir(trabajos.archivo_gnb(v.ajustes["generaciones"][2]))
    n = b.origen.boletas[17]["grupos"][2][1]
    escribir_sin_enter(b.num, n)
    assert f"hoja {17 // 8 + 1}, boleta 18, cuadro 3" in b.res.txt["text"]
    rep = v.ir("repetidos")
    assert rep.cifras[1]["text"] == "10,000" and "Ningún número" in rep.res.txt["text"]
    ve = v.ir("verificar")
    escribir_sin_enter(ve.cod, b.origen.boletas[0]["codigo"])
    escribir_sin_enter(ve.fecha, b.origen.boletas[0]["fecha"])
    assert "Código bueno" in ve.res.txt["text"]
    escribir_sin_enter(ve.fecha, "01/01/2020")
    assert "no es del" in ve.res.txt["text"]
    malo = v.base / "malo.gnb"
    malo.write_text("{}")
    b.origen.abrir(malo)
    assert "dañado" in b.origen.info.txt["text"] or "válida" in b.origen.info.txt["text"]
    cerrar(v)


def test_qr():
    v = abrir()
    clic(v.paginas["generar"].galeria.tiles["LUNES"])
    q = v.ir("qr")
    assert not q.b1.activo
    escribir_sin_enter(q.link, "https://wa.me/528710000000")
    ELEGIDO["asksaveasfilename"] = str(v.base / "qr.png")
    clic(q.b2)
    assert (v.base / "qr.png").is_file()
    clic(q.b1)
    esperar(v)
    assert v.editor.sel == ("qr", None) and v.editor.lay["qr"]["link"] == "https://wa.me/528710000000"
    v.editor.listo()
    assert perfiles.cargar("LUNES")["layout"]["qr"]["link"] == "https://wa.me/528710000000"
    cerrar(v)


def test_personalizar_y_llevar_todo():
    v = abrir()
    p = v.paginas["generar"]
    clic(p.galeria.tiles["LUNES"])
    escribir_sin_enter(p.campos["rifa"], "Mi rifa")
    v.ir("personalizar")
    # tema, color y tamaño se ven al momento y no se pierde lo que se estaba llenando
    todos(v.paginas["personalizar"], e.Segmentos)[0]._elegir(0)
    esperar(v)
    assert e.TEMA == "Claro" and v["bg"] == e.TEMAS["Claro"]["FONDO"]
    v.rehacer(acento="Dorado", zoom=125)
    esperar(v)
    assert e.ESCALA > 1.2 and v.ir("generar").d["rifa"] == "Mi rifa" == v.paginas["generar"].campos["rifa"].valor
    v.rehacer(zoom=100)
    # contraseña
    x = v.ir("personalizar")
    x._pedir_clave(False)
    d = e.Dialogo.abiertos[-1]
    a, b = todos(d, e.Campo)
    escribir_sin_enter(a, "gana123")
    escribir(b, "otra")
    assert "no son iguales" in todos(d, e.Estado)[0].txt["text"]
    escribir(b, "gana123")
    assert not e.Dialogo.abiertos and perfiles.clave_correcta("gana123", v.ajustes["clave"])
    # exportar todo
    x, fuera = v.paginas["personalizar"], Path(tempfile.mkdtemp())
    ELEGIDO["askdirectory"] = str(fuera)
    x._exportar()
    esperar(v, lambda: "Copia completa" in aviso(v))
    copia = next(fuera.iterdir())
    v._salir()
    # otra computadora: vacía. Se importa y queda igual, hasta la contraseña
    base = Path(tempfile.mkdtemp())
    (base / "ajustes.json").write_text(json.dumps({"presentacion": False}), encoding="utf-8")
    v = abrir(base)
    assert perfiles.listar() == [] and v.paginas["generar"].galeria.nota.winfo_ismapped()
    x = v.ir("personalizar")
    x._importar()
    ELEGIDO["askdirectory"] = str(copia)
    clic(boton(e.Dialogo.abiertos[-1], "Elegir carpeta"))
    esperar(v, lambda: "Se importó todo" in aviso(v))
    assert perfiles.listar() == ["LUNES", "MARTES", "VIERNES"] and e.TEMA == "Claro" and v.ajustes["acento"] == "Dorado" and (base / "fondos/semana/LUNES.png").is_file()
    assert v.ir("generar").d["estilo"] == "LUNES" and Path(v.paginas["generar"].d["fondo"]).parent.parent.parent == base
    v._salir()
    # al abrir pide la contraseña y no enseña nada antes
    v = abrir(base)
    assert not v.paginas
    campo = todos(v, e.Campo)[0]
    escribir(campo, "mala")
    assert not v.paginas and campo.malo
    escribir(campo, "gana123")
    esperar(v)
    assert "generar" in v.paginas
    x = v.ir("personalizar")
    x._pedir_clave(True)
    escribir(todos(e.Dialogo.abiertos[-1], e.Campo)[0], "gana123")
    assert "clave" not in v.ajustes
    cerrar(v)


def test_presentacion():
    """Se queda hasta picar Comenzar (o Enter), tapa todo y no deja imprimir por accidente. Apagada, no sale."""
    v = abrir(presentacion=True)
    i = v.intro
    assert i.winfo_width() == v.winfo_width() and i.winfo_height() == v.winfo_height() and v.winfo_containing(v.winfo_rootx() + 30, v.winfo_rooty() + 90) in (None, i)
    esperar(v, i.boton.winfo_ismapped)
    fin = time.monotonic() + 2.5
    esperar(v, lambda: time.monotonic() > fin)
    assert v.intro is i and i.winfo_exists()  # no se quita sola
    v._principal()
    assert not v.paginas["generar"].estado.winfo_ismapped()
    clic(i.boton)
    esperar(v, lambda: v.intro is None)
    assert not i.winfo_exists() and "generar" in v.paginas
    base = v.base
    v.ajustes["clave"] = perfiles.hash_clave("gana123")
    v._salir()
    v = abrir(base)  # con contraseña: primero la presentación, luego la contraseña, ya lista para escribir
    v.intro.comenzar()
    esperar(v, lambda: v.intro is None)
    assert not v.paginas and v.focus_get() is v._campo_clave.ent
    cerrar(v)
    v = abrir(presentacion=False)
    assert v.intro is None and "generar" in v.paginas
    cerrar(v)


def _marco(v):
    from ctypes import wintypes
    r = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(int(v.wm_frame(), 16), ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def test_recuerda_la_ventana():
    """Chica, completa, a media pantalla o minimizada: al volver a abrir queda igual."""
    u = ctypes.windll.user32
    v = abrir(zoom=110)
    x0, y0, x1, y1 = e.zona(100, 100)
    v.geometry("1050x700+90+60")
    esperar(v)
    chica = _marco(v)

    def otra(v):
        base = v.base
        v._salir()
        v = abrir(base)
        esperar(v)
        return v
    v = otra(v)
    assert _marco(v) == chica and not u.IsZoomed(int(v.wm_frame(), 16))
    # a media pantalla, como la deja Windows con la tecla Windows y las flechas (7 puntos fuera de la orilla)
    medio = (x1 - x0) // 2
    for x in (x0 - 7, x0 + medio - 7):
        u.SetWindowPos(int(v.wm_frame(), 16), 0, x, y0, medio + 14, y1 - y0 + 7, 0x14)
        esperar(v)
        partida = _marco(v)
        assert partida == (x, y0, medio + 14, y1 - y0 + 7), "el ancho mínimo no la deja a media pantalla"
        v = otra(v)
        assert _marco(v) == partida, (_marco(v), partida)
    # completa, y al quitarla regresa a su tamaño de antes
    v.geometry("1050x700+90+60")
    esperar(v)
    v.state("zoomed")
    esperar(v)
    v = otra(v)
    assert u.IsZoomed(int(v.wm_frame(), 16))
    v.state("normal")
    esperar(v)
    assert _marco(v) == chica
    # cerrada desde la barra de tareas estando minimizada: abre como estaba antes de minimizarla
    v.iconify()
    esperar(v)
    v = otra(v)
    assert v.state() == "normal" and _marco(v) == chica
    v.state("zoomed")
    esperar(v)
    v.iconify()
    esperar(v)
    v = otra(v)
    assert u.IsZoomed(int(v.wm_frame(), 16))
    cerrar(v)


def test_ventana_chica():
    """Laptop de 1366 x 768 y ventana angosta: el menú se vuelve de iconos y los botones principales siguen a la vista."""
    v = abrir()
    p = v.paginas["generar"]
    clic(p.galeria.tiles["LUNES"])
    for w, h in ((1366, 700), (1024, 600), (900, 560)):
        v.geometry(f"{w}x{h}")
        esperar(v)
        assert v._chico == (w < 1180) and p.boton.winfo_rooty() + p.boton.winfo_height() <= v.winfo_rooty() + v.winfo_height(), (w, h)
        assert p.vista.winfo_height() > 150, (w, h, p.vista.winfo_height())
        p.editar()
        esperar(v)
        b = boton(v.editor, "Guardar")
        assert b.winfo_rootx() + b.winfo_width() <= v.winfo_rootx() + v.winfo_width() and v.editor.cv.winfo_width() > 250, (w, v.editor.cv.winfo_width())
        v.editor.salir()
    cerrar(v)


def test_cosas_raras():
    """Carpetas borradas, estilos dañados y ajustes de versiones anteriores no impiden trabajar."""
    v = abrir()
    base = v.base
    cerrar(v)
    (base / "estilos" / "Roto.json").write_text("{esto no es", encoding="utf-8")
    a = json.loads((base / "ajustes.json").read_text(encoding="utf-8"))
    a.update(carpetas={"guardar": str(base / "ya no existe" / "otra")}, ultimo={"estilo": "Borrado", "fondo": "X:/nada.png", "fecha": "01/01/2020"}, qr_link="", qr_usar=True,
             generaciones=[{"nombre": "vieja", "tipo": "Generación", "carpeta": str(base / "x"), "boletas": 5000, "hojas": 625, "pdf": "", "html": str(base / "x/i.html"), "web": "", "tam": 5, "hecha": "17/12/2026 13:06"}])
    (base / "ajustes.json").write_text(json.dumps(a), encoding="utf-8")
    v = abrir(base)
    p = v.paginas["generar"]
    assert p.d["fondo"] == "" and p.d["fecha"] == f"{date.today():%d/%m/%Y}" and Path(p.d["guardar"]) == base
    clic(p.galeria.tiles["Roto"])
    assert "dañado" in aviso(v)
    p.galeria.eliminar("Roto")
    assert "Roto" not in perfiles.listar()
    p.galeria.abrir("*")
    esperar(v)
    p.galeria.abrir(None)
    for k in ("cargar", "mezclar", "generaciones", "buscar", "verificar", "repetidos", "qr", "personalizar"):
        v.ir(k)
        esperar(v)
    v.ir("generar")
    clic(p.galeria.tiles["LUNES"])
    Path(p.d["fondo"]).unlink()  # alguien borró la imagen por fuera
    p.refrescar()
    esperar(v)
    clic(p.boton)
    assert p.estado.winfo_ismapped() and not v.cola.lista
    cerrar(v)


if __name__ == "__main__":
    for nombre, t in list(globals().items()):
        if nombre.startswith("test_") and (len(sys.argv) < 2 or nombre in sys.argv[1:]):
            inicio = time.monotonic()
            t()
            print(f"OK {nombre}  ({time.monotonic() - inicio:.1f} s)", flush=True)
