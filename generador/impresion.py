"""Genera el documento de impresión (HTML tamaño carta) con las boletas sobre la imagen de fondo.
Abrirlo en el navegador e imprimir / "Guardar como PDF" (márgenes: ninguno, gráficos de fondo: sí)."""
import copy
import html
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

from imagen import a_png, data_uri, qr_svg_uri

CAMPOS = ["codigo", "fecha", "telefono", "rifa", "caducidad"]

# Posiciones en % de la boleta. Medidas sobre el diseño de 4 cuadros (fondos/verde/1_Amarillo.jpg).
LAYOUT_DEFAULT = {
    "cajas": [[23, 17.5, 58.5, 56.5], [61, 17.5, 96.5, 56.5], [23, 58.5, 58.5, 97.5], [61, 58.5, 96.5, 97.5]],
    "campos": {"codigo": [60, 99.2], "fecha": [11, 99.2], "telefono": [8, 9.5], "rifa": None, "caducidad": None},
    "numeros": {"fuente": "Arial", "tamano": 7.0, "color": "#000000", "negrita": True},  # tamaño: % del ancho
    "textos": {"fuente": "Arial", "tamano": 2.6, "color": "#000000", "negrita": True},
    "hoja": {"margen": 0.15, "separacion": 0.08, "ancho": 0.0, "alto": 0.0,  # pulgadas; 0 = automático
             "papel": "Carta", "orientacion": "Horizontal"},
    "qr": {"link": "", "x": 82, "y": 4, "tamano": 14},  # x, y: esquina en %; tamano: lado en % del ancho
}
PAPELES = {"Carta": (8.5, 11), "Oficio": (8.5, 13), "Legal": (8.5, 14), "A4": (8.27, 11.69)}  # pulgadas
NAVEGADORES = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Google\Chrome\Application\chrome.exe",
               r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"]


def proporcion(fondo) -> float:
    """ancho / alto de la imagen de fondo (se lee del encabezado del PNG)."""
    cab = a_png(fondo).read_bytes()[16:24]
    return int.from_bytes(cab[:4], "big") / int.from_bytes(cab[4:], "big")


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


def cargar_layout(fondo) -> dict:
    """Lee <fondo>.json junto a la imagen si existe; si no, usa el layout por defecto."""
    ruta = ruta_layout(fondo)
    return completar(json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None)


def guardar_layout(fondo, lay):
    ruta_layout(fondo).write_text(json.dumps(lay, ensure_ascii=False, indent=1), encoding="utf-8")


def _estilo(e):
    return (f"font-family:'{e['fuente']}',Arial,sans-serif;font-size:{e['tamano']}cqw;color:{e['color']};"
            f"font-weight:{'bold' if e['negrita'] else 'normal'}")


def _boleta(b, lay):
    partes = []
    for (x0, y0, x1, y1), nums in zip(lay["cajas"], b["grupos"]):
        filas = "".join(f"<div>{n}</div>" for n in nums)
        partes.append(f'<div class="caja" style="left:{x0}%;top:{y0}%;width:{x1 - x0}%;height:{y1 - y0}%">{filas}</div>')
    for campo in CAMPOS:
        pos = lay["campos"].get(campo)
        if b.get(campo) and pos:
            partes.append(f'<div class="txt" style="left:{pos[0]}%;top:{pos[1]}%">{html.escape(b[campo])}</div>')
    q = lay.get("qr") or {}
    if q.get("link"):
        partes.append(f'<div class="qr" style="left:{q["x"]}%;top:{q["y"]}%;width:{q["tamano"]}%"></div>')
    return '<div class="boleta">' + "".join(partes) + "</div>"


def generar_html(boletas, fondo, ruta_salida, columnas=2, boletas_por_hoja=4, layout=None):
    lay = completar(layout) if layout else cargar_layout(fondo)
    grupos = max((len(b["grupos"]) for b in boletas), default=0)
    if len(lay["cajas"]) < grupos:
        raise ValueError(f"La plantilla tiene {len(lay['cajas'])} cuadros y cada boleta tiene {grupos} grupos. "
                         "Agregue cuadros en el Editor de Plantilla.")
    h = lay["hoja"]
    # Las columnas se eligen solas: el acomodo que deja las boletas más grandes (el parámetro columnas se ignora).
    prop = proporcion(fondo)
    columnas = max(range(1, boletas_por_hoja + 1),
                   key=lambda c: medida_boleta(h, c, math.ceil(boletas_por_hoja / c), prop)[0])
    filas = math.ceil(boletas_por_hoja / columnas)
    w, al, pw, ph = medida_boleta(h, columnas, filas, prop)
    css = f"""
@page {{ size: {pw}in {ph}in; margin: 0 }}
body {{ margin: 0 }}
.hoja {{ width: {pw}in; height: {ph}in; display: grid; grid-template-columns: repeat({columnas}, {w}in);
  grid-template-rows: repeat({filas}, {al}in); gap: {h['separacion']}in; padding: {h['margen']}in;
  justify-content: center; align-content: start; box-sizing: border-box; break-after: page; overflow: hidden }}
.hoja:last-child {{ break-after: auto }}
.boleta {{ position: relative; container-type: size; background: url('{data_uri(fondo)}') center/100% 100% no-repeat;
  -webkit-print-color-adjust: exact; print-color-adjust: exact; overflow: hidden }}
.caja {{ position: absolute; display: flex; flex-direction: column; justify-content: space-evenly; align-items: center;
  letter-spacing: .05em; line-height: 1; {_estilo(lay['numeros'])} }}
.qr {{ position: absolute; aspect-ratio: 1; background: url("{qr_svg_uri(lay['qr']['link']) if lay['qr']['link'] else ''}") center/contain no-repeat;
  -webkit-print-color-adjust: exact; print-color-adjust: exact }}
.txt {{ position: absolute; transform: translate(-50%, -100%); white-space: nowrap; {_estilo(lay['textos'])} }}
"""
    hojas = []
    for i in range(0, len(boletas), boletas_por_hoja):
        hojas.append('<div class="hoja">' + "".join(_boleta(b, lay) for b in boletas[i:i + boletas_por_hoja]) + "</div>")
    Path(ruta_salida).write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Boletas</title><style>{css}</style>"
                                 f"</head><body>{''.join(hojas)}</body></html>", encoding="utf-8")
    return len(hojas)


def exportar_pdf(ruta_html, ruta_pdf):
    """Convierte el HTML en PDF exacto con Edge/Chrome (sin márgenes ni encabezados del navegador).
    Devuelve True si se pudo; si no hay navegador, False y queda solo el HTML."""
    exe = next((n for n in NAVEGADORES if os.path.exists(n)), None)
    if not exe:
        return False
    perfil = Path(tempfile.gettempdir()) / "generador_boletas" / "navegador"  # perfil aparte: no toca el del usuario
    r = subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={perfil}",
                        f"--print-to-pdf={Path(ruta_pdf).resolve()}", Path(ruta_html).resolve().as_uri()],
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=1800, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.returncode == 0 and Path(ruta_pdf).exists()
