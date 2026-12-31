"""El acomodo de la plantilla (dónde va cada cosa), las medidas de la hoja y el archivo para la página web.
El dibujo de las boletas y el PDF están en dibujo.py."""
import copy
import json
import math
from pathlib import Path

from imagen import abrir, data_uri, qr_svg_uri

CAMPOS = ["codigo", "fecha", "telefono", "rifa", "caducidad"]

# Posiciones en % de la boleta. Medidas sobre el diseño de 4 cuadros (fondos/verde/1_Amarillo.jpg).
LAYOUT_DEFAULT = {
    "cajas": [[23, 17.5, 58.5, 56.5], [61, 17.5, 96.5, 56.5], [23, 58.5, 58.5, 97.5], [61, 58.5, 96.5, 97.5]],
    "campos": {"codigo": [60, 99.2], "fecha": [11, 99.2], "telefono": [8, 9.5], "rifa": None, "caducidad": None},
    "numeros": {"fuente": "Arial", "tamano": 7.0, "color": "#000000", "negrita": True},  # tamaño: % del ancho
    "textos": {"fuente": "Arial", "tamano": 2.6, "color": "#000000", "negrita": True},
    "hoja": {"margen": 0.15, "separacion": 0.08, "ancho": 0.0, "alto": 0.0,  # pulgadas; 0 = automático
             "papel": "Carta", "orientacion": "Horizontal"},
    "qr": {"link": "", "x": 82, "y": 4, "tamano": 14, "color": "#000000"},  # x, y: esquina en %; tamano: lado en % del ancho
    "estilos": {},  # letra propia de cada texto (codigo, telefono...); lo que falte se toma de "textos"
    "libres": [],   # textos escritos a mano: {"texto", "x", "y", "fuente", "tamano", "color", "negrita"}
}
PAPELES = {"Carta": (8.5, 11), "Oficio": (8.5, 13), "Legal": (8.5, 14), "A4": (8.27, 11.69)}  # pulgadas


def medida_boleta(h, columnas, filas, prop):
    """Tamaño de cada boleta en pulgadas. Lo que esté en 0 se calcula sin deformar la imagen."""
    pw, ph = PAPELES.get(h.get("papel"), PAPELES["Carta"])
    if h.get("orientacion") == "Horizontal":
        pw, ph = ph, pw
    cw = (pw - 2 * h["margen"] - (columnas - 1) * h["separacion"]) / columnas
    ch = (ph - 2 * h["margen"] - (filas - 1) * h["separacion"]) / filas
    w, al = h["ancho"], h["alto"]
    if w and not al:
        al = w / prop
    elif al and not w:
        w = al * prop
    elif not w and not al:
        w, al = (ch * prop, ch) if cw / ch > prop else (cw, cw / prop)
    return round(w, 3), round(al, 3), pw, ph


def ruta_layout(fondo) -> Path:
    return Path(fondo).with_suffix(".json")


def completar(guardado) -> dict:
    """El acomodo guardado con lo que le falte tomado del layout por defecto (acomodos viejos no traen qr)."""
    lay = copy.deepcopy(LAYOUT_DEFAULT)
    for k, v in (guardado or {}).items():
        lay[k] = {**lay[k], **v} if isinstance(lay.get(k), dict) else v
    return lay


def con_cuadros(lay, n):
    """El acomodo con un cuadro por grupo: quita los que sobran y agrega los que faltan."""
    base = LAYOUT_DEFAULT["cajas"]
    nuevos = [list(base[k]) if k < len(base) else [10, 30, 28, 80] for k in range(len(lay["cajas"]), n)]
    return {**lay, "cajas": lay["cajas"][:n] + nuevos}


def cargar_layout(fondo) -> dict:
    """Lee <fondo>.json junto a la imagen si existe; si no, usa el layout por defecto."""
    ruta = ruta_layout(fondo)
    return completar(json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None)


def guardar_layout(fondo, lay):
    ruta_layout(fondo).write_text(json.dumps(lay, ensure_ascii=False, indent=1), encoding="utf-8")


def estilo_de(lay, campo):
    """Letra de un texto impreso: la suya si la tiene, si no la general de los textos."""
    return {**lay["textos"], **(lay.get("estilos") or {}).get(campo, {})}


def plan_hoja(lay, fondo, por_hoja):
    """Cómo queda la hoja, en pulgadas: papel (ancho, alto), tamaño de cada boleta y la esquina de cada una.
    Las columnas se eligen solas: el acomodo que deja las boletas más grandes."""
    h, im = lay["hoja"], abrir(fondo)
    prop, sep, borde = im.width / im.height, h["separacion"], 2 * h["margen"]

    def con(c):
        filas = math.ceil(por_hoja / c)
        w, al, pw, ph = medida_boleta(h, c, filas, prop)
        sale = max(0, c * w + (c - 1) * sep + borde - pw) + max(0, filas * al + (filas - 1) * sep + borde - ph)
        return -round(sale, 2), w, c, filas, al, pw, ph  # con medidas a mano puede no caber: se busca lo que menos se salga

    sale, w, columnas, filas, al, pw, ph = max((con(c) for c in range(1, por_hoja + 1)), key=lambda r: r[:2])
    x0 = (pw - columnas * w - (columnas - 1) * sep) / 2
    y0 = (ph - filas * al - (filas - 1) * sep) / 2 if h.get("centrar") else h["margen"]
    return {"papel": (pw, ph), "ancho": w, "alto": al, "columnas": columnas, "filas": filas, "cabe": not sale,
            "lugares": [(x0 + (i % columnas) * (w + sep), y0 + (i // columnas) * (al + sep)) for i in range(por_hoja)]}


def fecha_archivo(boletas):
    """La fecha impresa en las boletas como dd-mm-aaaa, para nombrar carpetas y archivos."""
    from datetime import date
    f = boletas[0].get("fecha", "") if boletas else ""
    return f.replace("/", "-") or f"{date.today():%d-%m-%Y}"


def guardar_web(boletas, fondo, carpeta, config, layout=None, base=None):
    """Carpeta "<base> WEB" (base: el título y la fecha, o solo la fecha de la boleta) con un solo archivo para la página: las boletas y la plantilla
    (imagen de fondo + acomodo), para que en línea se vean igual que impresas."""
    from motor import ENCABEZADO
    lay = completar(layout) if layout else cargar_layout(fondo)
    b0 = boletas[0] if boletas else {}
    valores = {c: b0.get(c, "") for c in CAMPOS if c != "codigo"}  # iguales en toda la generación
    fecha = base or fecha_archivo(boletas)
    dest = Path(carpeta) / f"{fecha} WEB"
    dest.mkdir(exist_ok=True)
    ruta = dest / f"boletas_web {fecha}.gnb"
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump({"marca": ENCABEZADO, "config": config, "boletas": boletas,
                   "plantilla": {"fondo": data_uri(fondo), "layout": lay, "valores": valores,
                                 "qr": qr_svg_uri(lay["qr"]["link"], lay["qr"].get("color")) if lay["qr"].get("link") else ""}}, fh, ensure_ascii=False)
    return ruta
