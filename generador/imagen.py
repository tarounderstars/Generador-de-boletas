"""Fondos de plantilla: acepta jpg, png, webp y pdf (primera página, con lo que ya trae Windows)."""
import base64
import functools
import hashlib
import io
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

FORMATOS = (".jpg", ".jpeg", ".png", ".webp", ".pdf")
TIPOS = [("Imágenes y PDF", " ".join("*" + f for f in FORMATOS)), ("Todos los archivos", "*.*")]
CACHE = Path(tempfile.gettempdir()) / "generador_boletas"
GRANDE = 4200  # más puntos que esto por lado no se notan ni con una boleta por hoja

_PS = r"""
$ErrorActionPreference = 'Stop'
$in = $env:GB_IN; $out = $env:GB_OUT
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$m = [System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$op = $m | ? { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | select -First 1
$ac = $m | ? { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | select -First 1
function W($o, $t) { $k = $op.MakeGenericMethod($t).Invoke($null, @($o)); $k.Wait(-1) | Out-Null; $k.Result }
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFolder, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$f = W ([Windows.Storage.StorageFile]::GetFileFromPathAsync($in)) ([Windows.Storage.StorageFile])
$d = W ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($f)) ([Windows.Data.Pdf.PdfDocument])
$p = $d.GetPage(0)
$o = New-Object Windows.Data.Pdf.PdfPageRenderOptions
$o.DestinationWidth = 1600
$dir = W ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync((Split-Path $out))) ([Windows.Storage.StorageFolder])
$of = W ($dir.CreateFileAsync((Split-Path $out -Leaf), [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
$s = W ($of.OpenAsync([Windows.Storage.FileAccessMode]::ReadWrite)) ([Windows.Storage.Streams.IRandomAccessStream])
$t = $ac.Invoke($null, @($p.RenderToStreamAsync($s, $o))); $t.Wait(-1) | Out-Null
$s.Dispose(); $p.Dispose()
"""


def _pdf_a_png(ruta) -> Path:
    """La primera página de un PDF como PNG. Guarda la conversión en caché."""
    st = ruta.stat()
    clave = hashlib.sha1(f"{ruta.resolve()}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()
    out = CACHE / f"{clave}.png"
    if not out.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        cmd = base64.b64encode(_PS.encode("utf-16-le")).decode()
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", cmd],
                           env={**os.environ, "GB_IN": str(ruta.resolve()), "GB_OUT": str(out)},
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode or not out.exists():
            raise ValueError(f"No se pudo abrir {ruta.name}: {r.stderr.strip()[-300:]}")
    return out


@functools.lru_cache(maxsize=4)
def _abrir(ruta, fecha):
    ruta = Path(ruta)
    if ruta.suffix.lower() not in FORMATOS:
        raise ValueError(f"No se puede usar {ruta.name}. La imagen debe ser jpg, png, webp o pdf")
    try:
        with Image.open(_pdf_a_png(ruta) if ruta.suffix.lower() == ".pdf" else ruta) as original:
            im = ImageOps.exif_transpose(original)  # fotos de celular: derechas, como las muestra cualquier visor
            perfil = original.info.get("icc_profile")
            if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
                im = im.convert("RGBA")
                blanco = Image.new("RGB", im.size, "white")
                blanco.paste(im, mask=im.getchannel("A"))
                im = blanco
            elif perfil and im.mode == "RGB":
                im = _a_srgb(im, perfil)
            if max(im.size) > GRANDE:  # una foto de 12,000 puntos no imprime mejor y llena la memoria
                im = im.copy()
                im.thumbnail((GRANDE, GRANDE), Image.LANCZOS)
            return im.convert("RGB")
    except (OSError, SyntaxError, Image.DecompressionBombError) as ex:
        raise ValueError(f"No se pudo abrir {ruta.name}. El archivo está dañado o no es una imagen") from ex


def _a_srgb(im, perfil):
    """Fotos con otro perfil de color (iPhone): sus colores como se ven en pantalla."""
    try:
        if _es_srgb(perfil):
            return im
        return ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(perfil)), ImageCms.createProfile("sRGB"))
    except (ImageCms.PyCMSError, OSError):
        return im


def congelar(ruta):
    """Copia temporal de la imagen, para que una impresión en cola salga bien aunque mientras se mueva o se borre el estilo."""
    ruta = Path(ruta)
    st = ruta.stat()
    copia = CACHE / f"fondo {hashlib.sha1(f'{ruta.resolve()}|{st.st_mtime_ns}|{st.st_size}'.encode()).hexdigest()[:20]}{ruta.suffix.lower()}"
    if not copia.exists() or copia.stat().st_size != st.st_size:
        CACHE.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ruta, copia)
    os.utime(copia)
    return str(copia)


def limpiar_cache(dias=10):
    """Borra las copias temporales que ya no se han usado."""
    limite = time.time() - dias * 86400
    for f in CACHE.glob("*.*") if CACHE.is_dir() else []:
        try:
            if f.is_file() and f.stat().st_mtime < limite:
                f.unlink()
        except OSError:
            pass


def _es_srgb(perfil):
    return not perfil or "srgb" in ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(perfil))).lower()


def jpg_directo(ruta):
    """El jpg tal cual para el PDF, sin volver a guardarlo; None si hubo que enderezarlo, achicarlo o corregir su color."""
    if Path(ruta).suffix.lower() not in (".jpg", ".jpeg"):
        return None
    with Image.open(ruta) as im:
        if im.format != "JPEG" or im.mode not in ("RGB", "L") or im.getexif().get(0x0112, 1) != 1 or max(im.size) > GRANDE or not _es_srgb(im.info.get("icc_profile")):
            return None
        return ("/DeviceRGB" if im.mode == "RGB" else "/DeviceGray"), Path(ruta).read_bytes()


def abrir(ruta) -> Image.Image:
    """El fondo listo para dibujar: derecho, en RGB y con blanco donde era transparente. No modificar: es compartido."""
    return _abrir(str(ruta), os.stat(ruta).st_mtime_ns)


def data_uri(ruta) -> str:
    """Imagen del fondo lista para meterla en el archivo de la página web."""
    ruta = Path(ruta)
    tipo = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png"}.get(ruta.suffix.lower())
    if tipo:
        datos = ruta.read_bytes()
    else:
        buf = io.BytesIO()
        abrir(ruta).save(buf, "PNG")
        tipo, datos = "png", buf.getvalue()
    return f"data:image/{tipo};base64," + base64.b64encode(datos).decode()


# --- código QR (segno): contiene el enlace tal cual, así que no caduca mientras el enlace exista -------
def qr_svg_uri(link, color=None):
    """QR como SVG (vector: se imprime nítido a cualquier tamaño), con borde blanco para que se lea sobre color."""
    import segno
    return segno.make(link, error="m").svg_data_uri(border=1, light="#FFFFFF", dark=color or "#000000")
