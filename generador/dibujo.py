"""Dibuja las boletas. Un solo cálculo de lugares sirve para la pantalla (editor y vista previa) y para el PDF, así que
lo que se ve es lo que se imprime. Las letras se le piden a Windows, con cualquier fuente que tenga instalada.

Las medidas de letra siguen las mismas reglas que la página web (números centrados en su renglón, textos apoyados en su
punto con renglón de 1.15), para que la boleta en línea también quede igual."""
import ctypes
import functools
import io
import os
import struct
import zlib
from ctypes import wintypes
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from imagen import abrir, jpg_directo
from impresion import CAMPOS, completar, estilo_de, plan_hoja

GRUESO = 1 / 24  # negrita hecha a mano (letras sin versión negrita): grueso del borde, en proporción a la letra
PRIVADO = 0xF0000  # los dibujos de la letra se piden por su número interno: carácter = PRIVADO + número
RESPALDO = "Segoe UI Symbol"  # signos que la letra elegida no trae (★, ☎, ♣...)

# --- letras de Windows ----------------------------------------------------------------------------------
_g = ctypes.WinDLL("gdi32")
_P = ctypes.c_void_p
_g.CreateCompatibleDC.argtypes, _g.CreateCompatibleDC.restype = [_P], _P
_g.CreateFontW.argtypes, _g.CreateFontW.restype = [ctypes.c_int] * 5 + [wintypes.DWORD] * 8 + [wintypes.LPCWSTR], _P
_g.SelectObject.argtypes, _g.SelectObject.restype = [_P, _P], _P
_g.DeleteObject.argtypes = _g.DeleteDC.argtypes = [_P]
_g.GetFontData.argtypes, _g.GetFontData.restype = [_P, wintypes.DWORD, wintypes.DWORD, _P, wintypes.DWORD], wintypes.DWORD


def _tablas(familia, negrita):
    """Las partes del archivo de la letra que Windows usaría para esa familia: {nombre de la tabla: bytes}."""
    dc = _g.CreateCompatibleDC(None)
    letra = _g.CreateFontW(-1000, 0, 0, 0, 700 if negrita else 400, 0, 0, 0, 1, 8, 0, 0, 0, familia[:31])
    antes = _g.SelectObject(dc, letra)
    res = {}
    try:
        for t in (b"head", b"hhea", b"maxp", b"hmtx", b"cmap", b"OS/2", b"loca", b"glyf", b"CFF "):
            clave = int.from_bytes(t, "little")
            n = _g.GetFontData(dc, clave, 0, None, 0)
            if n not in (0, 0xFFFFFFFF):
                buf = ctypes.create_string_buffer(n)
                _g.GetFontData(dc, clave, 0, buf, n)
                res[t] = buf.raw
    finally:
        _g.SelectObject(dc, antes)
        _g.DeleteObject(letra)
        _g.DeleteDC(dc)
    return res


def _leer_cmap(t):
    """{código del carácter: número de dibujo} de la tabla cmap (formatos 4 y 12, los que usan las letras de Windows)."""
    tablas = {struct.unpack_from(">HH", t, 4 + 8 * i): struct.unpack_from(">I", t, 8 + 8 * i)[0]
              for i in range(struct.unpack_from(">H", t, 2)[0])}
    clave = next((k for k in ((3, 10), (0, 6), (0, 4), (3, 1), (0, 3), (3, 0)) if k in tablas), None)
    if clave is None:
        return {}
    o, res = tablas[clave], {}
    formato = struct.unpack_from(">H", t, o)[0]
    if formato == 12:
        for i in range(struct.unpack_from(">I", t, o + 12)[0]):
            ini, fin, g = struct.unpack_from(">III", t, o + 16 + 12 * i)
            res.update((c, g + c - ini) for c in range(ini, fin + 1))
    elif formato == 4:
        n = struct.unpack_from(">H", t, o + 6)[0] // 2
        lista = lambda pos, f: struct.unpack_from(f">{n}{f}", t, pos)
        fines, inicios = lista(o + 14, "H"), lista(o + 16 + 2 * n, "H")
        deltas, saltos = lista(o + 16 + 4 * n, "h"), lista(o + 16 + 6 * n, "H")
        for i in range(n):
            for c in range(inicios[i], min(fines[i], 0xFFFE) + 1):
                g = c
                if saltos[i]:
                    p = o + 16 + 6 * n + 2 * i + saltos[i] + 2 * (c - inicios[i])
                    g = struct.unpack_from(">H", t, p)[0] if p + 2 <= len(t) else 0
                if g:
                    res[c] = (g + deltas[i]) & 0xFFFF
    if clave == (3, 0):  # letras de puros símbolos (Wingdings): sus dibujos están en F000 + letra
        res.update({c - 0xF000: g for c, g in list(res.items()) if 0xF000 <= c <= 0xF0FF})
    return {c: g for c, g in res.items() if g}


def _archivo(tablas):
    """Arma un archivo de letra (TTF u OTF) con esas tablas."""
    tablas = sorted(tablas.items())
    n, k = len(tablas), len(tablas).bit_length() - 1
    cab = struct.pack(">4sHHHH", b"OTTO" if any(t == b"CFF " for t, _ in tablas) else b"\0\1\0\0", n, 16 << k, k, 16 * n - (16 << k))
    pos, cuerpo = 12 + 16 * n, b""
    for nombre, datos in tablas:
        relleno = datos + b"\0" * (-len(datos) % 4)
        cab += struct.pack(">4sIII", nombre, sum(struct.unpack(f">{len(relleno) // 4}I", relleno)) & 0xFFFFFFFF, pos + len(cuerpo), len(datos))
        cuerpo += relleno
    return cab + cuerpo


class Fuente:
    """Una letra con sus medidas (en proporción a su tamaño) y sus dibujos sin ajustes a pixeles, para que la forma y el
    lugar sean exactos a cualquier tamaño."""

    def __init__(self, familia, negrita):
        t = _tablas(familia, negrita)
        if b"cmap" not in t or not (b"glyf" in t or b"CFF " in t):
            raise ValueError(f"La letra \"{familia}\" no se puede imprimir")
        self.em = struct.unpack_from(">H", t[b"head"], 18)[0]
        self.caja = [v * 1000 // self.em for v in struct.unpack_from(">4h", t[b"head"], 36)]
        self.num = struct.unpack_from(">H", t[b"maxp"], 4)[0]
        self.anchos_n = struct.unpack_from(">H", t[b"hhea"], 34)[0]
        self._anchos = struct.unpack_from(">" + "Hh" * self.anchos_n, t[b"hmtx"])[::2]
        self.mapa = _leer_cmap(t[b"cmap"])
        sube, baja = struct.unpack_from(">hh", t[b"hhea"], 4)
        peso = 400
        if len(t.get(b"OS/2", b"")) >= 78:
            os2 = t[b"OS/2"]
            peso = struct.unpack_from(">H", os2, 4)[0]
            tipo = struct.unpack_from(">H", os2, 62)[0] & 128  # la letra pide usar sus medidas tipográficas
            sube, baja = struct.unpack_from(">hh", os2, 68) if tipo else struct.unpack_from(">HH", os2, 74)
        self.sube, self.baja = sube / self.em, abs(baja) / self.em
        self.hecha = negrita and peso < 600  # no hay versión negrita: se engorda con un borde
        # medidas fraccionarias y sin las instrucciones que mueven la letra al pixel más cercano
        head = bytearray(t[b"head"])
        head[17] &= 0xF7
        self._t = {**t, b"head": bytes(head)}
        self._t.pop(b"OS/2", None)
        self._t.pop(b"cmap")
        if b"glyf" in t:
            self._t[b"maxp"] = t[b"maxp"][:26] + b"\0\1" + t[b"maxp"][28:]  # "trae instrucciones": evita el ajuste automático
        self._pil = {}

    def _dibujos(self, solo=None):
        """glyf y loca sin instrucciones; con solo=, nada más esos dibujos (y las piezas que usan)."""
        t, corto = self._t, struct.unpack_from(">h", self._t[b"head"], 50)[0] == 0
        loca = struct.unpack_from(f">{self.num + 1}{'H' if corto else 'I'}", t[b"loca"])
        loca = [v * 2 for v in loca] if corto else loca
        glyf, pend, listos = t[b"glyf"], list(range(self.num) if solo is None else solo), {}
        while pend:
            g = pend.pop()
            if g in listos or g >= self.num:
                continue
            d = glyf[loca[g]:loca[g + 1]]
            if len(d) < 12:
                listos[g] = b""
                continue
            trazos = struct.unpack_from(">h", d)[0]
            if trazos >= 0:
                p = 10 + 2 * trazos
                d = d[:p] + b"\0\0" + d[p + 2 + struct.unpack_from(">H", d, p)[0]:]
            else:  # dibujo armado con otros (á = a + acento)
                p, sigue, d = 10, True, bytearray(d)
                while sigue:
                    marcas, pieza = struct.unpack_from(">HH", d, p)
                    struct.pack_into(">H", d, p, marcas & ~0x100)
                    pend.append(pieza)
                    p += 4 + (4 if marcas & 1 else 2) + (2 if marcas & 8 else 4 if marcas & 0x40 else 8 if marcas & 0x80 else 0)
                    sigue = marcas & 0x20
                d = bytes(d[:p])
            listos[g] = d + b"\0" * (-len(d) % 4)
        lugares, partes, n = [0], [], 0
        for g in range(self.num):
            d = listos.get(g, b"")
            partes.append(d)
            n += len(d)
            lugares.append(n)
        return {b"glyf": b"".join(partes) or b"\0" * 4, b"loca": struct.pack(f">{self.num + 1}I", *lugares)}

    def _tablas_limpias(self, solo=None):
        t = dict(self._t)
        if b"glyf" in t:
            t.update(self._dibujos(solo))
            t[b"head"] = t[b"head"][:50] + b"\0\1" + t[b"head"][52:]
        return t

    @functools.cached_property
    def _para_pantalla(self):
        cmap = struct.pack(">HH HHI HHIII III", 0, 1, 3, 10, 12, 12, 0, 28, 0, 1, PRIVADO, PRIVADO + self.num - 1, 0)
        return _archivo({**self._tablas_limpias(), b"cmap": cmap})

    def pil(self, tam):
        """La letra para Pillow a ese tamaño en pixeles (acepta fracciones)."""
        tam = max(1, round(tam * 8) / 8)
        if tam not in self._pil:
            if len(self._pil) > 60:
                self._pil.clear()
            self._pil[tam] = ImageFont.truetype(io.BytesIO(self._para_pantalla), tam, layout_engine=ImageFont.Layout.BASIC)
        return self._pil[tam]

    def ancho(self, g):
        return self._anchos[min(g, self.anchos_n - 1)] / self.em

    def para_pdf(self, usados):
        """(clase de letra, bytes) con solo los dibujos usados."""
        if b"glyf" in self._t:
            return "TrueType", _archivo(self._tablas_limpias(usados))
        return "CFF", self._t[b"CFF "]


@functools.lru_cache(maxsize=64)
def fuente(familia, negrita=False) -> Fuente:
    try:
        return Fuente(familia, negrita)
    except (ValueError, struct.error, IndexError):
        return Fuente("Arial", negrita)


@functools.lru_cache(maxsize=4096)
def tramos(familia, negrita, texto):
    """El texto convertido en dibujos: ([(fuente, [números de dibujo])], ancho total en proporción a la letra)."""
    propia, res, ancho = fuente(familia, negrita), [], 0
    for c in texto:
        f, g = propia, propia.mapa.get(ord(c))
        if g is None:
            f = fuente(RESPALDO, negrita)
            g = f.mapa.get(ord(c))
            if g is None:
                continue  # ninguna letra trae ese signo: no se imprime (y en pantalla tampoco se ve)
        if not res or res[-1][0] is not f:
            res.append((f, []))
        res[-1][1].append(g)
        ancho += f.ancho(g)
    return res, ancho


# --- dónde va cada cosa ----------------------------------------------------------------------------------
def textos(b, lay, W, H, cuales="todos"):
    """Cada texto de la boleta b como (estilo, texto, centro x, línea base y), en las unidades de W y H.
    cuales: "todos", "fijos" (iguales en toda la generación) o "propios" (los números y el código de cada boleta)."""
    if cuales != "fijos":
        est = lay["numeros"]
        f = fuente(est["fuente"], est["negrita"])
        baja = (f.sube - f.baja) / 2 * est["tamano"] * W / 100
        for (x0, y0, x1, y1), nums in zip(lay["cajas"], b["grupos"]):
            for j, n in enumerate(nums):  # cada número centrado en (j+1)/(n+1) del cuadro
                yield est, n, (x0 + x1) / 200 * W, (y0 + (j + 1) * (y1 - y0) / (len(nums) + 1)) / 100 * H + baja
    puestos = []
    for c in CAMPOS:
        pos = lay["campos"].get(c)
        if pos and b.get(c) and cuales in ("todos", "propios" if c == "codigo" else "fijos"):
            puestos.append((estilo_de(lay, c), b[c], *pos))
    if cuales != "propios":
        puestos += [({**lay["textos"], **t}, t["texto"], t["x"], t["y"]) for t in lay.get("libres") or [] if t.get("texto")]
    for est, texto, x, y in puestos:
        yield est, texto, x / 100 * W, y / 100 * H - sobre_base(est) * W / 100


def sobre_base(est):
    """Del punto donde se apoya un texto a su línea base, en % del ancho de la boleta."""
    f = fuente(est["fuente"], est["negrita"])
    return (1.15 - f.sube + f.baja) / 2 * est["tamano"]


def medida(est, texto, W):
    """(ancho, alto) que ocupa un texto; sirve para marcarlo y tomarlo con el mouse."""
    return max(tramos(est["fuente"], est["negrita"], texto)[1], .3) * est["tamano"] * W / 100, 1.15 * est["tamano"] * W / 100


# --- en pantalla -------------------------------------------------------------------------------------------
def escribir(lienzo, est, texto, xc, base, W):
    """Pone un texto en una imagen (lienzo: ImageDraw), dibujo por dibujo en su lugar exacto."""
    tam = est["tamano"] * W / 100
    if tam < 1:
        return
    partes, ancho = tramos(est["fuente"], est["negrita"], texto)
    x = xc - ancho * tam / 2
    for f, dibujos in partes:
        letra, borde = f.pil(tam), tam * GRUESO / 2 if f.hecha else 0
        for g in dibujos:
            lienzo.text((x, base), chr(PRIVADO + g), font=letra, fill=est["color"], anchor="ls", stroke_width=borde)
            x += f.ancho(g) * tam


@functools.lru_cache(maxsize=16)
def qr_imagen(link, color="#000000", px=16):
    """El QR con su borde blanco; px: pixeles por cuadrito."""
    import segno
    filas = segno.make(link, error="m").matrix
    n = len(filas) + 2
    im = Image.new("P", (n, n), 0)
    im.putpalette([255, 255, 255, *bytes.fromhex((color or "#000000").lstrip("#"))])
    for y, fila in enumerate(filas):
        for x, v in enumerate(fila):
            if v:
                im.putpixel((x + 1, y + 1), 1)
    return im.resize((n * px, n * px), Image.NEAREST)


@functools.lru_cache(maxsize=6)
def _fondo_a(ruta, fecha, W, H):
    return abrir(ruta).resize((W, H), Image.LANCZOS)


def fondo_a(ruta, W, H):
    """El fondo a ese tamaño. Se recuerda para no volver a calcularlo mientras se mueve algo."""
    return _fondo_a(str(ruta), os.stat(ruta).st_mtime_ns, W, H)


def dibujar(b, lay, fondo, W, H, cuales="todos", base=None):
    """La boleta b como imagen de W x H. base: imagen ya dibujada con lo fijo."""
    im = (base or fondo_a(fondo, W, H)).copy()
    q = lay["qr"]
    if q.get("link") and cuales != "propios":
        s = max(1, round(q["tamano"] * W / 100))
        im.paste(qr_imagen(q["link"], q.get("color")).convert("RGB").resize((s, s), Image.BOX), (round(q["x"] * W / 100), round(q["y"] * H / 100)))
    d = ImageDraw.Draw(im)
    for est, texto, x, y in textos(b, lay, W, H, cuales):
        escribir(d, est, texto, x, y, W)
    return im


def dibujar_hoja(boletas, lay, fondo, por_hoja, escala):
    """La hoja como saldrá de la impresora. escala: pixeles por pulgada."""
    p = plan_hoja(lay, fondo, por_hoja)
    hoja = Image.new("RGB", (round(p["papel"][0] * escala), round(p["papel"][1] * escala)), "white")
    W, H = max(8, round(p["ancho"] * escala)), max(8, round(p["alto"] * escala))
    base = dibujar(boletas[0], lay, fondo, W, H, "fijos") if boletas else None
    for b, (x, y) in zip(boletas, p["lugares"]):
        hoja.paste(dibujar(b, lay, fondo, W, H, "propios", base), (round(x * escala), round(y * escala)))
    return hoja


# --- en PDF ------------------------------------------------------------------------------------------------
def _color(c):
    return " ".join(f"{v / 255:.3f}".rstrip("0").rstrip(".") for v in bytes.fromhex(c.lstrip("#")))


def _imagen_pdf(fondo):
    """El fondo para el PDF sin perder calidad: el jpg tal cual y lo demás comprimido como PNG."""
    im, directo = abrir(fondo), jpg_directo(fondo)
    if directo:
        return im.size, directo[0], "/DCTDecode", "", directo[1]
    buf = io.BytesIO()
    im.save(buf, "PNG")
    png, p, datos = buf.getvalue(), 8, []
    while p < len(png):
        n, tipo = struct.unpack_from(">I4s", png, p)
        if tipo == b"IDAT":
            datos.append(png[p + 8:p + 8 + n])
        p += 12 + n
    return im.size, "/DeviceRGB", "/FlateDecode", f"/DecodeParms<</Predictor 15/Colors 3/BitsPerComponent 8/Columns {im.width}>>", b"".join(datos)


class _Pdf:
    """Escritor mínimo de PDF: objetos numerados que se van guardando al archivo."""

    def __init__(self, fh):
        self.fh, self.lugares, self.n = fh, {}, 0
        self.fh.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")

    def apartar(self):
        self.n += 1
        return self.n

    def poner(self, texto, datos=None, comprimir=True, num=None):
        num = num or self.apartar()
        self.lugares[num] = self.fh.tell()
        if datos is not None and comprimir:
            datos, texto = zlib.compress(datos, 6), texto + "/Filter/FlateDecode"
        if datos is None:
            self.fh.write(f"{num} 0 obj\n{texto}\nendobj\n".encode("latin-1"))
        else:
            self.fh.write(f"{num} 0 obj\n<<{texto}/Length {len(datos)}>>\nstream\n".encode("latin-1") + datos + b"\nendstream\nendobj\n")
        return num

    def cerrar(self, raiz, info):
        inicio = self.fh.tell()
        self.fh.write(f"xref\n0 {self.n + 1}\n0000000000 65535 f \n".encode())
        self.fh.write("".join(f"{self.lugares[i]:010d} 00000 n \n" for i in range(1, self.n + 1)).encode())
        self.fh.write(f"trailer\n<</Size {self.n + 1}/Root {raiz} 0 R/Info {info} 0 R>>\nstartxref\n{inicio}\n%%EOF\n".encode())


def _u16(texto):
    return "<FEFF" + texto.encode("utf-16-be").hex().upper() + ">"


class _Letras:
    """Las letras que va usando el PDF: su nombre (/L0, /L1...) y los dibujos que hacen falta."""

    def __init__(self):
        self.nombres, self.usados = {}, {}

    def escribir(self, est, texto, xc, base, W):
        """Instrucciones para poner un texto (dentro de BT ... ET). xc, base: en puntos desde la esquina de abajo."""
        tam = est["tamano"] * W / 100
        partes, ancho = tramos(est["fuente"], est["negrita"], texto)
        x, sal = xc - ancho * tam / 2, []
        for f, dibujos in partes:
            nombre = self.nombres.setdefault(f, f"/L{len(self.nombres)}")
            self.usados.setdefault(f, set()).update(dibujos)
            borde = f"2 Tr {tam * GRUESO:.3f} w {_color(est['color'])} RG " if f.hecha else "0 Tr "
            sal.append(f"{nombre} {tam:.3f} Tf {_color(est['color'])} rg {borde}1 0 0 1 {x:.3f} {base:.3f} Tm<{''.join(f'{g:04X}' for g in dibujos)}>Tj")
            x += sum(f.ancho(g) for g in dibujos) * tam
        return "\n".join(sal)

    def guardar(self, pdf, num):
        """Mete las letras al PDF en el objeto num, que es el diccionario de letras."""
        refs = []
        for f, nombre in self.nombres.items():
            usados = sorted(self.usados[f])
            clase, datos = f.para_pdf(usados)
            propio = f"BOLETA+Letra{nombre[2:]}"
            if clase == "TrueType":
                archivo = f"/FontFile2 {pdf.poner(f'/Length1 {len(datos)}', datos)} 0 R"
                tipo = "/Subtype/CIDFontType2/CIDToGIDMap/Identity"
            else:
                archivo = f"/FontFile3 {pdf.poner('/Subtype/CIDFontType0C', datos)} 0 R"
                tipo = "/Subtype/CIDFontType0"
            desc = pdf.poner(f"<</Type/FontDescriptor/FontName/{propio}/Flags 4/FontBBox[{' '.join(map(str, f.caja))}]/ItalicAngle 0"
                             f"/Ascent {f.sube * 1000:.0f}/Descent {-f.baja * 1000:.0f}/CapHeight 700/StemV 80{archivo}>>")
            anchos = "".join(f"{g}[{f.ancho(g) * 1000:.2f}]" for g in usados)
            hija = pdf.poner(f"<</Type/Font{tipo}/BaseFont/{propio}/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>"
                             f"/FontDescriptor {desc} 0 R/DW 0/W[{anchos}]>>")
            letra = {g: c for c, g in sorted(f.mapa.items(), reverse=True)}  # para buscar y copiar texto en el PDF
            pares = [f"<{g:04X}><{chr(letra[g]).encode('utf-16-be').hex().upper()}>" for g in usados if g in letra]
            cmap = ("/CIDInit/ProcSet findresource begin 12 dict begin begincmap/CIDSystemInfo<</Registry(Adobe)/Ordering(UCS)/Supplement 0>>def"
                    "/CMapName/Adobe-Identity-UCS def/CMapType 2 def 1 begincodespacerange<0000><FFFF>endcodespacerange\n"
                    + "".join(f"{len(pares[i:i + 100])} beginbfchar\n" + "\n".join(pares[i:i + 100]) + "\nendbfchar\n" for i in range(0, len(pares), 100))
                    + "endcmap CMapName currentdict/CMap defineresource pop end end")
            a_texto = pdf.poner("", cmap.encode())
            refs.append(f"{nombre} {pdf.poner(f'<</Type/Font/Subtype/Type0/BaseFont/{propio}/Encoding/Identity-H/DescendantFonts[{hija} 0 R]/ToUnicode {a_texto} 0 R>>')} 0 R")
        pdf.poner(f"<<{''.join(refs)}>>", num=num)


def escribir_pdf(ruta, boletas, fondo, layout, por_hoja, avance=None):
    """El PDF listo para imprimir. avance(hechas, total) se llama en cada hoja. Devuelve cuántas hojas son.
    Se escribe aparte y se cambia al final: si algo falla no queda un PDF a medias."""
    lay = completar(layout)
    grupos = max((len(b["grupos"]) for b in boletas), default=0)
    if not grupos:
        raise ValueError("No hay boletas que imprimir")
    if len(lay["cajas"]) < grupos:
        raise ValueError(f"La plantilla tiene {len(lay['cajas'])} cuadros y cada boleta tiene {grupos} grupos. Agregue cuadros en la plantilla.")
    p = plan_hoja(lay, fondo, por_hoja)
    pw, ph, W, H = (v * 72 for v in (*p["papel"], p["ancho"], p["alto"]))
    lugares = [(x * 72, ph - y * 72 - H) for x, y in p["lugares"]]
    hojas = [boletas[i:i + por_hoja] for i in range(0, len(boletas), por_hoja)]
    ruta = Path(ruta)
    parcial = ruta.with_name(ruta.name + ".parcial")
    try:
        with open(parcial, "wb") as fh:
            pdf, letras = _Pdf(fh), _Letras()
            raiz, arbol, d_letras = pdf.apartar(), pdf.apartar(), pdf.apartar()
            (iw, ih), espacio, filtro, extra, datos = _imagen_pdf(fondo)
            img = pdf.poner(f"/Type/XObject/Subtype/Image/Width {iw}/Height {ih}/ColorSpace{espacio}/BitsPerComponent 8/Filter{filtro}{extra}",
                            datos, comprimir=False)
            # lo que es igual en todas las boletas se guarda una sola vez y cada boleta lo repite
            recursos, fijo = f"/Fondo {img} 0 R", f"q {W:.3f} 0 0 {H:.3f} 0 0 cm /Fondo Do Q\n"
            q = lay["qr"]
            if q.get("link"):
                im = qr_imagen(q["link"], q.get("color"))
                paleta = bytes(im.getpalette()[:6]).hex()
                qr = pdf.poner(f"/Type/XObject/Subtype/Image/Width {im.width}/Height {im.height}/ColorSpace[/Indexed/DeviceRGB 1<{paleta}>]/BitsPerComponent 8",
                               im.tobytes())
                s = q["tamano"] * W / 100
                recursos += f"/QR {qr} 0 R"
                fijo += f"q {s:.3f} 0 0 {s:.3f} {q['x'] * W / 100:.3f} {H - q['y'] * H / 100 - s:.3f} cm /QR Do Q\n"
            fijo += "BT\n" + "\n".join(letras.escribir(est, t, x, H - y, W) for est, t, x, y in textos(boletas[0], lay, W, H, "fijos")) + "\nET"
            boleta = pdf.poner(f"/Type/XObject/Subtype/Form/BBox[0 0 {W:.3f} {H:.3f}]/Resources<</XObject<<{recursos}>>/Font {d_letras} 0 R>>",
                               fijo.encode())
            paginas = []
            for i, hoja in enumerate(hojas):
                c = []
                for b, (x, y) in zip(hoja, lugares):
                    c.append(f"q 1 0 0 1 {x:.3f} {y:.3f} cm 0 0 {W:.3f} {H:.3f} re W n /Boleta Do BT")
                    c += [letras.escribir(est, t, tx, H - ty, W) for est, t, tx, ty in textos(b, lay, W, H, "propios")]
                    c.append("ET Q")
                cont = pdf.poner("", "\n".join(c).encode())
                paginas.append(pdf.poner(f"<</Type/Page/Parent {arbol} 0 R/MediaBox[0 0 {pw:.2f} {ph:.2f}]/Contents {cont} 0 R"
                                         f"/Resources<</XObject<</Boleta {boleta} 0 R>>/Font {d_letras} 0 R>>>>"))
                if avance:
                    avance(i + 1, len(hojas))
            letras.guardar(pdf, d_letras)
            pdf.poner(f"<</Type/Pages/Count {len(paginas)}/Kids[{' '.join(f'{n} 0 R' for n in paginas)}]>>", num=arbol)
            # PrintScaling None: el visor ofrece "Tamaño real" sin tener que elegirlo
            pdf.poner(f"<</Type/Catalog/Pages {arbol} 0 R/ViewerPreferences<</PrintScaling/None/PickTrayByPDFSize true/DisplayDocTitle true>>>>", num=raiz)
            info = pdf.poner(f"<</Title{_u16(ruta.stem)}/Producer{_u16('Generador de boletas')}>>")
            pdf.cerrar(raiz, info)
        os.replace(parcial, ruta)
    finally:
        parcial.unlink(missing_ok=True)
    return len(hojas)
