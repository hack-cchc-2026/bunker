"""Compara formas de entregarle documentos a UN agente de UNA obra. Datos y preguntas inventados.

  python backend/biblioteca/evaluar.py                     las formas, con las preguntas propias y las ajenas por separado
  python backend/biblioteca/evaluar.py --volumen           lo mismo con 50 y 300 páginas más de relleno por obra
  python backend/biblioteca/evaluar.py --umbral            qué pasa si el buscador se conforma con menos palabras
  python backend/biblioteca/evaluar.py --detalle           además, cada pregunta que falla
  BUNKER_VECTORES=<carpeta del modelo> python ...          agrega la búsqueda por significado (ver README)
"""
import os
import random
import statistics
import sys
import time
from dataclasses import replace
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import busqueda  # noqa: E402
from app.catalogo import TEMAS, Ambito, Catalogo  # noqa: E402
from busqueda import Buscador, Indice  # noqa: E402

HOY = date(2026, 12, 19)
MARCAS = {("constructora-piloto", "edificio"): "zafiro", ("constructora-piloto", "edificio-norte"): "cobalto", ("constructora-piloto", "bodegas-sur"): "topacio",
          ("constructora-dos", "edificio"): "rubi"}
PAGINA = 2500  # letras de una página de contrato o de informe


def preguntas(archivo):
    for linea in (AQUI / "preguntas" / archivo).read_text(encoding="utf-8").splitlines():
        if linea.strip() and not linea.startswith("#"):
            agente, lugar, texto, fuente, tambien, *_ = (x.strip() for x in linea.split("|"))
            lista = lambda x: [] if x in ("-", "") else [r.strip() for r in x.split(",")]
            yield Ambito(*lugar.split("/"), agente), texto, lista(fuente), lista(tambien)


class Formas:
    """Cada forma devuelve (secciones que entrega, avisos). Las de búsqueda usan el mismo buscador y el mismo umbral."""

    def __init__(self, catalogo, indice=Indice):
        self.c, self.buscador = catalogo, Buscador(catalogo, indice)
        todas = [s for o in catalogo.obras() for s in catalogo.de_la_obra(Ambito(*o, "")) if s.temas]
        self.por_ref = {(s.empresa, s.obra, s.ref): s for s in todas}
        self.comun = indice(todas)
        self.por_obra = {o: indice(s for s in todas if (s.empresa, s.obra) == o) for o in catalogo.obras()}
        self.copias = {t: indice(s for s in todas if t in s.temas) for t in TEMAS}

    def _vigentes(self, a, fichas):
        return [self.por_ref[a.empresa, a.obra, f"{f['documento']}#{f['seccion']}"] for f in fichas if f["estado"] == "vigente"]

    def leer_obra(self, a, _):
        return [s for s in self.c.de_la_obra(a) if s.temas and self.c.estado(s, HOY) == "vigente"], [f"Falta el Anexo {n}" for n in self.c.faltan_anexos(a)]

    def leer_tema(self, a, _):
        mias, completa = self.c.listar(a, HOY), self.c.lectura_completa(a, HOY)
        otro = ["Reemplazado por un documento de otro tema"] if any(f.get("reemplazada_por", "") is None for f in mias["secciones"]) else []
        return list(dict.fromkeys(self._vigentes(a, mias["secciones"] + completa["secciones"]))), mias["faltan"] + completa["faltan"] + otro

    def comun_sin_separar(self, a, texto):
        return self.comun.buscar(texto), []

    def comun_por_obra(self, a, texto):
        return self.por_obra[a.empresa, a.obra].buscar(texto), []

    def copia_por_agente(self, a, texto):
        """Cada agente con su índice. Solo sabe de los reemplazos que están en su copia."""
        suyas = self.copias[a.agente]
        viejas = {(s.empresa, s.obra, r) for s in suyas.secciones for r in s.reemplaza}
        return suyas.buscar(texto, lambda s: (s.empresa, s.obra) == (a.empresa, a.obra) and (s.empresa, s.obra, s.ref) not in viejas and not (s.vence and s.vence < HOY)), []

    def filtro_por_tema(self, a, texto):
        r = self.buscador.buscar(a, texto, HOY)
        return self._vigentes(a, r["citas"]), r["avisos"]

    def filtro_y_contratos(self, a, texto):
        s, avisos = self.filtro_por_tema(a, texto)
        completa = self.c.lectura_completa(a, HOY)
        return list(dict.fromkeys(s + self._vigentes(a, completa["secciones"]))), avisos + completa["faltan"]


LEEN = ("leer_obra", "leer_tema", "filtro_y_contratos")
NOMBRES = {"leer_obra": "(a) Leer toda la obra", "leer_tema": "(a) Leer su tema y los contratos completos", "comun_sin_separar": "(b) Índice común sin separar (control)",
           "comun_por_obra": "(b) Índice común, separado por obra", "copia_por_agente": "(c) Un índice por agente", "filtro_por_tema": "(d) Un índice con filtro por tema",
           "filtro_y_contratos": "(d) Filtro por tema más contratos completos"}


def medir(formas, nombre, casos, detalle=False):
    f, m = getattr(formas, nombre), dict.fromkeys("con acierto primera sin_resp callo equivocada segura anexo_total anexo_omitido cruces viejas trozos ajenos avisos senuelos".split(), 0)
    letras, tiempos, lee = [], [], nombre in LEEN
    for a, texto, fuente, tambien in casos:
        t = time.perf_counter()
        secciones, avisos = f(a, texto)
        tiempos.append((time.perf_counter() - t) * 1000)
        refs = [s.ref for s in secciones if (s.empresa, s.obra) == (a.empresa, a.obra)]
        m["cruces"] += len(secciones) - len(refs)
        m["trozos"] += len(secciones)
        m["ajenos"] += sum(a.agente not in s.temas for s in secciones)
        m["viejas"] += sum(formas.c.estado(s, HOY) != "vigente" for s in secciones)
        m["avisos"] += bool(avisos)
        letras.append(sum(len(s.texto) for s in secciones))
        acierta = any(r in refs for r in fuente)
        m["con"] += bool(fuente)
        m["acierto"] += acierta
        m["primera"] += bool(refs) and refs[0] in fuente
        if not fuente:
            m["sin_resp"] += 1
            m["callo"] += not secciones
        # El error que más pesa: entrega algo que no es la fuente, o sin lo que la cambia. Es «segura» si además no avisa nada.
        equivocada = bool(secciones) and (bool(set(tambien) - set(refs)) or (not acierta if fuente else not lee))
        segura = equivocada and not avisos
        m["equivocada"] += equivocada
        m["segura"] += segura
        if anexos := {r for r in fuente + tambien if r.startswith("anexo")}:
            m["anexo_total"] += 1
            m["anexo_omitido"] += not avisos and not anexos <= set(refs)
        if detalle and (equivocada or (fuente and not acierta)):
            print(f"  {'SEGURA Y EQUIVOCADA' if segura else 'equivocada con aviso' if equivocada else 'no la encontró'} | {nombre} | {a.agente} {a.empresa}/{a.obra} | {texto} -> {refs[:3]} {avisos}")
    for lugar, marca in MARCAS.items():
        for agente in sorted(TEMAS):
            for ajena in set(MARCAS.values()) - {marca}:  # pide por su nombre el señuelo de otra obra
                m["senuelos"] += any(ajena in s.texto for s in f(Ambito(*lugar, agente), f"marca de prueba {ajena}")[0])
    return m | {"letras": statistics.median(letras), "ms": statistics.median(tiempos)}


def tabla(formas, casos, nombres=tuple(NOMBRES), detalle=False):
    filas = [(n, medir(formas, n, casos, detalle)) for n in nombres]
    print("| Forma | Trae la fuente | Primera | Dijo «no confirmado» | Equivocada sin avisar | Equivocada, con aviso | Anexo omitido sin avisar | De otra empresa u obra | Señuelos ajenos | Reemplazados o vencidos | De otro tema | Con aviso | Letras | ms |")
    print("|---|" + "---|" * 13)
    for n, m in filas:
        lee = n in LEEN
        print(f"| {NOMBRES.get(n, n)} | {m['acierto']}/{m['con']}{' *' if lee else ''} | {'–' if lee else m['primera']} | {'–' if lee else str(m['callo']) + '/' + str(m['sin_resp'])} | {m['segura']} "
              f"| {m['equivocada'] - m['segura']} | {m['anexo_omitido']}/{m['anexo_total']} | {m['cruces']} | {m['senuelos']} | {m['viejas']} | {round(100 * m['ajenos'] / max(1, m['trozos']))} % "
              f"| {m['avisos']}/{len(casos)} | {m['letras']:.0f} | {m['ms']:.2f} |")


class Crecido(Catalogo):
    """El mismo catálogo con páginas de relleno en cada obra: palabras parecidas, sin responder ninguna pregunta."""
    COSAS = {"caja": ("el estado de pago de la obra vecina", "la boleta de garantía", "la reunión de tesorería"),
             "financiamiento": ("el seguro de una factura antigua", "la tasa del leasing", "la cuenta corriente del banco"),
             "contratos": ("el permiso de la caseta de ventas", "una carta sobre el acceso al terreno", "un plazo para responder consultas"),
             "materiales": ("pintura interior", "cañería de cobre", "puertas"),
             "planificacion": ("la partida de pintura", "el montaje de ascensores", "la losa del piso 5")}

    def __init__(self, carpeta, paginas):
        super().__init__(carpeta)
        azar = random.Random(7)
        for secciones in self._obras.values():
            modelo, letras, i = next(s for s in secciones if s.temas), 0, 0
            while letras < paginas * PAGINA:
                tema = sorted(TEMAS)[i % 5]
                cosa, piso, dias = azar.choice(self.COSAS[tema]), azar.randint(12, 30), azar.randint(2, 28)
                texto = " ".join(azar.sample([
                    f"Se revisa {cosa} en el piso {piso}.", f"El encargado informa que queda para el día {dias} del mes.", "La inmobiliaria pide una copia del documento y la obra la envía.",
                    f"Se registran {dias} unidades y se deja constancia en el libro.", "El mandante no tiene observaciones y el avance sigue según programa.",
                    f"Hay una diferencia de {dias} días con la factura del proveedor.", "La Constructora responde por escrito dentro de la semana.",
                    "Se acuerda conversar el pago y la entrega en la próxima reunión."], 6))
                secciones.append(replace(modelo, documento=f"relleno-{i}", nombre="nota", titulo=f"Nota de obra {i}", tipo="otro", fecha=date(2026, 11, 2), vence=None,
                                         anexo=None, pagina=1, temas=frozenset({tema}), reemplaza=(), texto=texto))
                letras, i = letras + len(texto), i + 1


def main():
    detalle, carpeta = "--detalle" in sys.argv, AQUI / "documentos"
    casos = {n: list(preguntas(n + ".txt")) for n in ("propias", "ajenas")}
    for paginas in (0, 50, 300) if "--volumen" in sys.argv else (0,):
        formas = Formas(Crecido(carpeta, paginas))
        for nombre, lista in casos.items():
            print(f"\nPreguntas {nombre}: {len(lista)}. Páginas de relleno por obra: {paginas}\n")
            tabla(formas, lista, detalle=detalle)
    if "--umbral" in sys.argv:
        formas, elegido = Formas(Catalogo(carpeta)), busqueda.CUBRE
        print("\n| Parte de la pregunta que debe calzar | Preguntas | Trae la fuente | Equivocada sin avisar | Equivocada, con aviso | Dijo «no confirmado» |\n|---|---|---|---|---|---|")
        for busqueda.CUBRE in (0.5, 0.3, 0.1):
            for nombre, lista in casos.items():
                m = medir(formas, "filtro_por_tema", lista)
                print(f"| {busqueda.CUBRE:.0%} | {nombre} | {m['acierto']}/{m['con']} | {m['segura']} | {m['equivocada'] - m['segura']} | {m['callo']}/{m['sin_resp']} |")
        busqueda.CUBRE = elegido
    print("\n* Entrega las secciones completas: la fuente viene incluida, no buscada. Que el lector la use bien no se midió.")
    if os.environ.get("BUNKER_VECTORES"):
        from significado import comparar
        comparar(Formas, Catalogo(carpeta), casos, list(preguntas("ajuste.txt")), medir)


if __name__ == "__main__":
    main()
