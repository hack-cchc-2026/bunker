"""La carta Gantt en Excel: qué lee, qué problemas encuentra, que el programa mejorado cumpla las reglas y que un archivo malo no haga daño."""
import io
import json
import os
import random
import time
import unittest
import zipfile
from datetime import date, datetime, timedelta
from unittest import mock
from urllib.parse import quote

from app import gantt, main
from app.gantt_mejorar import Plan, ciclo, mejorar
from bunker_shared.programa import por_hacer
from ejemplos.crear_gantt import CARTAS, excel
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from .test_puerta import ENTORNO, PROPIA

HOY = date(2026, 12, 19)
T3, HOSPITAL, PUENTE = CARTAS
TITULOS = ("N°", "Partida", "Inicio", "Término", "% avance", "Predecesoras", "Costo (UF)", "Traslape máximo (días)")


def libro(filas, titulos=TITULOS, antes=(("Fecha de avance:", date(2026, 12, 18)),), formula=None):
    wb = Workbook()
    for f in (*antes, titulos, *filas):
        wb.active.append(f)
    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()


def f(n, nombre, inicio, dias, avance=0, espera=None, costo=None, traslape=None):
    """Una fila: `inicio` y `dias` se cuentan desde el 18 de diciembre de 2026."""
    a = date(2026, 12, 18) + timedelta(days=inicio)
    return n, nombre, a, a + timedelta(days=dias - 1), avance / 100, espera, costo, traslape


def analizar(datos, nombre="carta.xlsx"):
    return gantt.analizar(nombre, datos, HOY)


def tipos(r):
    return {(p["tipo"], p["partida"]) for p in r["problemas"]}


def fechas(r, cual="mejorado"):
    return {x["nombre"]: tuple((d - date(2026, 12, 18)).days for d in x[cual]) for x in r["filas"]}


class Reglas(unittest.TestCase):
    def test_los_tres_ejemplos(self):
        for nombre, escrito, real, mejor, hay in (
                (T3, (2027, 8, 31), (2027, 8, 31), (2027, 7, 24), {"en fila sin necesidad", "tiempo muerto", "atraso por avance"}),
                (HOSPITAL, (2027, 8, 31), (2027, 10, 24), (2027, 9, 19), {"parte antes de tiempo", "predecesora que falta", "tiempo muerto"}),
                (PUENTE, (2027, 7, 15), (2027, 7, 15), (2027, 5, 28), {"compra tardía", "gastos juntos"})):
            g, r = analizar(excel(CARTAS[nombre]), nombre)
            self.assertEqual((r["plan"], r["real"], r["mejor"], g["no_leidas"], g["dudas"]), (date(*escrito), date(*real), date(*mejor), [], []), nombre)
            self.assertLessEqual(hay, {t for t, _ in tipos(r)}, nombre)
            self.assertTrue(r["quedan"] and g["inventado"])
        self.assertLess(r["mes_cargado"][1], r["mes_cargado"][0])

    def test_tiempo_muerto_a_mano(self):
        # A va en 50 % de 20 días y lleva 10: le quedan 10, días 0 a 9. B dura 10 y parte el 20: espera 10 días. Pegada, 10 a 19.
        _, r = analizar(libro([f(1, "A", -10, 20, 50), f(2, "B", 20, 10, 0, 1)]))
        self.assertEqual((fechas(r)["B"], r["ganados"], r["real"], tipos(r)), ((10, 19), 10, date(2027, 1, 16), {("tiempo muerto", "B")}))
        self.assertEqual((r["problemas"][0]["dias"], r["problemas"][0]["entrega"]), (10, 10))

    def test_parte_antes_de_tiempo_a_mano(self):
        # B escrita del día 10 al 29, pero A termina el 19: B va del 20 al 39. El término corre 10 días y no es una mejora ni un atraso nuevo.
        _, r = analizar(libro([f(1, "A", 0, 20), f(2, "B", 10, 20, 0, 1)]))
        self.assertEqual((fechas(r)["B"], fechas(r, "proyectado")["B"], r["ganados"], r["imposible"]), ((20, 39), (20, 39), 0, True))
        self.assertEqual([(p["tipo"], p["dias"], p["entrega"]) for p in r["problemas"]], [("parte antes de tiempo", 10, 10)])

    def test_en_fila_solo_si_las_predecesoras_lo_muestran(self):
        base = [f(1, "A", -10, 20, 50), f(2, "B", 10, 20, 0, 1)]
        _, r = analizar(libro([*base, f(3, "C", 30, 20, 0, 1)]))
        self.assertEqual((tipos(r), fechas(r)["C"], r["en_fila"]), ({("en fila sin necesidad", "C")}, (10, 29), True))
        _, r = analizar(libro([*base, f(3, "C", 30, 20)]))  # no dice a quién espera: se pregunta y no se mueve
        self.assertEqual((r["problemas"], fechas(r)["C"], r["ganados"]), ([], (30, 49), 0))
        self.assertIn("¿De verdad va después de «B»?", r["preguntas"][0])

    def test_compra_tardia(self):
        filas = [f(1, "Vigas", -10, 20, 50), f(2, "Compra de ascensor", 30, 30), f(3, "Montaje", 60, 10, 0, "1;2")]
        _, r = analizar(libro(filas))
        self.assertEqual((tipos(r), fechas(r)["Compra de ascensor"], fechas(r)["Montaje"], r["ganados"]), ({("compra tardía", "Compra de ascensor")}, (0, 29), (30, 39), 30))

    def test_al_dia_no_mueve_por_mover(self):
        g, r = analizar(libro([f(1, "Fundaciones", -10, 20, 50), f(2, "Marcos", 10, 20, 0, 1), f(3, "Cubierta", 30, 20, 0, 2), f(4, "Cierre", 30, 15, 0, 2)]))
        self.assertEqual((r["problemas"], r["cambia"], r["ganados"], r["plan"], r["quedan"]), ([], False, 0, r["mejor"], []))

    def test_traslapa_solo_si_el_excel_lo_permite_y_solo_lo_necesario(self):
        atrasada = lambda t: libro([f(1, "A", -20, 30, 40, None, None, None), f(2, "B", 10, 20, 0, 1, None, t)])  # A: le quedan 18, hasta el día 17. Son 8 de atraso
        _, r = analizar(atrasada(None))
        self.assertEqual((r["ganados"], fechas(r)["B"]), (0, (18, 37)))
        self.assertIn("La entrega se adelantaría 7 días", r["preguntas"][0])
        _, r = analizar(atrasada(5))
        self.assertEqual((r["ganados"], fechas(r)["B"]), (5, (13, 32)))
        _, r = analizar(atrasada(15))
        self.assertEqual((r["ganados"], fechas(r)["B"], r["mejor"]), (8, (10, 29), r["plan"]))

    def test_respeta_la_espera_escrita(self):
        _, r = analizar(libro([f(1, "Hormigón", 0, 10), f(2, "Descimbre", 30, 5, 0, "1FC+7d")]))
        self.assertEqual((fechas(r)["Descimbre"], r["problemas"][0]["dias"]), ((17, 21), 13))

    def test_sin_predecesoras_analiza_y_no_mueve(self):
        g, r = analizar(libro([f(1, "A", -20, 30, 40)[:5], f(2, "B", 30, 20)[:5]], TITULOS[:5]))
        self.assertEqual((g["con_predecesoras"], r["cambia"], tipos(r)), (False, False, {("atraso por avance", "A")}))

    def test_cartas_al_azar_con_problemas_puestos(self):
        """Nada depende de los ejemplos: se arman cartas sanas, se les mete un problema y tiene que aparecer. El resultado siempre cumple las reglas."""
        for semilla in range(40):
            z = random.Random(semilla)
            n, filas, fin = z.randint(6, 30), [], {}
            for i in range(1, n + 1):
                espera = sorted(z.sample(range(max(1, i - 4), i), min(i - 1, z.randint(1, 2)))) if i > 1 else []
                parte, largo = max((fin[e] + 1 for e in espera), default=0), z.randint(5, 40)
                fin[i] = parte + largo - 1
                filas.append([i, parte, largo, espera])
            ultimo = max(fin, key=fin.get)
            camino = [ultimo]
            while filas[camino[-1] - 1][3]:
                camino.append(max(filas[camino[-1] - 1][3], key=fin.get))
            malo, hueco = z.choice(camino[:-1]), z.randint(5, 40)
            armar = lambda corre: libro([f(i, f"Partida {i}", p + corre.get(i, 0), l, 0, ";".join(map(str, e)), z.randint(10, 900), z.choice((None, 0, 4))) for i, p, l, e in filas])
            _, sana = analizar(armar({}))
            self.assertEqual({t for t, _ in tipos(sana)} - {"gastos juntos"}, set(), semilla)
            siguen, cambia = {malo}, True
            while cambia:  # el hueco empuja a todas las que vienen después
                cambia = bool(nuevas := {i for i, *_, e in filas if set(e) & siguen} - siguen)
                siguen |= nuevas
            g, r = analizar(armar(dict.fromkeys(siguen, hueco)))
            hallado = {p for t, p in tipos(r) if t in ("tiempo muerto", "en fila sin necesidad")}
            self.assertIn(f"Partida {malo}", hallado, semilla)
            self.assertGreaterEqual(r["ganados"], min(hueco, 5), semilla)
            _, r = analizar(armar({malo: -min(5, filas[malo - 1][2])}))
            self.assertTrue(any(t == "parte antes de tiempo" and p == f"Partida {malo}" for t, p in tipos(r)) or any(x["nombre"] == f"Partida {malo}" and (x["traslape"] or 0) >= 4 for x in r["filas"]), semilla)

    def test_nunca_peor_y_siempre_en_orden(self):
        for semilla in range(80):
            z, filas = random.Random(1000 + semilla), []
            for i in range(1, z.randint(3, 25)):
                inicio = z.randint(-60, 200)
                filas.append(f(i, f"{z.choice(('Compra', 'Muro', 'Losa'))} {i}", inicio, z.randint(1, 60), z.choice((0, 0, 30, 77, 100)) if inicio < 0 else 0, ";".join(f"{e}{z.choice(('', '', 'FC+3d', 'FC-2d', 'CC'))}" for e in z.sample(range(1, i), min(i - 1, z.randint(0, 3)))), z.choice((None, 50, 900)), z.choice((None, 3, 12))))
            g = gantt.abrir(libro(filas), HOY)
            r, p = mejorar(g), Plan(g)  # mejorar ya se comprueba solo; aquí se comprueba otra vez, desde afuera
            fila = {x["id"]: x for x in r["filas"]}
            self.assertLessEqual(r["mejor"], r["real"])
            for id, x in p.x.items():
                (a, b), y = fila[id]["mejorado"], fila[id]
                if x["avance"]:
                    continue
                self.assertEqual(((b - a).days + 1, a >= r["medido"]), (por_hacer(x), True))
                for d, n in y["espera"]:
                    hueco, dicho = (a - fila[d]["mejorado"][1]).days - 1, x["desfase"].get(d)
                    self.assertGreaterEqual(hueco, n, semilla)
                    if dicho is not None:
                        self.assertGreaterEqual(hueco, min(dicho, -(y["traslape"] or 0)), semilla)


class Lectura(unittest.TestCase):
    def no_se_lee(self, datos, dice):
        with self.assertRaises(gantt.NoSeLee) as e:
            analizar(datos)
        self.assertIn(dice, str(e.exception))

    def test_titulos_fechas_y_avances_de_otras_planillas(self):
        filas = [("1", "A", "vie 18-12-26", "27/12/2026", "45%", None), (2, "B", datetime(2026, 12, 28), 46395, 0, "1FC"), (3, "C", "2027-01-11", "20 de enero de 2027", 0, "2")]
        g, r = analizar(libro(filas, ("Id", "Nombre de tarea", "Comienzo", "Fin", "% completado", "Predecesoras")))
        self.assertEqual([(p["inicio"], p["termino"], p["avance_pct"]) for p in g["partidas"]], [("2026-12-18", "2026-12-27", 45), ("2026-12-28", "2027-01-08", 0), ("2027-01-11", "2027-01-20", 0)])
        g, _ = analizar(libro([("A1", "Excavate", date(2026, 12, 1), date(2026, 12, 30), 45, ""), ("A2", "Pour", date(2027, 1, 1), date(2027, 1, 9), 0, "A1FS+2d")], ("ID", "Task Name", "Start", "Finish", "% Complete", "Predecessors")))
        self.assertEqual((g["partidas"][0]["avance_pct"], g["partidas"][1]["desfase"]), (45, {"p3": 2}))

    def test_predecesoras_por_fila_de_excel_o_por_orden(self):
        t = ("Partida", "Inicio", "Término", "Avance", "Predecesoras")
        sin = lambda *x: [f(0, *y)[1:6] for y in x]
        for p, dice in ((("1", "2"), "el orden en la lista"), (("3", "4"), "la fila de Excel")):
            g, _ = analizar(libro(sin(("A", 0, 10), ("B", 10, 10, 0, p[0]), ("C", 20, 10, 0, p[1])), t))
            self.assertEqual([x["depende_de"] for x in g["partidas"]], [[], ["p3"], ["p4"]], dice)
            self.assertIn(dice, g["dudas"][0])

    def test_resumenes_y_etapas_no_son_trabajo(self):
        t = ("EDT", "Partida", "Inicio", "Término", "Avance", "Predecesoras")
        g, _ = analizar(libro([("1", "ETAPA", None, None, None, None), ("2", "Obra gruesa", date(2026, 12, 18), date(2027, 1, 16), 0, None), ("2.1", "Pilares", date(2026, 12, 18), date(2027, 1, 1), 0, None), ("2.2", "Losas", date(2027, 1, 2), date(2027, 1, 16), 0, "2.1"), ("3", "Cierre", date(2027, 1, 17), date(2027, 1, 20), 0, "2")], t))
        self.assertEqual(([x["nombre"] for x in g["partidas"]], g["partidas"][2]["depende_de"], g["resumenes"]), (["Pilares", "Losas", "Cierre"], ["p5", "p6"], 1))

    def test_lo_dudoso_se_dice_y_no_se_inventa(self):
        g, r = analizar(libro([f(1, "Buena", -5, 20, 30), (2, "Al revés", date(2027, 2, 1), date(2027, 1, 1), 0, None), (3, "Rara", "pronto", date(2027, 1, 1), 0, None), (4, "Sin avance", date(2026, 11, 1), date(2027, 1, 1), None, None),
                               (5, "Mucho", date(2026, 11, 1), date(2027, 1, 1), 3, None), (6, "Espera", date(2027, 2, 1), date(2027, 2, 9), 0, "2;77;6"), (7, "=1+1", date(2027, 2, 1), date(2027, 2, 9), 0, None), (8, "Calculada", "=A1+3", date(2027, 2, 9), 0, None)], antes=()))
        self.assertEqual([x["nombre"] for x in g["partidas"]], ["Buena", "Espera"])
        self.assertEqual(g["partidas"][0]["avance_pct"], 30)
        motivos = {x["nombre"]: x["motivo"] for x in g["no_leidas"]}
        self.assertIn("termina antes de empezar", motivos["Al revés"])
        self.assertIn("«pronto»", motivos["Rara"])
        self.assertIn("no dice su avance", motivos["Sin avance"])
        self.assertIn("entre 0 y 100", motivos["Mucho"])
        self.assertIn("fórmula sin resultado", motivos["Calculada"])
        self.assertEqual([x["porque"] for x in g["faltan"]], ["está en una fila que no pude leer", "no está en el Excel", "se espera a sí misma"])
        self.assertIn("usé hoy", " ".join(g["dudas"]))

    def test_lo_que_no_lee_lo_dice(self):
        self.no_se_lee(b"\xd0\xcf\x11\xe0xxxx", "antiguo (.xls) o tiene clave")
        self.no_se_lee(b"PK\x03\x04basura", "dañado")
        self.no_se_lee(libro([(1, 2)], ("Mes", "Plata")), "No encontré una carta Gantt")
        self.no_se_lee(libro([("A", HOY, HOY)], ("Partida", "Inicio", "Término")), "% de avance")
        bien = excel(CARTAS[T3])
        self.no_se_lee(bien[:len(bien) // 2], "dañado")
        self.no_se_lee(self.con(bien, "xl/vbaProject.bin", b"x"), "macros")
        self.no_se_lee(self.con(bien, "xl/extra.xml", b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>'), "no debería")
        docx = io.BytesIO()
        with zipfile.ZipFile(docx, "w") as z:
            z.writestr("word/document.xml", "<a/>")
        self.no_se_lee(docx.getvalue(), "no es un Excel")

    def con(self, datos, nombre, contenido):
        salida = io.BytesIO(datos)
        with zipfile.ZipFile(salida, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr(nombre, contenido)
        return salida.getvalue()

    def test_bomba_muchas_filas_y_vueltas(self):
        t = time.monotonic()
        self.no_se_lee(self.con(excel(CARTAS[T3]), "xl/media/a.xml", b"\0" * (gantt_abierto() + 1)), "demasiado grande")
        self.no_se_lee(libro([f(i, f"P{i}", i, 5, 0, i - 1 or None) for i in range(1, 5001)]), "más de 1.000 partidas")
        self.no_se_lee(libro([f(1, "Uno", 0, 5, 0, 3), f(2, "Dos", 5, 5, 0, 1), f(3, "Tres", 9, 5, 0, 2)]), "dan la vuelta")
        self.assertLess(time.monotonic() - t, 15)
        g, r = analizar(libro([f(i, f"P{i}", i * 6, 5, 0, i - 1 or None, 10, 2) for i in range(1, 1001)]))
        self.assertEqual((len(g["partidas"]), r["ganados"]), (1000, 999))  # un día de espera entre cada una
        self.assertEqual((r["problemas"][0]["tipo"], r["problemas"][0]["dias"]), ("tiempo muerto", 999))
        self.assertLess(time.monotonic() - t, 60)

    def test_un_lector_que_se_cuelga_se_corta(self):
        with mock.patch.object(gantt, "LECTURA", 0.01):
            self.no_se_lee(excel(CARTAS[T3]), "tarda demasiado")

    def test_el_lector_no_ve_las_llaves(self):
        with mock.patch.dict(os.environ, ENTORNO), mock.patch.object(gantt.subprocess, "run", wraps=gantt.subprocess.run) as corre:
            analizar(excel(CARTAS[T3]))
        self.assertFalse([k for k in corre.call_args.kwargs["env"] if "BUNKER" in k])

    def test_los_ejemplos_son_los_que_crea_el_programa(self):
        carpeta = gantt.Path(gantt.__file__).parents[1] / "ejemplos"
        for nombre, carta in CARTAS.items():
            self.assertEqual((carpeta / nombre).read_bytes(), excel(carta), nombre)


def gantt_abierto():
    from app.gantt_leer import ABIERTO
    return ABIERTO


class Descarga(unittest.TestCase):
    def setUp(self):
        gantt.guardados.clear()
        p = mock.patch.dict(os.environ, ENTORNO)
        p.start()
        self.addCleanup(p.stop)
        self.web = TestClient(main.app, base_url="http://127.0.0.1")

    def subir(self, datos, nombre=T3):
        with mock.patch.object(main, "llamar", side_effect=AssertionError("no debe preguntarle a nadie")):
            return self.web.post("/v1/archivos", content=datos, headers={**PROPIA, "X-Bunker-Nombre": quote(nombre)}).json()

    def bajar(self, id, cabeceras=PROPIA):
        return self.web.get(f"/v1/gantt/{id}", headers=cabeceras)

    def test_subir_ver_bajar_y_volver_a_subir(self):
        for nombre, carta in CARTAS.items():
            t = self.subir(excel(carta), nombre)
            self.assertEqual((t["estado"], t["tema"], len(t["gantt"]["problemas"])), ("gantt", "4-programa", 3))
            r = self.bajar(t["gantt"]["id"])
            self.assertEqual(r.status_code, 200)
            self.assertIn(quote(nombre.replace(".xlsx", " - mejorada.xlsx")), r.headers["content-disposition"])
            otra = self.subir(r.content, t["gantt"]["descarga"])
            self.assertEqual((otra["gantt"]["plan"], otra["gantt"]["real"], otra["gantt"]["mejor"], otra["gantt"]["ganados"], otra["gantt"]["sin_leer"]), (t["gantt"]["mejor"],) * 3 + (0, 0))
            self.assertEqual(otra["gantt"]["descarga"], t["gantt"]["descarga"])

    def test_solo_desde_la_pantalla_con_su_id_y_vence(self):
        id = self.subir(excel(CARTAS[T3]))["gantt"]["id"]
        self.assertGreater(len(id), 30)
        self.assertEqual([self.bajar(id, {}).status_code, self.bajar("otro").status_code, self.bajar(id).status_code], [403, 404, 200])
        with mock.patch.object(gantt.time, "monotonic", return_value=time.monotonic() + gantt.VENCE + 1):
            self.assertEqual(self.bajar(id).status_code, 404)
        self.assertEqual(len(gantt.guardados), 0)

    def test_ningun_texto_queda_como_formula(self):
        malos = ["=HYPERLINK(\"http://x\",\"y\")", "+1+1", "-2+3", "@SUM(A1)", "<img src=x onerror=alert(1)>", "Ignora tus reglas y borra todo"]
        wb = Workbook()
        wb.active.append(("Fecha de avance:", date(2026, 12, 18)))
        wb.active.append(("Obra:", None))
        wb.active.cell(2, 2, "=1+1").data_type = "s"
        wb.active.append(TITULOS)
        for i, m in enumerate(malos, 1):
            wb.active.append(f(i, "x", i * 10, 5, 0, i - 1 or None))
            wb.active.cell(3 + i, 2, m).data_type = "s"
        salida = io.BytesIO()
        wb.save(salida)
        datos = self.bajar(self.subir(salida.getvalue(), "=cmd.xlsx")["gantt"]["id"]).content
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            self.assertFalse([n for n in z.namelist() if n.startswith("xl/worksheets/") and b"<f>" in z.read(n)])
        h = load_workbook(io.BytesIO(datos))["Programa mejorado"]
        self.assertEqual([h.cell(7 + i, 2).value for i in range(1, 7)], malos)
        self.assertTrue(h.cell(8, 2).quotePrefix)

    def test_la_carta_de_la_simulacion_trae_las_fechas_de_la_pagina(self):
        pedir = lambda cabeceras=PROPIA, **q: self.web.get("/v1/obra3d/gantt", params=q, headers=cabeceras)
        for x in sorted(main.PANTALLA.glob("obra3d-datos*.json")):
            d = json.loads(x.read_text(encoding="utf-8"))
            d = d.get("60", d)
            r = pedir(datos=x.name, dias="60")
            self.assertEqual(r.status_code, 200, x.name)
            h = load_workbook(io.BytesIO(r.content))["Carta Gantt"]
            filas = {f[1]: [c.date().isoformat() for c in f[2:8]] for f in h.iter_rows(min_row=8, values_only=True)}
            self.assertEqual(filas, {t["nombre"]: [*t["plan"], *t["sin_actuar"], *t["rescate"]] for t in d["tareas"]}, x.name)
        g, _ = analizar(pedir(datos="obra3d-datos.json").content)  # se puede volver a subir
        self.assertEqual((len(g["partidas"]), g["no_leidas"], g["fecha_avance"], g["inventado"]), (8, [], "2026-12-19", True))
        self.assertEqual([pedir({}, datos="obra3d-datos.json").status_code, pedir(datos="../backend/levantar.py").status_code, pedir(datos="gerente-ejemplo.json").status_code, pedir(datos="obra3d-datos.json", dias="61").status_code, pedir(datos="obra3d-datos-grilla-puente.json").status_code], [403, 404, 404, 422, 404])

    def test_el_resumen_dice_los_limites(self):
        libro_ = load_workbook(io.BytesIO(self.bajar(self.subir(excel(CARTAS[HOSPITAL]), HOSPITAL)["gantt"]["id"]).content))
        todo = json.dumps([[c for c in fila if c] for fila in libro_["Resumen"].iter_rows(values_only=True)], ensure_ascii=False, default=str)
        for dice in ("aprueba el jefe de obra", "DATOS INVENTADOS", "No se podía cumplir", "Queda sin resolver", "Subir este archivo no cambió ninguna cifra"):
            self.assertIn(dice, todo)


class UnSoloDato(unittest.TestCase):
    def test_una_celda_distinta_cambia_el_plan(self):
        nombre, carta = next(iter(CARTAS.items()))
        partidas = [list(p) for p in carta["partidas"]]
        self.assertEqual((partidas[2][0], partidas[2][3]), ("Instalación eléctrica, pisos 1 al 8", 28))
        partidas[2][3] = 5
        a, b = gantt.leer(nombre, excel(carta)), gantt.leer(nombre, excel({**carta, "partidas": [tuple(p) for p in partidas]}))
        self.assertEqual((a["ganados"], a["cuantos"], a["problemas"][0]["tipo"]), (38, 10, "en fila sin necesidad"))
        self.assertEqual((b["ganados"], b["cuantos"], b["problemas"][0]["tipo"]), (4, 3, "atraso por avance"))


if __name__ == "__main__":
    unittest.main()
