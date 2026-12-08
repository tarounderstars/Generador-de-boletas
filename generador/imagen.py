"""Fondos de plantilla: acepta jpg, jpeg, png y pdf (primera página).
La conversión a PNG usa funciones que ya trae Windows (System.Drawing y Windows.Data.Pdf), sin instalar nada."""
import base64
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

TIPOS = [("Imágenes y PDF", "*.jpg *.jpeg *.png *.pdf"), ("Todos los archivos", "*.*")]
CACHE = Path(tempfile.gettempdir()) / "generador_boletas"

_PS = r"""
$ErrorActionPreference = 'Stop'
$in = $env:GB_IN; $out = $env:GB_OUT
if ($in.ToLower().EndsWith('.pdf')) {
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
} else {
  Add-Type -AssemblyName System.Drawing
  $b = [System.Drawing.Image]::FromFile($in); $b.Save($out, [System.Drawing.Imaging.ImageFormat]::Png); $b.Dispose()
}
"""


def a_png(ruta) -> Path:
    """Devuelve un PNG del fondo (el editor solo muestra PNG). Guarda la conversión en caché."""
    ruta = Path(ruta)
    ext = ruta.suffix.lower()
    if ext == ".png":
        return ruta
    if ext not in (".jpg", ".jpeg", ".pdf"):
        raise ValueError(f"Formato no soportado ({ext}). Use jpg, jpeg, png o pdf.")
    st = ruta.stat()
    clave = hashlib.sha1(f"{ruta.resolve()}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()
    out = CACHE / f"{clave}.png"
    if not out.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        cmd = base64.b64encode(_PS.encode("utf-16-le")).decode()
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", cmd],
                           env={**os.environ, "GB_IN": str(ruta.resolve()), "GB_OUT": str(out)},
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode or not out.exists():
            raise RuntimeError(f"No se pudo convertir {ruta.name}: {r.stderr.strip()[-400:]}")
    return out


def data_uri(ruta) -> str:
    """Imagen del fondo lista para meterla dentro del HTML de impresión."""
    ruta = Path(ruta)
    if ruta.suffix.lower() in (".jpg", ".jpeg"):
        return "data:image/jpeg;base64," + base64.b64encode(ruta.read_bytes()).decode()
    return "data:image/png;base64," + base64.b64encode(a_png(ruta).read_bytes()).decode()


# --- código QR (segno): contiene el enlace tal cual, así que no caduca mientras el enlace exista -------
def qr_svg_uri(link):
    """QR como SVG (vector: se imprime nítido a cualquier tamaño), con borde blanco para que se lea sobre color."""
    import segno
    return segno.make(link, error="m").svg_data_uri(border=1, light="#FFFFFF")


def qr_png_b64(link, px):
    """QR en PNG de unos px de lado, en base64 para tk.PhotoImage(data=...)."""
    import segno
    q = segno.make(link, error="m")
    return q.png_data_uri(scale=max(1, px // q.symbol_size(border=1)[0]), border=1).split(",", 1)[1]
