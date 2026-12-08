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
            series = self._todos_secuenciales()
            while series and len(boletas) < self.num_boletas:
                grupos = [series.pop(0) for _ in range(self.grupos) if series]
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
                if not self.secuencia and len(disp) < self.por_grupo:
                    break
                grupos = [self._grupo(disp if self.secuencia else self._disponibles())
                          for _ in range(self.grupos)]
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
