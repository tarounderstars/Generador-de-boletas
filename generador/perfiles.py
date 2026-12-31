"""Lo que el programa guarda del usuario, junto al programa:
estilos/     cada estilo: datos de generación + acomodo + hoja, con su propia copia de la imagen en estilos/imagenes/
             (así sobrevive aunque se borre la original). Un estilo se llama "Nombre" o "Carpeta/Nombre".
             {"generar": {campos del formulario}, "fondo": ruta de la imagen, "layout": igual que impresion.LAYOUT_DEFAULT,
              "dia": día de la semana de su sorteo, 0 a 6 (si falta se toma del nombre)}
papelera/    los estilos borrados, para poder recuperarlos
ajustes.json preferencias, lo último que se escribió, carpetas, contraseña y la lista de generaciones"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from datetime import date, datetime
from pathlib import Path

import fechas
from imagen import FORMATOS

BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
CARPETA = BASE / "estilos"
IMAGENES = CARPETA / "imagenes"
PAPELERA = BASE / "papelera"
FONDOS = BASE / "fondos"


def usar_base(base):
    """Cambia dónde se guarda todo (para pruebas)."""
    global BASE, CARPETA, IMAGENES, PAPELERA, FONDOS
    BASE = Path(base)
    CARPETA, PAPELERA, FONDOS = BASE / "estilos", BASE / "papelera", BASE / "fondos"
    IMAGENES = CARPETA / "imagenes"


def _mover(de, a):
    """os.replace con paciencia: OneDrive o el antivirus pueden tener el archivo ocupado un momento."""
    for i in range(7):
        try:
            return os.replace(de, a)
        except PermissionError:
            time.sleep(.05 * (i + 1))
    os.replace(de, a)


def _escribir(ruta, datos, **kw):
    """Escribe aparte y cambia al final: si se apaga la computadora a la mitad, queda lo de antes."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nuevo = ruta.with_name(ruta.name + ".nuevo")
    nuevo.write_text(json.dumps(datos, ensure_ascii=False, **kw), encoding="utf-8")
    _mover(nuevo, ruta)


def en_espanol(ex):
    """Un error de archivos dicho en español."""
    if not isinstance(ex, OSError):
        return str(ex) or type(ex).__name__
    if isinstance(ex, PermissionError):
        return "Windows no dejó escribir ahí. Puede que el archivo esté abierto o que la carpeta sea de solo lectura"
    if isinstance(ex, FileNotFoundError):
        return "No se encontró la carpeta o el archivo. Puede que se haya movido o borrado"
    if ex.errno == 28 or getattr(ex, "winerror", 0) in (39, 112):
        return "Ya no hay espacio en el disco"
    return f"No se pudo leer o escribir el archivo (error {getattr(ex, 'winerror', None) or ex.errno})"


# --- ajustes del programa -----------------------------------------------------------------------------
def cargar_ajustes():
    try:
        return json.loads((BASE / "ajustes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_ajustes(ajustes):
    try:
        _escribir(BASE / "ajustes.json", ajustes)
    except OSError:
        pass  # sin permiso de escritura: solo no se recuerda


def hash_clave(clave, sal=None):
    sal = sal or os.urandom(16).hex()
    return {"sal": sal, "hash": hashlib.pbkdf2_hmac("sha256", clave.encode(), bytes.fromhex(sal), 200_000).hex()}


def clave_correcta(clave, guardada):
    return hash_clave(clave, guardada["sal"])["hash"] == guardada["hash"]


# --- nombres ------------------------------------------------------------------------------------------
def _limpio(nombre):
    limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", nombre).strip(" .")[:80]
    if not limpio:
        raise ValueError("Escriba un nombre")
    return limpio


def partes(nombre):
    """("Centro", "LUNES") de "Centro/LUNES"; la carpeta es "" si el estilo está suelto."""
    carpeta, _, corto = nombre.rpartition("/")
    return carpeta, corto


def unir(carpeta, corto):
    corto = _limpio(corto)
    return f"{_nombre_carpeta(carpeta)}/{corto}" if carpeta else corto


def _nombre_carpeta(nombre):
    nombre = _limpio(nombre)
    if nombre.lower() == "imagenes":
        raise ValueError("Ese nombre lo usa el programa. Elija otro")
    return nombre


def _archivo(nombre):
    return CARPETA / f"{unir(*partes(nombre))}.json"


def existe(nombre):
    return _archivo(nombre).exists()


def libre(nombre):
    """El nombre, o "nombre (2)", "nombre (3)"... si ya está ocupado."""
    n, i = nombre, 2
    while existe(n):
        n, i = f"{nombre} ({i})", i + 1
    return n


def _orden(nombre):
    """Lunes a domingo primero y en ese orden; lo demás por nombre."""
    corto = partes(nombre)[1]
    dia = fechas.dia_en(corto)
    return 9 if dia is None else dia, corto.lower()


# --- estilos ------------------------------------------------------------------------------------------
def carpetas():
    return sorted((d.name for d in CARPETA.iterdir() if d.is_dir() and d != IMAGENES), key=str.lower) if CARPETA.exists() else []


def listar(carpeta=None):
    """Los estilos de una carpeta ("" son los sueltos), o todos."""
    donde = ["", *carpetas()] if carpeta is None else [carpeta]
    return sorted((f"{c}/{p.stem}" if c else p.stem for c in donde for p in (CARPETA / c).glob("*.json")), key=_orden)


def cargar(nombre):
    """El estilo con su imagen como ruta completa, o None si no existe o está dañado."""
    try:
        datos = json.loads(_archivo(nombre).read_text(encoding="utf-8"))
        fondo = Path(datos["fondo"])
        datos["fondo"] = str(fondo if fondo.is_absolute() else BASE / fondo)
        datos["generar"], datos["layout"]  # sin esto no es un estilo
        datos.setdefault("dia", fechas.dia_en(partes(nombre)[1]))
        return datos
    except (OSError, ValueError, KeyError, TypeError):
        return None


def guardar(nombre, generar, fondo, layout, dia=None):
    """Guarda el estilo con una copia de su imagen. dia: None para dejar el que tenía (o el del nombre), -1 si no lleva."""
    carpeta, corto = partes(nombre)
    nombre = unir(carpeta, corto)
    fondo, antes = Path(fondo).resolve(), cargar(nombre)
    copia = IMAGENES / f"{nombre}{fondo.suffix.lower()}"
    copia.parent.mkdir(parents=True, exist_ok=True)
    if fondo != copia.resolve():
        shutil.copyfile(fondo, copia)
    datos = {"generar": generar, "fondo": copia.relative_to(BASE).as_posix(), "layout": layout}
    if dia is not None:
        datos["dia"] = dia if dia >= 0 else None
    elif antes and "dia" in (previo := json.loads(_archivo(nombre).read_text(encoding="utf-8"))):
        datos["dia"] = previo["dia"]
    _escribir(_archivo(nombre), datos, indent=1)
    if antes and Path(antes["fondo"]) != copia and _propia(antes["fondo"]):
        Path(antes["fondo"]).unlink(missing_ok=True)  # cambió la imagen: no dejar la copia vieja
    return nombre


def _propia(fondo):
    """¿La imagen es la copia de un estilo (y no una del usuario)?"""
    return IMAGENES.resolve() in Path(fondo).resolve().parents


def renombrar(viejo, nuevo):
    """Cambia el nombre o la carpeta del estilo y de su imagen. Devuelve el nombre nuevo."""
    nuevo = unir(*partes(nuevo))
    if not cargar(viejo):
        raise ValueError(f"No existe el estilo «{viejo}»")
    if nuevo.lower() != viejo.lower() and existe(nuevo):
        raise ValueError(f"Ya hay un estilo «{partes(nuevo)[1]}» ahí. Elija otro nombre")
    datos, fondo = json.loads(_archivo(viejo).read_text(encoding="utf-8")), Path(cargar(viejo)["fondo"])
    if _propia(fondo) and fondo.exists():
        imagen = IMAGENES / f"{nuevo}{fondo.suffix.lower()}"
        imagen.parent.mkdir(parents=True, exist_ok=True)
        _mover(fondo, imagen)
        datos["fondo"] = imagen.relative_to(BASE).as_posix()
    _archivo(nuevo).parent.mkdir(parents=True, exist_ok=True)
    _mover(_archivo(viejo), _archivo(nuevo))  # también sirve si solo cambian mayúsculas
    _escribir(_archivo(nuevo), datos, indent=1)
    return nuevo


def duplicar(nombre):
    p, nuevo = cargar(nombre), libre(nombre)
    return guardar(nuevo, p["generar"], p["fondo"], p["layout"], -1 if p["dia"] is None else p["dia"])


def crear_carpeta(nombre):
    nombre = _nombre_carpeta(nombre)
    if nombre.lower() in (c.lower() for c in carpetas()):
        raise ValueError(f"Ya hay una carpeta «{nombre}»")
    (CARPETA / nombre).mkdir(parents=True)
    return nombre


def renombrar_carpeta(vieja, nueva):
    nueva = _nombre_carpeta(nueva)
    if nueva.lower() != vieja.lower() and nueva.lower() in (c.lower() for c in carpetas()):
        raise ValueError(f"Ya hay una carpeta «{nueva}»")
    if nueva == vieja:
        return nueva
    if nueva.lower() == vieja.lower():  # solo cambian mayúsculas: se renombra el directorio y se corrigen las rutas
        for d in (CARPETA, IMAGENES):
            if (d / vieja).is_dir():
                _mover(d / vieja, d / nueva)
        for n in listar(nueva):
            datos = json.loads(_archivo(n).read_text(encoding="utf-8"))
            datos["fondo"] = datos["fondo"].replace(f"imagenes/{vieja}/", f"imagenes/{nueva}/")
            _escribir(_archivo(n), datos, indent=1)
        return nueva
    for n in listar(vieja):
        renombrar(n, unir(nueva, partes(n)[1]))
    (CARPETA / nueva).mkdir(exist_ok=True)  # por si estaba vacía
    _quitar_vacia(vieja)
    return nueva


def _quitar_vacia(carpeta):
    for d in (CARPETA / carpeta, IMAGENES / carpeta):
        try:
            d.rmdir()
        except OSError:
            pass  # tiene algo que no es un estilo: se deja


def eliminar_carpeta(carpeta):
    """Sus estilos se van a la papelera. Devuelve sus claves para poder deshacer."""
    claves = [eliminar(n) for n in listar(carpeta)]
    _quitar_vacia(carpeta)
    return claves


# --- papelera -----------------------------------------------------------------------------------------
def eliminar(nombre):
    """Manda el estilo a la papelera con su imagen. Devuelve su clave ahí."""
    p, ahora = cargar(nombre), datetime.now()
    i = 1
    while (PAPELERA / (clave := f"{ahora:%Y%m%d-%H%M%S}-{i:02d}")).exists():
        i += 1
    dentro = PAPELERA / clave
    dentro.mkdir(parents=True)
    datos = json.loads(_archivo(nombre).read_text(encoding="utf-8")) if p else {}
    if p and Path(p["fondo"]).exists():
        imagen = dentro / f"imagen{Path(p['fondo']).suffix.lower()}"
        (_mover if _propia(p["fondo"]) else shutil.copyfile)(p["fondo"], imagen)
        datos["fondo"] = imagen.name
    _escribir(dentro / "estilo.json", {**datos, "nombre": nombre, "borrado": f"{ahora:%d/%m/%Y %H:%M}"}, indent=1)
    _archivo(nombre).unlink(missing_ok=True)
    return clave


def papelera():
    """Los estilos borrados, el más reciente primero: [{"clave", "nombre", "borrado", "fondo", ...}]."""
    res = []
    for f in sorted(PAPELERA.glob("*/estilo.json"), reverse=True) if PAPELERA.exists() else []:
        try:
            datos = json.loads(f.read_text(encoding="utf-8"))
            res.append({**datos, "clave": f.parent.name, "fondo": str(f.parent / datos.get("fondo", "imagen.png"))})
        except (OSError, ValueError):
            pass
    return res


def restaurar(clave):
    """Regresa un estilo a su carpeta. Si su nombre ya está ocupado queda como "nombre (2)"."""
    datos = next((d for d in papelera() if d["clave"] == clave), None)
    if not datos or "layout" not in datos:
        raise ValueError("Ese estilo ya no está en la papelera")
    nombre = libre(datos["nombre"])
    guardar(nombre, datos["generar"], datos["fondo"], datos["layout"], None if "dia" not in datos else -1 if datos["dia"] is None else datos["dia"])
    borrar_definitivo(clave)
    return nombre


def borrar_definitivo(clave):
    if re.fullmatch(r"\d{8}-\d{6}-\d\d+", clave):  # solo claves de eliminar(): nada como ".."
        shutil.rmtree(PAPELERA / clave, ignore_errors=True)


# --- llevar todo a otra computadora ----------------------------------------------------------------------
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
    """Copia los estilos de un .zip exportado. Los que ya había con el mismo nombre se van a la papelera. Devuelve sus nombres."""
    with zipfile.ZipFile(origen) as z:
        dentro, estilos = {i for i in z.namelist() if not i.endswith("/")}, {}
        for item in dentro:
            if item.startswith("imagenes/") or not item.lower().endswith(".json"):
                continue
            datos = json.loads(z.read(item).decode("utf-8"))
            if not {"generar", "fondo", "layout"} <= set(datos):
                raise ValueError(f"{item} no es un estilo")
            c, n = partes(item[:-5])
            estilos[unir(partes(c)[1], n)] = datos  # solo carpeta y nombre: nada fuera de estilos/
        if not estilos:
            raise ValueError("El archivo no tiene estilos")
        with tempfile.TemporaryDirectory() as tmp:
            for nombre, datos in estilos.items():
                img = "imagenes/" + datos["fondo"].split("imagenes/")[-1]
                if img not in dentro:
                    raise ValueError(f"A «{nombre}» le falta su imagen")
                fondo = Path(tmp) / f"imagen{Path(img).suffix}"
                fondo.write_bytes(z.read(img))
                if existe(nombre):
                    eliminar(nombre)
                dia = datos.get("dia", "falta")
                guardar(nombre, datos["generar"], fondo, datos["layout"], None if dia == "falta" else -1 if dia is None else dia)
    return sorted(estilos)


LEEME = """Copia completa del Generador de boletas: estilos con sus carpetas, fondos, papelera, contraseña y todos los ajustes.

Para usarla en otra computadora:
1. Abra el programa allá.
2. Entre a Personalizar y luego a "Importar todo".
3. Elija esta carpeta (o el .zip). Todo queda como estaba aquí.
"""


def _carpeta_nueva(donde, nombre):
    ruta, i = Path(donde) / nombre, 2
    while ruta.exists() or Path(f"{ruta}.zip").exists():
        ruta, i = Path(donde) / f"{nombre} ({i})", i + 1
    return ruta


def exportar_todo(donde, ajustes, fondos=None, en_zip=False, nombre=None):
    """Crea en donde una carpeta (o .zip) con todo lo del usuario. Devuelve su ruta."""
    ruta = _carpeta_nueva(donde, nombre or f"Generador de boletas - mis datos ({date.today():%d-%m-%Y})")
    origenes = {"estilos": CARPETA, "papelera": PAPELERA, "fondos": Path(fondos or FONDOS)}
    if any(o.resolve() in ruta.resolve().parents for o in origenes.values()):
        raise ValueError("Elija una carpeta que no sea la de los estilos o los fondos")
    ruta.mkdir(parents=True)
    try:
        _escribir(ruta / "ajustes.json", {**ajustes, "_casa": str(Path.home())}, indent=1)
        (ruta / "LEEME.txt").write_text(LEEME, encoding="utf-8")
        for n, o in origenes.items():
            if o.is_dir():  # de los fondos solo las imágenes y sus acomodos, por si están en una carpeta con otras cosas
                shutil.copytree(o, ruta / n, ignore=_sin_otros if n == "fondos" else None)
        if en_zip:
            shutil.make_archive(str(ruta), "zip", ruta)
    except OSError:
        shutil.rmtree(ruta, ignore_errors=True)  # se llenó el disco o la memoria: no dejar una copia incompleta
        raise
    if en_zip:
        shutil.rmtree(ruta)
        return Path(f"{ruta}.zip")
    return ruta


def _sin_otros(carpeta, nombres):
    return [n for n in nombres if not (Path(carpeta) / n).is_dir() and not n.lower().endswith((*FORMATOS, ".json"))]


def _cambiar_casa(v, vieja, nueva):
    """Las rutas de C:\\Users\\<otro usuario> pasan a las de esta computadora."""
    if isinstance(v, dict):
        return {k: _cambiar_casa(x, vieja, nueva) for k, x in v.items()}
    if isinstance(v, list):
        return [_cambiar_casa(x, vieja, nueva) for x in v]
    return nueva + v[len(vieja):] if isinstance(v, str) and vieja and v.lower().startswith(vieja.lower()) else v


def importar_todo(origen, ajustes):
    """Trae una copia hecha con exportar_todo (carpeta o .zip). Antes guarda lo que había en respaldos/.
    Devuelve (ajustes nuevos, cuántos estilos quedaron, ruta del respaldo)."""
    origen = Path(origen)
    with tempfile.TemporaryDirectory() as tmp:
        if origen.is_file():
            try:
                with zipfile.ZipFile(origen) as z:
                    z.extractall(tmp)
            except zipfile.BadZipFile:
                raise ValueError("Ese archivo no es una copia del programa") from None
            origen = Path(tmp)
        raiz = next((d for d in [origen, *(x for x in origen.iterdir() if x.is_dir())] if (d / "ajustes.json").exists() and (d / "estilos").is_dir()), None)
        if not raiz:
            raise ValueError("Ahí no hay una copia del programa. Elija la carpeta «Generador de boletas - mis datos»")
        nuevos = json.loads((raiz / "ajustes.json").read_text(encoding="utf-8"))
        if raiz.resolve() == BASE.resolve():
            raise ValueError("Esa es la carpeta de este mismo programa")
        respaldo = exportar_todo(BASE / "respaldos", ajustes, nombre=f"antes de importar ({datetime.now():%d-%m-%Y %H.%M})")
        for n, destino in (("estilos", CARPETA), ("papelera", PAPELERA), ("fondos", FONDOS)):
            if (raiz / n).is_dir():
                shutil.copytree(raiz / n, destino, dirs_exist_ok=True)
    nuevos = _cambiar_casa(nuevos, nuevos.pop("_casa", ""), str(Path.home()))
    nuevos.setdefault("carpetas", {}).pop("fondos", None)  # los fondos llegaron junto al programa
    ya = {g["carpeta"] for g in nuevos.get("generaciones", [])}
    nuevos["generaciones"] = nuevos.get("generaciones", []) + [g for g in ajustes.get("generaciones", []) if g["carpeta"] not in ya]
    guardar_ajustes(nuevos)
    return nuevos, len(listar()), respaldo
