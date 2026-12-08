"""Pruebas del motor. Ejecutar: python test_motor.py"""
import random
from datetime import date

from motor import Motor, buscar_numero, generar_codigo, repetidos, validar_codigo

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


def test_impresion_valida_cuadros():
    from impresion import generar_html, LAYOUT_DEFAULT
    import copy, tempfile, os
    lay = copy.deepcopy(LAYOUT_DEFAULT)
    lay["cajas"] = lay["cajas"][:2]
    bs = Motor(3, 4, 5, 4, rng=random.Random(6)).generar(F)
    try:
        generar_html(bs[:1], "fondos/verde/1_Amarillo.jpg", os.path.join(tempfile.gettempdir(), "x.html"), layout=lay)
        assert False, "debió fallar"
    except ValueError as e:
        assert "2 cuadros" in str(e)


def test_estilos_exportar_importar_y_clave():
    import perfiles, tempfile, shutil
    from pathlib import Path
    from impresion import LAYOUT_DEFAULT
    real = (perfiles.BASE, perfiles.CARPETA, perfiles.IMAGENES)
    for d in ("a", "b"):
        base = Path(tempfile.mkdtemp())
        perfiles.BASE, perfiles.CARPETA, perfiles.IMAGENES = base, base / "estilos", base / "estilos" / "imagenes"
        if d == "a":
            perfiles.guardar("Rifa 1", {"digitos": "5"}, "fondos/verde/1_Amarillo.jpg", LAYOUT_DEFAULT)
            assert Path(perfiles.cargar("Rifa 1")["fondo"]).exists()  # la imagen se copió al estilo
            zipf = Path(tempfile.mkdtemp()) / "copia.zip"
            assert perfiles.exportar(zipf) == 1
        else:  # otra "computadora": se importa y la imagen viaja
            assert perfiles.importar(zipf) == ["Rifa 1"]
            assert Path(perfiles.cargar("Rifa 1")["fondo"]).exists()
            assert perfiles.cargar("Rifa 1")["layout"]["qr"] == LAYOUT_DEFAULT["qr"]
    perfiles.BASE, perfiles.CARPETA, perfiles.IMAGENES = real
    h = perfiles.hash_clave("gana123")
    assert perfiles.clave_correcta("gana123", h) and not perfiles.clave_correcta("otra", h)


def test_qr_en_impresion():
    from impresion import generar_html, LAYOUT_DEFAULT
    import copy, tempfile, os
    lay = copy.deepcopy(LAYOUT_DEFAULT)
    del lay["qr"]  # acomodo viejo sin QR: sigue funcionando
    bs = Motor(3, 4, 5, 4, rng=random.Random(6)).generar(F)
    salida = os.path.join(tempfile.gettempdir(), "x.html")
    generar_html(bs[:1], "fondos/verde/1_Amarillo.jpg", salida, layout=lay)
    assert 'class="qr"' not in open(salida, encoding="utf-8").read()
    lay["qr"] = {"link": "https://wa.me/528710000000", "x": 80, "y": 5, "tamano": 15}
    generar_html(bs[:1], "fondos/verde/1_Amarillo.jpg", salida, layout=lay)
    html = open(salida, encoding="utf-8").read()
    assert 'class="qr" style="left:80%;top:5%;width:15%"' in html and "image/svg+xml" in html


if __name__ == "__main__":
    for t in [test_como_plantilla_verde, test_modos, test_codigo, test_buscar, test_repetidos, test_impresion_valida_cuadros,
              test_estilos_exportar_importar_y_clave, test_qr_en_impresion]:
        t()
        print("OK", t.__name__)
