"""Las impresiones: qué archivos lleva cada una y la cola que las hace una por una en segundo plano, con su avance del 0
al 100 %. Aquí no se toca la ventana: ella solo mira el avance.

Cada generación queda así:   03-01-2027/  generacion, sobrantes, impresion (PDF)
                             03-01-2027/03-01-2027 WEB/  el archivo para la página
                             03-01-2027/mezclada 1 (03-01-2027)/  lo mismo, con los números revueltos"""
import math
import random
import re
import sys
import threading
from pathlib import Path
from queue import SimpleQueue

from dibujo import escribir_pdf
from imagen import congelar
from impresion import completar, guardar_web
from perfiles import en_espanol
from motor import (Motor, cargar_generacion, generar_codigo, guardar_generacion, guardar_sobrantes, mezclar, revisar_mezcla)

DATOS = ("telefono", "rifa", "caducidad")
MAX_COPIAS = 10  # cada copia se compara con todas las anteriores: más tardarían demasiado


class Cancelado(Exception):
    pass


class Trabajo:
    """Una impresión de la cola. hacer(trabajo) corre en otro hilo."""

    def __init__(self, nombre, tipo, carpeta, boletas, por_hoja, hacer, dentro_de=None):
        self.dentro_de = dentro_de  # carpeta de su generación, si también la creó el programa
        self.nombre, self.tipo, self.carpeta, self.boletas, self.por_hoja, self.hacer = nombre, tipo, Path(carpeta), boletas, por_hoja, hacer
        self.pct, self.paso, self.estado, self.error, self.cancelar = 0, "En espera", "espera", "", False
        self.archivos = {}  # {"gnb": ruta, "pdf": ruta, "web": ruta}
        self.resultado = None  # (boletas, config) para buscar números sin volver a abrir el archivo
        self.revision = ""

    @property
    def hojas(self):
        return math.ceil(self.boletas / self.por_hoja)

    def tramo(self, paso, desde, hasta):
        """Empieza un paso que lleva el avance de desde a hasta. Devuelve la función avance(hechas, total)."""
        self.paso, self.pct = paso, desde

        def avance(i, total):
            if self.cancelar:
                raise Cancelado
            self.pct = desde + (hasta - desde) * i / max(1, total)
        avance(0, 1)
        return avance


class Cola:
    def __init__(self):
        self.lista, self.terminados, self._pendientes, self._hilo = [], SimpleQueue(), SimpleQueue(), None

    def agregar(self, trabajos):
        self.lista += trabajos
        for t in trabajos:
            self._pendientes.put(t)
        if not self._hilo:
            self._hilo = threading.Thread(target=self._correr, daemon=True)
            self._hilo.start()

    def _correr(self):
        while True:
            t = self._pendientes.get()
            t.estado = "haciendo"
            sys.setswitchinterval(.0002)  # la ventana y este hilo se turnan más seguido: sin esto se traba mientras trabaja
            try:
                if t.cancelar:
                    raise Cancelado
                t.hacer(t)
                t.pct, t.estado = 100, "listo"
            except Cancelado:
                t.estado = "cancelado"
            except Exception as ex:  # lo que sea se le dice al usuario; la cola sigue con las demás
                t.estado, t.error = "error", en_espanol(ex)
            if t.estado != "listo":
                _limpiar(t)
            sys.setswitchinterval(.005)
            self.terminados.put(t)

    def recoger(self):
        """Saca de la lista los que ya terminaron."""
        hechos = []
        while not self.terminados.empty():
            t = self.terminados.get()
            self.lista.remove(t)
            hechos.append(t)
        return hechos


def _limpiar(t):
    """Una impresión que no se terminó no deja archivos a medias: borra solo los suyos y sus carpetas si quedaron vacías."""
    for ruta in t.archivos.values():
        Path(ruta).unlink(missing_ok=True)
    for d in (*{Path(r).parent for r in t.archivos.values()}, t.carpeta, t.dentro_de):
        try:
            d and d.rmdir()  # solo borra carpetas vacías
        except OSError:
            pass


def limpio(texto):
    """Sin las letras que Windows no acepta en nombres de archivo."""
    return re.sub(r'[<>:"/\\|?*]', "", texto or "").strip(" .")


def crear_carpeta(donde, nombre):
    """Crea dentro de donde la carpeta nombre (o "nombre (2)", "nombre (3)"... si ya existe)."""
    ruta, i = Path(donde) / nombre, 2
    while ruta.exists():
        ruta, i = Path(donde) / f"{nombre} ({i})", i + 1
    ruta.mkdir(parents=True)
    return ruta


def nombre_de(d, dia, tipo="", k=None, para=""):
    """Título y fecha para la carpeta y los archivos: "Título mezclada 1 Juan (03-01-2027)"."""
    antes = " ".join(x for x in (limpio(d.get("titulo")), tipo, str(k) if k else "", limpio(para)) if x)
    return f"{antes} ({dia})" if antes else dia


def _revisar(d, dia, tipo, boletas, numeros):
    """Antes de crear nada: que las rutas quepan en Windows y que se pueda mezclar. ValueError con lo que hay que cambiar."""
    n = min(MAX_COPIAS, d.get("copias", 0))
    base = nombre_de(d, dia, tipo)
    largas = [Path(d["guardar"]) / base / f"{base} WEB" / f"boletas_web {base}.gnb"]
    for k in range(1, n + 1):
        m = nombre_de(d, dia, "mezclada", k, (d.get("nombres") or [])[k - 1:k][0] if len(d.get("nombres") or []) >= k else "")
        largas.append((Path(d["guardar"]) if tipo == "mezclada" else largas[0].parent.parent) / m / f"{m} WEB" / f"boletas_web {m}.gnb")
    if max(len(str(r)) for r in largas) > 250:
        raise ValueError("Con ese título, la dirección de la carpeta queda demasiado larga para Windows. Acorte el título o elija otra carpeta")
    if n and (boletas < 2 * d["por_hoja"] or boletas - d["por_hoja"] < numeros):
        raise ValueError("Son muy pocas boletas para mezclarlas. Quite las copias mezcladas o use más boletas")


def _imprimir(t, boletas, base, d, config, desde):
    """Los archivos de una boletera: la generación, el PDF y el archivo para la página web."""
    por_hoja, lay = d["por_hoja"], completar(d["layout"])
    config = {**config, "boletas_por_hoja": por_hoja, "columnas": config.get("columnas", 4)}
    t.boletas = len(boletas)
    t.tramo("Guardando los números", desde, desde + 5)
    t.archivos["gnb"] = t.carpeta / f"generacion {base}.gnb"
    guardar_generacion(t.archivos["gnb"], boletas, config)
    t.archivos["pdf"] = t.carpeta / f"impresion {base}.pdf"
    escribir_pdf(t.archivos["pdf"], boletas, d["fondo"], lay, por_hoja, t.tramo("Haciendo el PDF", desde + 5, 90))
    t.tramo("Archivo para la página", 90, 100)
    t.archivos["web"] = t.carpeta / f"{base} WEB" / f"boletas_web {base}.gnb"
    guardar_web(boletas, d["fondo"], t.carpeta, config, lay, base)
    t.resultado = boletas, config


def _mezcladas(d, fecha, carpeta, hechas, config, hoja_antes, sobrantes, total, propia=True):
    """Las copias mezcladas de una generación, cada una en su carpeta dentro de la de la generación.
    hechas: lista que se va llenando con la normal y cada mezclada, para que ninguna se parezca a otra.
    propia: la carpeta también la creó el programa."""
    dia, trabajos = f"{fecha:%d-%m-%Y}", []
    n = min(MAX_COPIAS, d.get("copias", 0))
    for k in range(1, n + 1):
        para = (d.get("nombres") or [])[k - 1:k]
        base = nombre_de(d, dia, "mezclada", k, para[0] if para else "")

        def hacer(t, k=k, base=base):
            if len(hechas) < k:
                raise ValueError("No se hizo porque falló la anterior")
            nuevas = _mezclar(t, hechas, hoja_antes, d, fecha, "mezclada")
            if sobrantes is not None:
                t.archivos["sobrantes"] = t.carpeta / f"sobrantes {base}.txt"
                guardar_sobrantes(t.archivos["sobrantes"], sobrantes, fecha)
            _imprimir(t, nuevas, base, d, config, 45)
            hechas.append(nuevas)

        trabajos.append(Trabajo(base, "Mezclada", crear_carpeta(carpeta, base), total, d["por_hoja"], hacer, carpeta if propia else None))
    return trabajos


def _mezclar(t, hechas, hoja_antes, d, fecha, que):
    """Números revueltos y revisados contra todas las boleteras anteriores."""
    hojas = [hoja_antes] + [d["por_hoja"]] * (len(hechas) - 1)
    nuevas = mezclar(list(zip(hechas, hojas)), d["por_hoja"], fecha, rng=random.SystemRandom(),
                     avance=t.tramo("Mezclando los números", 0, 35), **{k: d.get(k, "").strip() for k in DATOS})
    avance = t.tramo("Revisando la mezcla", 35, 45)
    for i, (h, por_hoja) in enumerate(zip(hechas, hojas)):
        r = revisar_mezcla(h, nuevas, por_hoja, d["por_hoja"])
        if not r["ok"]:
            raise ValueError(f"La {que} no pasó la revisión y no se imprimió. Intente otra vez")
        avance(i + 1, len(hechas))
    r = revisar_mezcla(hechas[0], nuevas, hoja_antes, d["por_hoja"])
    t.revision = (f"{r['numeros']:,} números: {r['repetidos']} repetidos, {r['faltan']} faltantes, "
                  f"{r['misma_boleta']} en su misma boleta y {r['misma_hoja']} en su misma hoja")
    return nuevas


# --- las tres maneras de imprimir -------------------------------------------------------------------------
def motor_de(d):
    return Motor(d["digitos"], d["numeros"], d["por_hoja"], d["grupos"], secuencia=d["secuencia"],
                 modo="todos" if d["secuencia_en"] == "Todos" else "primer", reparto="tepito", rng=random.SystemRandom())


def generar(d, fecha):
    """Números nuevos y sus copias mezcladas. d: lo que se llenó en la página (ver pagina.VACIO)."""
    d, motor, dia = {**d, "fondo": congelar(d["fondo"])}, motor_de(d), f"{fecha:%d-%m-%Y}"
    _revisar(d, dia, "", motor.num_boletas, d["numeros"])
    base = nombre_de(d, dia)
    carpeta, hechas, sobrantes, config = crear_carpeta(d["guardar"], base), [], [], {"digitos": d["digitos"]}

    def hacer(t):
        boletas = motor.generar(fecha, progreso=t.tramo("Generando los números", 0, 25), **{k: d.get(k, "").strip() for k in DATOS})
        sobrantes.extend(motor.sobrantes())
        t.archivos["sobrantes"] = carpeta / f"sobrantes {base}.txt"
        guardar_sobrantes(t.archivos["sobrantes"], sobrantes, fecha)
        _imprimir(t, boletas, base, d, config, 25)
        hechas.append(boletas)

    return [Trabajo(base, "Generación", carpeta, motor.num_boletas, d["por_hoja"], hacer),
            *_mezcladas(d, fecha, carpeta, hechas, config, d["por_hoja"], sobrantes, motor.num_boletas)]


def es_mezclada(ruta):
    return "mezclada" in Path(ruta).name.lower()


def reimprimir(d, fecha, boletas, config):
    """Los mismos números otra vez. Si cambió el teléfono, la rifa... salen los nuevos; con otra fecha los códigos se hacen de nuevo."""
    d = {**d, "fondo": congelar(d["fondo"])}
    dia, cambio = f"{fecha:%d/%m/%Y}", f"{fecha:%d/%m/%Y}" != boletas[0].get("fecha")
    tipo = "reimpresion mezclada" if es_mezclada(d["origen"]) else "reimpresion"
    _revisar(d, dia.replace("/", "-"), tipo, len(boletas), d["numeros"])
    base = nombre_de(d, dia.replace("/", "-"), tipo)
    carpeta, hechas = crear_carpeta(d["guardar"], base), []

    def hacer(t):
        rng = random.SystemRandom()
        nuevas = [{**b, **{k: d.get(k, "").strip() for k in DATOS}, "fecha": dia, "codigo": generar_codigo(fecha, rng) if cambio else b["codigo"]} for b in boletas]
        _imprimir(t, nuevas, base, d, config, 0)
        hechas.append(nuevas)

    return [Trabajo(base, "Reimpresión", carpeta, len(boletas), d["por_hoja"], hacer),
            *_mezcladas(d, fecha, carpeta, hechas, config, d["por_hoja"], None, len(boletas))]


def solo_mezclar(d, fecha, boletas, config):
    """Una o más boleteras con los números de una generación, revueltos."""
    d = {**d, "fondo": congelar(d["fondo"])}
    _revisar(d, f"{fecha:%d-%m-%Y}", "mezclada", len(boletas), d["numeros"])
    if d.get("copias", 1) > 1:
        return _mezcladas(d, fecha, d["guardar"], [boletas], config, config.get("boletas_por_hoja", 4), None, len(boletas), propia=False)
    para = (d.get("nombres") or [""])[0]
    base = nombre_de(d, f"{fecha:%d-%m-%Y}", "mezclada", para=para)

    def hacer(t):
        _imprimir(t, _mezclar(t, [boletas], config.get("boletas_por_hoja", 4), d, fecha, "mezcla"), base, d, config, 45)
    return [Trabajo(base, "Mezclada", crear_carpeta(d["guardar"], base), len(boletas), d["por_hoja"], hacer)]


# --- generaciones que ya se hicieron ------------------------------------------------------------------------
def registro(t, hecha):
    """Lo que se anota en la lista de Generaciones."""
    pdf = t.archivos["pdf"]
    return {"nombre": t.nombre, "tipo": t.tipo, "carpeta": str(t.carpeta), "boletas": t.boletas, "hojas": t.hojas, "pdf": str(pdf),
            "gnb": str(t.archivos["gnb"]), "web": str(t.archivos["web"]), "tam": pdf.stat().st_size, "hecha": hecha, "revision": t.revision}


def archivo_gnb(g):
    """El archivo con los números de una generación anotada, o None. Las anotadas antes no decían cuál era."""
    if g.get("gnb") and Path(g["gnb"]).is_file():
        return Path(g["gnb"])
    d = Path(g["carpeta"])
    return next((f for patron in ("generacion*.gnb", "* WEB/boletas_web*.gnb") for f in sorted(d.glob(patron))), None) if d.is_dir() else None


def huella(g):
    """Archivo con el que se reconoce la carpeta aunque se mueva: mismo nombre y mismo tamaño."""
    return Path(g.get("html") or g.get("pdf") or "-").name, g.get("tam")


def buscar_movidas(lista, usadas):
    """Dónde quedaron las carpetas que ya no están en su lugar: {posición en la lista: carpeta nueva}.
    Busca junto a donde estaban y hasta dos carpetas adentro."""
    faltan = {i: huella(g) for i, g in enumerate(lista) if g.get("tam") and not Path(g["carpeta"]).is_dir()}
    res = {}
    for padre in {Path(lista[i]["carpeta"]).parent for i in faltan}:
        nivel = [padre] if padre.is_dir() else []
        for _ in range(4):
            sigue = []
            for d in nivel:
                try:
                    for x in d.iterdir():
                        if x.is_dir():
                            sigue.append(x)
                            continue
                        for i, (nombre, tam) in faltan.items():
                            if i not in res and x.name == nombre and str(d) not in usadas and x.stat().st_size == tam:
                                res[i] = d
                                usadas = usadas | {str(d)}
                                break
                except OSError:
                    pass
            nivel = sigue
    return res


def reubicar(g, nueva):
    """Corrige las rutas de una generación anotada que se movió."""
    vieja = g["carpeta"]
    for k in ("carpeta", "pdf", "html", "web", "gnb"):
        if g.get(k, "").startswith(vieja):
            g[k] = str(nueva) + g[k][len(vieja):]
    g["nombre"] = Path(nueva).name


def abrir_generacion(ruta):
    """(boletas, config) de un .gnb, o ValueError con un mensaje que se puede mostrar."""
    try:
        data = cargar_generacion(ruta)
        data["boletas"][0]["grupos"][0][0]
        return data["boletas"], data["config"]
    except (OSError, KeyError, IndexError, TypeError):
        raise ValueError("No se pudo abrir ese archivo") from None
    except ValueError as ex:
        raise ValueError(str(ex) if "escogido" in str(ex) else "Ese archivo está dañado o no es una generación") from None
