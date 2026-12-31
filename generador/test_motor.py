"""Pruebas del programa (sin ventana). Ejecutar: python test_motor.py"""
import json
import random
import re
import shutil
import zlib
from datetime import date
from pathlib import Path

from motor import Motor, buscar_numero, generar_codigo, mezclar, repetidos, revisar_mezcla, validar_codigo

F = date(2026, 6, 15)


def plano(boletas):
    return [n for b in boletas for g in b["grupos"] for n in g]


def test_como_plantilla_verde():
    # Configuración que reproduce la plantilla verde.accdb: 5 dígitos, 20 números, 4 grupos.
    m = Motor(5, 20, 25, 4, secuencia=True, modo="primer", reparto="tepito", rng=random.Random(1))
    bs = m.generar(F, telefono="0000000000")
    nums = plano(bs)
    assert len(bs) == 5000 and len(nums) == 100000 and len(set(nums)) == 100000
    assert [g[0] for g in bs[0]["grupos"]] == ["00000", "01000", "02000", "03000"]
    for b in bs[:100]:  # mientras hay números en todas las cubetas
        aleatorios = [n for g in b["grupos"] for n in g[1:]]
        assert all(len(g) == 5 for g in b["grupos"])
        assert len({n[0] for n in aleatorios[:10]}) == 10  # los primeros 10 aleatorios: una cubeta cada uno
    assert m.sobrantes() == []


def test_modos():
    for kw in [dict(reparto="normal"), dict(reparto="varios"), dict(modo="todos"), dict(secuencia=False)]:
        m = Motor(4, 8, 10, 2, rng=random.Random(2), **kw)
        bs = m.generar(F)
        nums = plano(bs)
        assert len(nums) == len(set(nums)), kw
        assert len(nums) + len(m.sobrantes()) == 10000, kw


def test_combinaciones_raras():
    """Al final se acaban las cubetas o la serie: salen menos boletas, pero completas y sin perder ni repetir números."""
    for d, nb, por_hoja, grupos, kw in [(3, 8, 8, 2, dict(secuencia=False)), (3, 24, 30, 2, dict(modo="todos")), (3, 16, 30, 4, dict(modo="todos")),
                                        (4, 20, 8, 4, dict(secuencia=False)), (3, 25, 1, 1, dict(modo="todos")), (3, 20, 13, 2, dict(secuencia=False))]:
        m = Motor(d, nb, por_hoja, grupos, rng=random.Random(1), **kw)
        bs = m.generar(F)
        nums = plano(bs)
        assert bs and all([len(g) for g in b["grupos"]] == [nb // grupos] * grupos for b in bs), (d, nb, kw)
        assert len(nums) == len(set(nums)) and sorted(nums + m.sobrantes()) == [str(i).zfill(d) for i in range(10 ** d)], (d, nb, kw)


def test_codigo():
    rng = random.Random(3)
    for _ in range(100):
        c = generar_codigo(F, rng)
        assert len(c) == 17 and validar_codigo(c, F) and not validar_codigo(c, date(2026, 6, 16))
    assert validar_codigo("51251026426052267", F)  # código real de la plantilla verde


def test_buscar():
    bs = Motor(3, 4, 5, 1, rng=random.Random(4)).generar(F)
    n = bs[7]["grupos"][0][2]
    assert buscar_numero(bs, n, 5) == (8, 2, 1)


def test_repetidos():
    bs = Motor(3, 4, 5, 1, rng=random.Random(5)).generar(F)
    assert repetidos(bs) == (1000, {})
    bs[3]["grupos"][0][1] = bs[0]["grupos"][0][2]  # meter un repetido a propósito
    total, rep = repetidos(bs)
    assert total == 1000 and rep == {bs[0]["grupos"][0][2]: [(1, 1), (4, 1)]}


def _fondo(ext=".png"):
    """Imagen de prueba (las de boletas no van en el repositorio)."""
    import tempfile
    from PIL import Image
    ruta = Path(tempfile.mkdtemp()) / f"fondo{ext}"
    Image.new("RGB", (400, 600), "#F5E08A").save(ruta)
    return ruta


def _textos_pdf(ruta):
    """Lo escrito en cada hoja de un PDF del programa, leyendo sus instrucciones: [[texto, ...], ...]."""
    datos = Path(ruta).read_bytes()
    objetos = {int(n): zlib.decompress(c) if b"FlateDecode" in d else c
               for n, d, c in re.findall(rb"(\d+) 0 obj\n<<([^\n]*?)/Length \d+>>\nstream\n(.*?)\nendstream", datos, re.S) if b"/Image" not in d}
    mapas = {}
    for nombre, num in re.findall(rb"(/L\d+) (\d+) 0 R", datos):
        a = int(re.search(rb"\n%s 0 obj\n.*?/ToUnicode (\d+) 0 R" % num, datos, re.S)[1])
        mapas[nombre] = {g: bytes.fromhex(u.decode()).decode("utf-16-be") for g, u in re.findall(rb"<(\w{4})><(\w+)>", objetos[a].split(b"endcodespacerange")[1])}
    hojas = [int(n) for n in re.findall(rb"/Contents (\d+) 0 R", datos)]
    return [["".join(mapas[f][s[i:i + 4]] for i in range(0, len(s), 4)) for f, s in re.findall(rb"(/L\d+) [\d.]+ Tf.*?<(\w+)>Tj", objetos[h], re.S)] for h in hojas]


def test_pdf_trae_todos_los_numeros():
    from dibujo import escribir_pdf
    from impresion import LAYOUT_DEFAULT
    bs = Motor(4, 8, 10, 4, rng=random.Random(6)).generar(F, telefono="871 000 0000")
    for ext in (".png", ".jpg"):
        salida, vistas = _fondo(ext).with_name("x.pdf"), []
        assert escribir_pdf(salida, bs, _fondo(ext), LAYOUT_DEFAULT, 8, avance=lambda i, n: vistas.append(100 * i // n)) == 157
        assert vistas[-1] == 100 and vistas == sorted(vistas)  # avanza del 1 al 100 sin regresar
        hojas = _textos_pdf(salida)
        assert len(hojas) == 157
        esperado = [x for b in bs for x in [*(n for g in b["grupos"] for n in g), b["codigo"]]]
        assert [x for h in hojas for x in h] == esperado
        assert not list(salida.parent.glob("*.parcial"))


def test_pantalla_igual_que_impresion():
    """Los textos caen en el mismo lugar en la imagen de la pantalla y en el PDF."""
    from dibujo import _Letras, dibujar, textos
    from impresion import completar
    from PIL import ImageChops
    lay = completar({"libres": [{"texto": "Ñandú $20", "x": 40, "y": 50, "fuente": "Georgia", "tamano": 6, "color": "#000000", "negrita": False}]})
    b = {"grupos": [["01234", "56789"]] * 4, "codigo": "1" * 17, "fecha": "15/06/2026"}
    fondo = _fondo()
    for W, H in ((400, 600), (1000, 1500)):
        en_pantalla = [(t, x / W, y / H) for _, t, x, y in textos(b, lay, W, H)]
        en_pdf = [(t, x / 187.2, y / 280.8) for _, t, x, y in textos(b, lay, 187.2, 280.8)]
        assert all(p[0] == q[0] and abs(p[1] - q[1]) < 1e-9 and abs(p[2] - q[2]) < 1e-9 for p, q in zip(en_pantalla, en_pdf, strict=True))
        # la mancha de "Ñandú $20" queda centrada en x=40 % y apoyada en y=50 %
        solo = {**lay, "campos": {}, "cajas": []}
        x0, y0, x1, y1 = ImageChops.difference(dibujar(b, solo, fondo, W, H), dibujar(b, {**solo, "libres": []}, fondo, W, H)).getbbox()
        assert abs((x0 + x1) / 2 / W - .40) < .006 and .485 < y1 / H < .5, (x0, y0, x1, y1)
    assert _Letras().escribir(lay["numeros"], "00000", 50, 10, 187.2).count("Tj") == 1


def test_impresion_valida_cuadros():
    import copy
    from dibujo import escribir_pdf
    from impresion import LAYOUT_DEFAULT
    lay = copy.deepcopy(LAYOUT_DEFAULT)
    lay["cajas"] = lay["cajas"][:2]
    bs = Motor(3, 4, 5, 4, rng=random.Random(6)).generar(F)
    try:
        escribir_pdf(_fondo().with_name("x.pdf"), bs[:1], _fondo(), lay, 1)
        assert False, "debió fallar"
    except ValueError as e:
        assert "2 cuadros" in str(e)


def test_qr_en_impresion():
    import copy
    from dibujo import escribir_pdf
    from impresion import LAYOUT_DEFAULT
    lay = copy.deepcopy(LAYOUT_DEFAULT)
    del lay["qr"]  # acomodo viejo sin QR: sigue funcionando
    bs = Motor(3, 4, 5, 4, rng=random.Random(6)).generar(F)
    fondo = _fondo()
    salida = fondo.with_name("x.pdf")
    escribir_pdf(salida, bs[:1], fondo, lay, 1)
    assert b"/QR " not in salida.read_bytes()
    lay["qr"] = {"link": "https://wa.me/528710000000", "x": 80, "y": 5, "tamano": 15}
    escribir_pdf(salida, bs[:1], fondo, lay, 1)
    assert b"/QR " in salida.read_bytes()


def test_acomodar_solo_no_usa_los_huecos():
    """4 recuadros blancos sobre fondo claro: el hueco entre ellos mide lo mismo, pero no es un recuadro."""
    from PIL import Image, ImageDraw
    from recuadros import Mapa
    cajas = [[5, 15, 35, 47], [65, 15, 95, 47], [5, 61, 35, 92], [65, 61, 95, 92]]
    for claro in ("#E4ECFA", "#F8E6E2", "#1F4FA8", "#F6F3FC"):
        ruta, im = _fondo(), Image.new("RGB", (1000, 1400), claro)
        d = ImageDraw.Draw(im)
        for x0, y0, x1, y1 in cajas:
            d.rounded_rectangle((x0 * 10, y0 * 14, x1 * 10, y1 * 14), 26, "white", "#1F4FA8", 7)
        im.save(ruta)
        res = Mapa(ruta).recuadros(4)
        assert len(res) == 4 and all(abs(a - b) < 1.5 for r, c in zip(res, cajas) for a, b in zip(r, c)), (claro, res)


def test_hoja():
    from impresion import completar, plan_hoja
    fondo = _fondo()
    p = plan_hoja(completar(None), fondo, 8)
    assert (p["columnas"], p["filas"], p["papel"], p["cabe"]) == (4, 2, (11, 8.5), True)
    assert abs(p["lugares"][0][1] - .15) < 1e-9  # pegada arriba, como siempre
    centrada = plan_hoja(completar({"hoja": {"centrar": True}}), fondo, 8)
    arriba, abajo = centrada["lugares"][0][1], 8.5 - centrada["lugares"][-1][1] - centrada["alto"]
    assert abs(arriba - abajo) < 1e-6 and arriba > .15
    fija = plan_hoja(completar({"hoja": {"ancho": 2.0, "alto": 3.0}}), fondo, 8)
    assert fija["cabe"] and fija["columnas"] > 1 and fija["ancho"] == 2
    assert not plan_hoja(completar({"hoja": {"ancho": 5.0, "alto": 7.0}}), fondo, 8)["cabe"]


def test_fechas():
    import fechas
    mie = date(2026, 12, 30)  # miércoles
    leer = lambda t: fechas.leer(t, mie)
    for t in ("04/01/2027", "4/1/27", "4-1", "4/1", "04012027", "040127", "4 ene", "4 de enero", "4 de enero de 2027", "lunes 4 de enero", "lunes", "LUN"):
        assert leer(t) == date(2027, 1, 4), t
    assert leer("hoy") == mie and leer("mañana") == date(2026, 12, 31) and leer("miercoles") == date(2027, 1, 6) and leer("30/12") == mie
    for mala in ("", "31/02/2027", "abc", "99", "4/13/2027"):
        try:
            leer(mala)
            assert False, mala
        except ValueError:
            pass
    assert fechas.dia_en("LUNES centro") == 0 and fechas.dia_en("MIERCOLES centro") == 2 and fechas.dia_en("Sábado") == 5
    assert fechas.dia_en("CENA NAVIDEÑA") is None and fechas.dia_en("lunes a viernes") is None
    assert fechas.sugerida("LUNES centro", hoy=mie) == date(2027, 1, 4) and fechas.sugerida("30 diciembre", hoy=mie) == mie
    assert fechas.sugerida("MIERCOLES centro", hoy=mie) == date(2027, 1, 6)  # hoy es miércoles: el que sigue
    assert fechas.sugerida("feria", hoy=mie) is None and fechas.sugerida("feria", dia=4, hoy=mie) == date(2027, 1, 1)
    assert fechas.larga(date(2027, 1, 4)) == "lunes 4 de enero de 2027" and fechas.cuando(date(2027, 1, 4), mie) == "en 5 días"


def _con_base(f):
    """Corre la prueba con los estilos en una carpeta temporal, no en la del usuario."""
    import tempfile
    import perfiles
    real = perfiles.BASE
    try:
        perfiles.usar_base(tempfile.mkdtemp())
        f(perfiles)
    finally:
        perfiles.usar_base(real)


def test_estilos_carpetas_y_papelera():
    from impresion import LAYOUT_DEFAULT

    def prueba(p):
        fondo = _fondo()
        for n in ("VIERNES centro", "LUNES centro", "Cena"):
            p.guardar(n, {"telefono": "871"}, fondo, LAYOUT_DEFAULT)
        assert p.listar() == ["LUNES centro", "VIERNES centro", "Cena"]  # en orden de la semana
        assert p.crear_carpeta("Centro") == "Centro" and p.carpetas() == ["Centro"]
        for mala in ("Centro", "CENTRO", "imagenes", "  ", "???"):
            try:
                p.crear_carpeta(mala)
                assert False, mala
            except ValueError:
                pass
        assert p.renombrar("LUNES centro", "Centro/LUNES") == "Centro/LUNES"
        assert p.listar("Centro") == ["Centro/LUNES"] and p.listar("") == ["VIERNES centro", "Cena"]
        e = p.cargar("Centro/LUNES")
        assert Path(e["fondo"]).exists() and e["dia"] == 0 and e["generar"]["telefono"] == "871"
        assert p.duplicar("Centro/LUNES") == "Centro/LUNES (2)"
        p.guardar("Centro/LUNES", {"telefono": "9"}, _fondo(".jpg"), LAYOUT_DEFAULT, dia=3)  # otra imagen y otro día
        assert p.cargar("Centro/LUNES")["fondo"].endswith(".jpg") and len(list(p.IMAGENES.rglob("LUNES.*"))) == 1
        p.guardar("Centro/LUNES", {"telefono": "9"}, p.cargar("Centro/LUNES")["fondo"], LAYOUT_DEFAULT)
        assert p.cargar("Centro/LUNES")["dia"] == 3  # guardar otra vez no pierde el día elegido
        assert p.renombrar_carpeta("Centro", "centro") == "centro" and p.carpetas() == ["centro"]
        assert Path(p.cargar("centro/LUNES")["fondo"]).exists()
        assert p.renombrar_carpeta("centro", "Correo") == "Correo" and p.listar("Correo") == ["Correo/LUNES", "Correo/LUNES (2)"]
        # papelera: se borra, se recupera donde estaba y no pisa a otro
        clave = p.eliminar("Correo/LUNES")
        assert not p.existe("Correo/LUNES") and p.papelera()[0]["nombre"] == "Correo/LUNES" and Path(p.papelera()[0]["fondo"]).exists()
        p.guardar("Correo/LUNES", {}, fondo, LAYOUT_DEFAULT)
        assert p.restaurar(clave) == "Correo/LUNES (3)" and p.cargar("Correo/LUNES (3)")["dia"] == 3 and p.papelera() == []
        claves = p.eliminar_carpeta("Correo")
        assert len(claves) == 3 == len(p.papelera()) and p.carpetas() == []
        assert sorted(p.restaurar(c) for c in claves) == ["Correo/LUNES", "Correo/LUNES (2)", "Correo/LUNES (3)"]
        for c in ["", "..", "../estilos"]:
            p.borrar_definitivo(c)
        assert len(p.listar()) == 5
    _con_base(prueba)


def test_exportar_todo_e_importar():
    import tempfile
    import perfiles
    from impresion import LAYOUT_DEFAULT
    copia = Path(tempfile.mkdtemp())
    casa = str(Path.home())

    def origen(p):
        p.guardar("Centro/LUNES", {"telefono": "871"}, _fondo(), LAYOUT_DEFAULT)
        p.guardar("Cena", {}, _fondo(), LAYOUT_DEFAULT)
        p.eliminar("Cena")
        (p.FONDOS / "feria").mkdir(parents=True)
        shutil.copyfile(_fondo(), p.FONDOS / "feria" / "rojo.png")
        (p.FONDOS / "pesado.mp4").write_text("no es un fondo")
        a = {"tema": "Oscuro", "clave": p.hash_clave("gana123"), "carpetas": {"guardar": casa + r"\Downloads\sorteos", "fondos": str(p.FONDOS)},
             "generaciones": [{"carpeta": "x"}]}
        for z in (False, True):
            r = p.exportar_todo(copia, a, en_zip=z)
            assert r.exists() and r.name.startswith("Generador de boletas - mis datos")
        assert p.exportar(copia / "solo.zip") == 1
    _con_base(origen)
    carpeta, zipf = next(d for d in copia.iterdir() if d.is_dir()), next(copia.glob("Generador*.zip"))
    assert not (carpeta / "fondos/pesado.mp4").exists()
    datos = json.loads((carpeta / "ajustes.json").read_text(encoding="utf-8"))
    datos["_casa"] = r"C:\Users\otro"
    datos["carpetas"]["guardar"] = r"C:\Users\otro\Downloads\sorteos"
    (carpeta / "ajustes.json").write_text(json.dumps(datos), encoding="utf-8")

    def destino(p):  # otra "computadora", con algo suyo
        p.guardar("Mío", {}, _fondo(), LAYOUT_DEFAULT)
        a, n, respaldo = p.importar_todo(cual, {"tema": "Claro", "generaciones": [{"carpeta": "y"}]})
        assert n == 2 and p.listar() == ["Centro/LUNES", "Mío"] and Path(p.cargar("Centro/LUNES")["fondo"]).exists()
        assert a["tema"] == "Oscuro" and p.clave_correcta("gana123", a["clave"]) and p.cargar_ajustes() == a
        assert a["carpetas"] == {"guardar": casa + r"\Downloads\sorteos"}  # la ruta del otro usuario pasa a la de este
        assert (p.FONDOS / "feria/rojo.png").exists() and len(p.papelera()) == 1 and len(a["generaciones"]) == 2
        assert (respaldo / "estilos" / "Mío.json").exists()  # lo de antes quedó respaldado
        try:
            p.importar_todo(tempfile.mkdtemp(), {})
            assert False
        except ValueError:
            pass
    for cual in (carpeta, zipf, copia):  # la carpeta, el zip o la carpeta que la contiene
        if cual == copia:
            zipf.unlink()
        _con_base(destino)

    def solo_estilos(p):
        p.guardar("Centro/LUNES", {"telefono": "viejo"}, _fondo(), LAYOUT_DEFAULT)
        assert p.importar(copia / "solo.zip") == ["Centro/LUNES"]
        assert p.cargar("Centro/LUNES")["generar"]["telefono"] == "871" and p.papelera()[0]["generar"]["telefono"] == "viejo"
    _con_base(solo_estilos)
    h = perfiles.hash_clave("gana123")
    assert perfiles.clave_correcta("gana123", h) and not perfiles.clave_correcta("otra", h)


def _forma(**kw):
    import tempfile
    from impresion import LAYOUT_DEFAULT
    return {"digitos": 4, "numeros": 8, "grupos": 4, "por_hoja": 8, "secuencia": True, "secuencia_en": "Primer número", "fondo": str(_fondo()), "layout": LAYOUT_DEFAULT,
            "telefono": "871 000 0000", "rifa": "", "caducidad": "", "titulo": "", "copias": 0, "nombres": [], "guardar": tempfile.mkdtemp(), "origen": "", **kw}


def _hacer(lista):
    """Corre la cola hasta el final, vigilando que el avance de cada trabajo solo suba."""
    import time
    from trabajos import Cola
    cola, hechos, vistos = Cola(), [], {id(t): [0] for t in lista}
    cola.agregar(lista)
    while cola.lista:
        for t in cola.lista:
            vistos[id(t)].append(t.pct)
        hechos += cola.recoger()
        time.sleep(.005)
    assert all(v == sorted(v) and v[-1] <= 100 for v in vistos.values())
    return hechos


def _archivos(carpeta):
    return sorted(f.relative_to(carpeta).as_posix() for f in Path(carpeta).rglob("*") if f.is_file())


def test_generar_con_mezcladas_adentro():
    from trabajos import abrir_generacion, generar
    d = _forma(copias=2, nombres=["", "Juan / 2"], titulo="Lunes: gran rifa")
    hechos = _hacer(generar(d, F))
    assert [(t.estado, t.error, t.pct) for t in hechos] == [("listo", "", 100)] * 3
    dia, base = "15-06-2026", "Lunes gran rifa (15-06-2026)"
    m1, m2 = f"Lunes gran rifa mezclada 1 ({dia})", f"Lunes gran rifa mezclada 2 Juan  2 ({dia})"
    esperados = [f"{c}{x}" for c, b in ((f"{base}/", base), (f"{base}/{m1}/", m1), (f"{base}/{m2}/", m2))
                 for x in (f"generacion {b}.gnb", f"impresion {b}.pdf", f"sobrantes {b}.txt", f"{b} WEB/boletas_web {b}.gnb")]
    assert _archivos(d["guardar"]) == sorted(esperados)
    boleteras = [abrir_generacion(t.archivos["gnb"])[0] for t in hechos]
    for t, bs in zip(hechos, boleteras):  # el PDF y el archivo web traen exactamente lo mismo que la generación
        assert [x for h in _textos_pdf(t.archivos["pdf"]) for x in h] == [x for b in bs for x in [*(n for g in b["grupos"] for n in g), b["codigo"]]]
        assert abrir_generacion(t.archivos["web"])[0] == bs and len(bs) == t.boletas == 1250 and t.hojas == 157
        assert all(b["telefono"] == "871 000 0000" and validar_codigo(b["codigo"], F) for b in bs)
    for i, j in ((0, 1), (0, 2), (1, 2)):  # ninguna se parece a otra
        assert revisar_mezcla(boleteras[i], boleteras[j], 8, 8)["ok"]
    assert "0 repetidos, 0 faltantes" in hechos[1].revision and not hechos[0].revision


def test_reimprimir_y_mezclar_generacion():
    from trabajos import abrir_generacion, archivo_gnb, generar, registro, reimprimir, solo_mezclar
    d = _forma()
    primera = _hacer(generar(d, F))[0]
    bs, config = abrir_generacion(archivo_gnb(registro(primera, "hoy")))
    origen = {"origen": str(primera.archivos["gnb"]), "guardar": str(primera.carpeta)}
    r = _hacer(reimprimir(_forma(**origen, telefono="999", por_hoja=6), F, bs, config))[0]
    nuevas, conf = abrir_generacion(r.archivos["gnb"])
    assert r.nombre == "reimpresion (15-06-2026)" and r.carpeta.parent == primera.carpeta and conf["boletas_por_hoja"] == 6
    assert [b["grupos"] for b in nuevas] == [b["grupos"] for b in bs] and nuevas[0]["telefono"] == "999" and nuevas[5]["codigo"] == bs[5]["codigo"]
    otra = date(2026, 7, 1)  # con otra fecha, los códigos son de esa fecha
    nuevas = abrir_generacion(_hacer(reimprimir(_forma(**origen), otra, bs, config))[0].archivos["gnb"])[0]
    assert validar_codigo(nuevas[0]["codigo"], otra) and nuevas[0]["fecha"] == "01/07/2026"
    m = _hacer(solo_mezclar(_forma(**origen, copias=1), F, bs, config))[0]
    assert m.nombre == "mezclada (15-06-2026)" and revisar_mezcla(bs, abrir_generacion(m.archivos["gnb"])[0], 8, 8)["ok"]
    varias = _hacer(solo_mezclar(_forma(**origen, copias=3), F, bs, config))
    assert [t.nombre for t in varias] == [f"mezclada {k} (15-06-2026)" for k in (1, 2, 3)] and all(t.estado == "listo" for t in varias)
    # volver a imprimir una mezclada también lo dice
    r = _hacer(reimprimir(_forma(origen=str(m.archivos["gnb"]), guardar=str(m.carpeta)), F, *abrir_generacion(m.archivos["gnb"])))[0]
    assert r.nombre == "reimpresion mezclada (15-06-2026)"


def test_cola_cancelar_y_errores():
    from trabajos import generar
    d = _forma(copias=2)
    lista = generar(d, F)
    lista[0].cancelar = True  # se cancela la normal: las mezcladas no tienen de dónde salir
    hechos = _hacer(lista)
    assert [t.estado for t in hechos] == ["cancelado", "error", "error"] and _archivos(d["guardar"]) == []
    assert list(Path(d["guardar"]).iterdir()) == []  # no quedan carpetas vacías
    d = _forma(layout={"cajas": [[1, 1, 2, 2]]})
    t = _hacer(generar(d, F))[0]
    assert t.estado == "error" and "1 cuadros" in t.error and list(Path(d["guardar"]).iterdir()) == []


def test_generaciones_movidas():
    from trabajos import buscar_movidas, generar, registro, reubicar
    d = _forma()
    lista = [registro(_hacer(generar({**d, "titulo": f"Rifa {i}"}, F))[0], "hoy") for i in range(3)]
    base = Path(d["guardar"])
    assert buscar_movidas(lista, set()) == {}
    (base / "archivo" / "junio").mkdir(parents=True)
    a, b = base / "archivo/junio/uno", base / "Otro nombre"
    Path(lista[0]["carpeta"]).rename(a)
    Path(lista[1]["carpeta"]).rename(b)
    assert buscar_movidas(lista, {lista[2]["carpeta"]}) == {0: a, 1: b}
    reubicar(lista[0], a)
    assert Path(lista[0]["pdf"]).is_file() and Path(lista[0]["gnb"]).is_file() and Path(lista[0]["web"]).is_file() and lista[0]["nombre"] == "uno"


def test_mezclar():
    bs = Motor(5, 20, 25, 4, rng=random.Random(7)).generar(F)
    otra = date(2026, 12, 31)
    nuevas = mezclar([(bs, 8)], 8, otra, telefono="871", rng=random.Random(8))
    r = revisar_mezcla(bs, nuevas, 8, 8)
    assert r["ok"] and r["numeros"] == 100000 and r["revueltas"] == 5000, r
    assert validar_codigo(nuevas[0]["codigo"], otra) and nuevas[0]["telefono"] == "871"
    assert [len(g) for g in nuevas[0]["grupos"]] == [5, 5, 5, 5]
    assert revisar_mezcla(bs, mezclar([(bs, 8)], 10, otra, rng=random.Random(9)), 8, 10)["ok"]  # otra cantidad por hoja
    assert not revisar_mezcla(bs, bs, 8, 8)["ok"]  # la misma boletera no cuenta como mezcla
    hechas = [bs]
    for k in range(3):  # varias mezcladas: cada una distinta a la original y a las anteriores
        m = mezclar([(h, 8) for h in hechas], 8, otra, rng=random.Random(20 + k))
        assert all(revisar_mezcla(h, m, 8, 8)["ok"] for h in hechas), k
        hechas.append(m)
    chica = Motor(3, 4, 5, 1, rng=random.Random(10)).generar(F)  # 250 boletas
    assert revisar_mezcla(chica, mezclar([(chica, 5)], 5, otra, rng=random.Random(11)), 5, 5)["ok"]


if __name__ == "__main__":
    for nombre, t in list(globals().items()):
        if nombre.startswith("test_"):
            t()
            print("OK", nombre)
