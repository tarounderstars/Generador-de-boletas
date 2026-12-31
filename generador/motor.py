"""Motor de generación de boletas. Replica la lógica de GeneradorBoletas 1.2.1 (Logica.Motor + Form1).

Universo: todos los números de N dígitos (00000-99999 con 5 dígitos), repartidos en 10 "cubetas"
por dígito inicial. Cada boleta se divide en 1, 2 o 4 grupos; cada número de un grupo sale de una
cubeta distinta. Ningún número se repite en toda la generación.
"""
import json
import random
from datetime import date

ENCABEZADO = "archivo fuente generador boletas 123456789"  # misma marca que el original


def generar_codigo(fecha: date, rng=random) -> str:
    """17 dígitos: 8 aleatorios intercalados con ddMMyyyy + 1 dígito final (Motor.getcodigo)."""
    r = str(rng.randint(17654745, 98754786))
    f = fecha.strftime("%d%m%Y")
    return "".join(a + b for a, b in zip(r, f)) + str(rng.randint(1, 8))


def validar_codigo(codigo: str, fecha: date) -> bool:
    """Un código es válido si sus posiciones impares forman la fecha de generación."""
    codigo = codigo.strip()
    return len(codigo) == 17 and codigo.isdigit() and codigo[1:16:2] == fecha.strftime("%d%m%Y")


class Motor:
    def __init__(self, digitos=5, numeros_por_boleta=20, boletas_por_pagina=25, grupos=4,
                 secuencia=True, modo="primer", reparto="tepito", rng=None):
        """
        secuencia: "Generar números en secuencia". Si es False todos los números son aleatorios.
        modo:      "primer" (solo el primer número de cada grupo va en serie) o "todos".
        reparto:   "normal", "varios" o "tepito" (cómo se calcula el primer número).
        """
        if digitos not in (3, 4, 5):
            raise ValueError("Dígitos debe ser 3, 4 o 5")
        if grupos not in (1, 2, 4):
            raise ValueError("Grupos debe ser 1, 2 o 4")
        if not 1 <= numeros_por_boleta <= 25 or numeros_por_boleta % grupos:
            raise ValueError("Números por boleta debe ser 1-25 y divisible entre los grupos")
        self.d, self.nb, self.grupos = digitos, numeros_por_boleta, grupos
        self.por_grupo = numeros_por_boleta // grupos
        if not secuencia and self.por_grupo > 10:
            raise ValueError("Sin secuencia, cada grupo admite máximo 10 números (uno por dígito inicial)")
        self.total = 10 ** digitos
        self.num_boletas = self.total // numeros_por_boleta
        self.slots = boletas_por_pagina * grupos  # el original multiplica boletas/página por grupos
        self.paginas = max(1, self.num_boletas // self.slots)
        self.secuencia, self.modo, self.reparto = secuencia, modo, reparto
        self.rng = rng or random.Random()
        tam = 10 ** (digitos - 1)
        self.cubetas = [list(range(k * tam, k * tam + tam)) for k in range(10)]
        self.cabezas = []

    # --- cubetas -------------------------------------------------------------------------
    def _disponibles(self):
        return [i for i, c in enumerate(self.cubetas) if c]

    def _quitar(self, n):
        self.cubetas[n // (10 ** (self.d - 1))].remove(n)

    def _aleatorio_de(self, idx):
        """Saca un número al azar de la cubeta idx (o la siguiente con números)."""
        while not self.cubetas[idx % 10]:
            idx += 1
        c = self.cubetas[idx % 10]
        return c.pop(self.rng.randrange(len(c)))

    # --- primeros números ----------------------------------------------------------------
    def _llenar_cabezas(self):
        m = 10 ** (self.d - 2)
        extra = 0 if self.nb == 1 else 1
        usados, ib, ip = set(), 0, 0
        for _ in range(self.num_boletas * self.grupos):
            if self.reparto == "tepito":
                h = ib * (m * (self.paginas // m + extra)) + ip
            elif self.reparto == "varios":
                h = ib * self.paginas + ip
            else:
                h = 0
            h %= self.total  # shortcut: el original no acota; aquí evitamos números fuera de rango
            while h in usados:
                h = (h + 1) % self.total
            usados.add(h)
            self.cabezas.append(h)
            self._quitar(h)
            if ib < self.slots - 1:
                ib += 1
            else:
                ib, ip = 0, ip + 1

    def _todos_secuenciales(self):
        n, paso = self.por_grupo, self.paginas * self.grupos
        base, s = [], 0
        for _ in range(self.slots):
            g = [j * paso + s for j in range(n)]
            s = max(g) + paso
            base.append(g)
        return [[x + i for x in g] for i in range(paso) for g in base]

    # --- generación ------------------------------------------------------------------------
    def _grupo(self, disp):
        nums = []
        if self.secuencia:
            for j in range(self.por_grupo):
                if j == 0:
                    nums.append(self.cabezas.pop(0))
                    continue
                if not disp:
                    disp[:] = self._disponibles()
                if not disp:
                    break
                nums.append(self._aleatorio_de(disp.pop(self.rng.randrange(len(disp)))))
        else:
            for b in self.rng.sample(disp, self.por_grupo):
                disp.remove(b)
                nums.append(self._aleatorio_de(b))
        return nums

    def generar(self, fecha: date, telefono="", rifa="", caducidad="", progreso=None):
        boletas = []
        if self.secuencia and self.modo == "todos":
            series = [g for g in self._todos_secuenciales() if g[-1] < self.total]  # con pocas boletas la serie se pasa del último número
            while len(series) >= self.grupos and len(boletas) < self.num_boletas:
                grupos = [series.pop(0) for _ in range(self.grupos)]
                for g in grupos:
                    for n in g:
                        self._quitar(n)
                boletas.append(self._boleta(grupos, fecha, telefono, rifa, caducidad))
        else:
            if self.secuencia:
                self._llenar_cabezas()
            for _ in range(self.num_boletas):
                disp = self._disponibles()
                if self.secuencia and not self.cabezas:
                    break
                grupos = []
                for _ in range(self.grupos):
                    libres = disp if self.secuencia else self._disponibles()
                    if not self.secuencia and len(libres) < self.por_grupo:
                        break
                    grupos.append(self._grupo(libres))
                if len(grupos) < self.grupos:  # ya no alcanza para otra boleta completa: esos números quedan como sobrantes
                    for n in (n for g in grupos for n in g):
                        self.cubetas[n // (10 ** (self.d - 1))].append(n)
                    break
                boletas.append(self._boleta(grupos, fecha, telefono, rifa, caducidad))
                if progreso:
                    progreso(len(boletas), self.num_boletas)
        return boletas

    def _boleta(self, grupos, fecha, telefono, rifa, caducidad):
        f = lambda n: str(n).zfill(self.d)
        return {"grupos": [[f(n) for n in g] for g in grupos], "codigo": generar_codigo(fecha, self.rng),
                "fecha": fecha.strftime("%d/%m/%Y"), "telefono": telefono, "rifa": rifa, "caducidad": caducidad}

    def sobrantes(self):
        return sorted(str(n).zfill(self.d) for c in self.cubetas for n in c)


# --- archivos ----------------------------------------------------------------------------------
def guardar_generacion(ruta, boletas, config):
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump({"marca": ENCABEZADO, "config": config, "boletas": boletas}, fh, ensure_ascii=False)


def cargar_generacion(ruta):
    with open(ruta, encoding="utf-8") as fh:
        data = json.load(fh)
    if data.get("marca") != ENCABEZADO:
        raise ValueError("El archivo escogido no es una fuente válida para este programa")
    return data


def guardar_sobrantes(ruta, sobrantes, fecha: date):
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(f"REPORTE DE NUMEROS SOBRANTES Generación del {fecha:%d/%m/%Y}\n")
        fh.write("\n".join(sobrantes))


def repetidos(boletas):
    """Devuelve (total de números, {número: [(boleta, grupo), ...]}) solo con los que aparecen más de una vez."""
    donde = {}
    for i, b in enumerate(boletas):
        for g, nums in enumerate(b["grupos"]):
            for n in nums:
                donde.setdefault(n, []).append((i + 1, g + 1))
    total = sum(len(v) for v in donde.values())
    return total, {n: v for n, v in donde.items() if len(v) > 1}


def buscar_numero(boletas, numero, boletas_por_hoja):
    """Devuelve (boleta, hoja, grupo), contando desde 1, o None."""
    for i, b in enumerate(boletas):
        for g, nums in enumerate(b["grupos"]):
            if numero in nums:
                return i + 1, i // boletas_por_hoja + 1, g + 1
    return None


def mezclar(previas, hoja_nueva, fecha: date, telefono="", rifa="", caducidad="", rng=None, avance=None):
    """Boletera con los mismos números revueltos. previas: [(boletas, boletas por hoja), ...]: la original y las mezcladas
    que ya se hicieron. Respecto a cada una, todo número cambia de boleta y de hoja y cada boleta nueva junta números
    de boletas distintas. Mismas boletas, grupos y números por grupo que la primera. avance(hechas, total) va diciendo cuánto lleva."""
    rng = rng or random.SystemRandom()
    boletas, hoja_antes = previas[0]
    forma = [len(g) for g in boletas[0]["grupos"]] if boletas else []
    if not forma or any([len(g) for g in b["grupos"]] != forma for b in boletas):
        raise ValueError("Las boletas del archivo no tienen todas la misma cantidad de números")
    n, nb = len(boletas), sum(forma)
    if any(len(b) != n for b, _ in previas):
        raise ValueError("Las generaciones a comparar no tienen las mismas boletas")
    hoja_max = max([hoja_nueva] + [h for _, h in previas])
    if n < 2 * hoja_max or n - hoja_max < nb:
        raise ValueError("Hay muy pocas boletas para mezclar: hacen falta más hojas")
    origen, fuentes = {}, []
    for i, b in enumerate(boletas):
        nums = [x for g in b["grupos"] for x in g]
        rng.shuffle(nums)
        fuentes.append(nums)
        origen.update((x, i) for x in nums)
    orden = list(range(n))
    rng.shuffle(orden)
    paso = rng.randint(1, (n - 1) // max(1, nb - 1))  # el lugar s de la boleta j sale de la boleta orden[j + s*paso]
    nuevas = [[fuentes[orden[(j + s * paso) % n]][s] for s in range(nb)] for j in range(n)]

    origenes = [(origen, hoja_antes)] + [({x: i for i, b in enumerate(bs) for g in b["grupos"] for x in g}, h)
                                         for bs, h in previas[1:]]

    def cabe(j, s, x):  # x puede ir en la boleta j, lugar s, sin parecerse a ninguna de las previas
        for org, h in origenes:
            o = org[x]
            if o == j or o // h == j // hoja_nueva or any(org[y] == o for t, y in enumerate(nuevas[j]) if t != s):
                return False
        return True

    choques = []
    for j in range(n):
        choques += [(j, s) for s in range(nb) if not cabe(j, s, nuevas[j][s])]
        if avance and j % 100 == 0:
            avance(j, n)
    for j, s in choques:
        if cabe(j, s, nuevas[j][s]):
            continue  # ya quedó bien con otro cambio
        for _ in range(5000):  # se cambia con el mismo lugar de otra boleta al azar
            k = rng.randrange(n)
            a, b = nuevas[j][s], nuevas[k][s]
            if k != j and cabe(j, s, b) and cabe(k, s, a):
                nuevas[j][s], nuevas[k][s] = b, a
                break
        else:
            raise ValueError("No se pudo mezclar con estas reglas. Intente otra vez")
    res = []
    for nums in nuevas:
        grupos, i = [], 0
        for k in forma:
            grupos.append(nums[i:i + k])
            i += k
        res.append({"grupos": grupos, "codigo": generar_codigo(fecha, rng), "fecha": fecha.strftime("%d/%m/%Y"),
                    "telefono": telefono, "rifa": rifa, "caducidad": caducidad})
    return res


def revisar_mezcla(originales, nuevas, hoja_antes, hoja_nueva):
    """Compara la mezcla con la original. Queda bien ("ok") si no falta, sobra ni se repite nada y todo cambió de lugar."""
    donde = {x: i for i, b in enumerate(originales) for g in b["grupos"] for x in g}
    lugares = [(j, x) for j, b in enumerate(nuevas) for g in b["grupos"] for x in g]
    nums = {x for _, x in lugares}
    r = {"boletas": len(nuevas), "numeros": len(lugares), "repetidos": len(lugares) - len(nums),
         "faltan": len(set(donde) - nums), "sobran": len(nums - set(donde)),
         "misma_boleta": sum(donde.get(x) == j for j, x in lugares),
         "misma_hoja": sum(donde.get(x, -1) // hoja_antes == j // hoja_nueva for j, x in lugares),
         "revueltas": sum(len({donde.get(x) for g in b["grupos"] for x in g}) == sum(map(len, b["grupos"])) for b in nuevas)}
    r["ok"] = (r["boletas"] == len(originales) == r["revueltas"] and r["numeros"] == len(donde)
               and not (r["repetidos"] or r["faltan"] or r["sobran"] or r["misma_boleta"] or r["misma_hoja"]))
    return r
