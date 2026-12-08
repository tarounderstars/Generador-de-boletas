"""Estilos guardados por el usuario: datos de generación + imagen + acomodo + hoja, para que las impresiones
salgan siempre iguales. Cada estilo es un archivo estilos/<nombre>.json junto al programa, con su propia copia
de la imagen en estilos/imagenes/ (así sobrevive aunque se borre la original y viaja al exportar):
{"generar": {campos del formulario}, "fondo": ruta de la imagen, "layout": igual que impresion.LAYOUT_DEFAULT}
También aquí: ajustes.json (preferencias del programa) y la contraseña."""
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
CARPETA = BASE / "estilos"
IMAGENES = CARPETA / "imagenes"


# --- ajustes del programa -----------------------------------------------------------------------------
def cargar_ajustes():
    try:
        return json.loads((BASE / "ajustes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_ajustes(ajustes):
    try:
        (BASE / "ajustes.json").write_text(json.dumps(ajustes), encoding="utf-8")
    except OSError:
        pass  # sin permiso de escritura: solo no se recuerda


def hash_clave(clave, sal=None):
    sal = sal or os.urandom(16).hex()
    return {"sal": sal, "hash": hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), 200_000).hex()}


def clave_correcta(clave, guardada):
    return hash_clave(clave, guardada["sal"])["hash"] == guardada["hash"]


# --- estilos ------------------------------------------------------------------------------------------
def _limpio(nombre):
    limpio = re.sub(r'[<>:"/\\|?*]', "", nombre).strip()
    if not limpio:
        raise ValueError("Escriba un nombre válido")
    return limpio


def _archivo(nombre):
    return CARPETA / f"{_limpio(nombre)}.json"


def listar():
    return sorted(p.stem for p in CARPETA.glob("*.json")) if CARPETA.exists() else []


def cargar(nombre):
    """El estilo con su imagen como ruta completa, o None si no existe o está dañado."""
    try:
        datos = json.loads(_archivo(nombre).read_text(encoding="utf-8"))
        fondo = Path(datos["fondo"])
        datos["fondo"] = str(fondo if fondo.is_absolute() else BASE / fondo)
        return datos
    except (OSError, ValueError, KeyError, TypeError):
        return None


def guardar(nombre, generar, fondo, layout):
    """Guarda el estilo con una copia de su imagen en estilos/imagenes/."""
    limpio = _limpio(nombre)
    fondo = Path(fondo).resolve()
    IMAGENES.mkdir(parents=True, exist_ok=True)
    copia = IMAGENES / f"{limpio}{fondo.suffix.lower()}"
    if fondo != copia.resolve():
        shutil.copyfile(fondo, copia)
    ruta = _archivo(limpio)
    ruta.write_text(json.dumps({"generar": generar, "fondo": copia.relative_to(BASE).as_posix(), "layout": layout},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    return ruta.stem


def eliminar(nombre):
    p = cargar(nombre)
    if p and Path(p["fondo"]).parent.resolve() == IMAGENES.resolve():
        Path(p["fondo"]).unlink(missing_ok=True)
    _archivo(nombre).unlink(missing_ok=True)


def exportar(destino):
    """Todos los estilos con sus imágenes en un .zip. Devuelve cuántos."""
    nombres = listar()
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for n in nombres:
            datos = json.loads(_archivo(n).read_text(encoding="utf-8"))
            fondo = Path(cargar(n)["fondo"])
            if fondo.exists():
                img = f"{n}{fondo.suffix.lower()}"
                z.write(fondo, f"imagenes/{img}")
                datos["fondo"] = f"estilos/imagenes/{img}"
            z.writestr(f"{n}.json", json.dumps(datos, ensure_ascii=False, indent=1))
    return len(nombres)


def importar(origen):
    """Copia los estilos de un .zip exportado (reemplaza los del mismo nombre). Devuelve sus nombres."""
    nombres = []
    with zipfile.ZipFile(origen) as z:
        IMAGENES.mkdir(parents=True, exist_ok=True)
        for item in z.namelist():
            nombre = Path(item).name  # solo el nombre: nada fuera de estilos/
            if item.startswith("imagenes/") and nombre:
                (IMAGENES / _limpio(nombre)).write_bytes(z.read(item))
            elif "/" not in item and nombre.lower().endswith(".json"):
                datos = json.loads(z.read(item).decode("utf-8"))
                if not {"generar", "fondo", "layout"} <= set(datos):
                    raise ValueError(f"{nombre} no es un estilo")
                _archivo(Path(nombre).stem).write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
                nombres.append(Path(nombre).stem)
    if not nombres:
        raise ValueError("El archivo no tiene estilos")
    return nombres
