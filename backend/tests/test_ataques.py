"""Lo que encontró una revisión independiente: formas de saltarse a la persona, de confirmarse solo o de dejar el pronóstico viejo. Cada una falló antes de corregirla."""
import copy
import json
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402
from levantar import AQUI, Backend, _reservar  # noqa: E402
from mostrar_pronostico import EMPRESA, OBRA, SIN, llegadas  # noqa: E402
from tests.campos import aplicar, cambios_de  # noqa: E402

L = llegadas(OBRA)
JEFE = "Administrador de obra"


def uno(lista, tipo, **mas):
    return copy.deepcopy(next(d for d in lista if d["tipo"] == tipo)) | mas


def mala():
    """11 a 16 días, con avance suficiente para que solo la frenen los umbrales."""
    docs = copy.deepcopy(L["medicion_mala"])
    next(p for p in next(d for d in docs if d["tipo"] == "gantt")["contenido"]["datos"]["partidas"] if p["id"] == "terminaciones")["avance_pct"] = 11
    next(d for d in docs if d["tipo"] == "respaldo")["contenido"]["respaldos"]["planificacion/terminaciones/avance_pct"] = 11
    return docs


def holgada(**mas):
    d = uno(L["inicio"], "configuracion", **mas)
    d["contenido"]["datos"] |= {"umbral_dias": 9999, "umbral_uf": 999999}
    return d


def corrida(dias=30):
    """La misma medición mala, con el programa corrido: el atraso desaparece sin que la obra avance."""
    g, despues = uno(mala(), "gantt"), lambda f: (date.fromisoformat(f) + timedelta(days=dias)).isoformat()
    for p in g["contenido"]["datos"]["partidas"]:
        p |= {"inicio": p["inicio"] if p["avance_pct"] else despues(p["inicio"]), "termino": despues(p["termino"]), "avance_programado_pct": p["avance_pct"]}
    return g


def contrato_blando():
    """Multa casi en cero y plazo más largo, con su respaldo escrito por el mismo que lo carga."""
    c, plazo = uno(L["inicio"], "contrato"), {"fecha_termino": "2027-06-30", "precio_uf": 62000}
    c["contenido"]["plazo"] |= plazo
    c["contenido"]["datos"]["condiciones"]["multa"]["valor"] = 0.001
    r = uno(L["inicio"], "respaldo")
    r["contenido"]["respaldos"] |= {f"contratos/plazo/{k}": x for k, x in plazo.items()} | {"contratos/condiciones/multa": 0.001}
    return [c, r]


def anexo(dias):
    docs = copy.deepcopy(L["anexo_firmado"])
    docs[0]["contenido"]["datos"]["aumento_plazo_dias"] = dias
    docs[1]["contenido"]["respaldos"] = dict.fromkeys(docs[1]["contenido"]["respaldos"], dias)
    return docs


class ConBunker(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ruta = self.carpeta / "v.sqlite"
        self.b = self.enterContext(Backend(sin=SIN, empresas=(EMPRESA,), pronostico=self.ruta))

    def pedir(self, metodo, ruta=""):
        return self.b.pronostico(metodo, ruta, params={"obra_id": OBRA})

    def llega(self, documentos):
        return self.b.pronostico("POST", "/documentos", cuerpo={"obra_id": OBRA, "documentos": documentos})

    def partir(self, documentos=L["inicio"]):
        """Una obra con su primera versión aprobada por una persona."""
        return self.b.primera_version(OBRA, documentos)

    def ciclo_con(self, documentos):
        return self.llega(documentos)["ciclo"]

    def dejar(self, d, nombre=None):
        carpeta = Path(f"{self.ruta}.archivos") / EMPRESA / OBRA / "entrada"
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / (nombre or d["nombre"] + ".json")).write_text(json.dumps(d))

    def documentos(self, tipo):
        return [(d["nombre"], d["version"], d["estado"]) for d in self.pedir("GET", "/historial")["documentos"] if d["tipo"] == tipo]

    def falla(self, codigo, hacer):
        with self.assertRaises(FallaVecino) as e:
            hacer()
        self.assertEqual(e.exception.codigo, codigo)
        return e.exception.detalle

    def espera_a_una_persona(self, c):
        """La primera versión, de 2 a 5 días, sigue vigente."""
        self.assertEqual((c["vigente"]["version"], c["vigente"]["desvio_dias"], bool(c["por_revisar"])), (1, {"min": 2, "max": 5}, True), c["motivo"])


class NadaSePublicaSolo(ConBunker):
    """Con solo la llave de la empresa, por cualquier ruta y con cualquier documento, nunca aparece un pronóstico vigente."""

    def setUp(self):
        super().setUp()
        self.con = sqlite3.connect(self.ruta)
        self.addCleanup(self.con.close)
        self.decisiones = 0

    def aprobar(self, id, decision="aprobar"):
        self.decisiones += decision == "aprobar"
        return self.b.decidir_version(OBRA, id, decision, JEFE)["ciclo"]

    def revisar(self):
        """Mira el registro, no la respuesta: cada pronóstico que alguna vez estuvo vigente llegó por una decisión de esta prueba."""
        filas = self.con.execute("select e.que, e.quien from estados e join versiones v on v.id = e.version_id where v.tipo = 'pronostico' and e.estado = 'vigente'").fetchall()
        self.assertEqual(filas, [("aprobada", JEFE)] * self.decisiones)

    def test_todas_las_rutas(self):
        self.llega(L["inicio"])
        self.revisar()
        for d in L["inicio"]:  # los mismos, por la carpeta
            self.dejar(d)
        self.pedir("POST", "/entrada")
        self.revisar()
        id = self.pedir("GET")["por_revisar"]["id"]
        self.aprobar(id)
        self.revisar()
        for documentos in (L["medicion_diciembre"], L["medicion_diciembre"][::-1], mala()[::-1], [corrida()], anexo(400), contrato_blando(), [holgada()], L["inicio"]):
            self.llega(documentos)
            self.llega(documentos)  # repetir
            self.pedir("POST", "/ciclo")
            self.revisar()
        for d in [*mala(), holgada()]:  # de a uno, por la carpeta
            self.dejar(d)
            self.pedir("POST", "/entrada")
            self.revisar()
        self.aprobar(self.pedir("GET")["por_revisar"]["id"], "rechazar")
        for documentos in (mala(), L["medicion_diciembre"], mala()):
            self.llega(documentos)
            self.revisar()

        def a_la_vez(i):
            g = uno(L["medicion_diciembre"], "gantt")
            g["contenido"]["nota"] = str(i)
            try:
                self.llega([g]) if i % 2 else self.pedir("POST", "/ciclo")
            except FallaVecino as e:
                self.assertIn(e.codigo, (409, 502))
        with ThreadPoolExecutor(8) as grupo:
            list(grupo.map(a_la_vez, range(16)))
        self.revisar()
        self.assertEqual(self.pedir("GET")["vigente"]["id"], id)

    def test_todos_los_campos_de_todos_los_documentos(self):
        probados = 0
        for d in [*L["inicio"], L["anexo_firmado"][0]]:  # con un registro nuevo para cada documento, porque cada campo deja varias versiones
            with self.subTest(d["nombre"]), tempfile.TemporaryDirectory() as t, Backend(sin=SIN, empresas=(EMPRESA,), pronostico=Path(t) / "v.sqlite") as b:
                b.primera_version(OBRA, L["inicio"], JEFE)
                vistos = set()
                for donde, cambiar in cambios_de({"contenido": d["contenido"]}):
                    campo = (*(k for k in donde if isinstance(k, str)), cambiar.__code__.co_code)  # cada campo y cada forma de cambiarlo, una vez: no por cada partida. Eso lo recorre la prueba del supervisor
                    if len(donde) > 1 and campo not in vistos:
                        vistos.add(campo)
                        otro = copy.deepcopy(d)
                        aplicar(otro, donde, cambiar)
                        probados += 1
                        try:
                            b.pronostico("POST", "/documentos", cuerpo={"obra_id": OBRA, "documentos": [otro]})
                        except FallaVecino as e:
                            self.assertEqual(e.codigo, 422, (donde, e.detalle))  # no se puede usar: no entró
                con = sqlite3.connect(Path(t) / "v.sqlite")
                vigentes = con.execute("select e.que, e.quien from estados e join versiones v on v.id = e.version_id where v.tipo = 'pronostico' and e.estado = 'vigente'").fetchall()
                con.close()
                self.assertEqual(vigentes, [("aprobada", JEFE)])
        self.assertGreater(probados, 120)


class CambiarLasReglas(ConBunker):
    """Los umbrales y el contrato que rigen son los que aprobó una persona."""

    def setUp(self):
        super().setUp()
        self.partir()
        self.espera_a_una_persona(self.ciclo_con(mala()))

    def test_subir_el_umbral(self):
        for d in (holgada(), holgada(nombre="otros-supuestos.json"), holgada(nombre="mas-supuestos.json", reemplaza=["supuestos-de-la-obra.json"])):
            r = self.llega([d])
            self.assertEqual(r["documentos"][0]["resultado"], "a_revisar")
            self.assertIn("pronostico/documentos_por_revisar", r["ciclo"]["avisos"])
            self.assertIn("el umbral es 10", ". ".join(r["ciclo"]["por_revisar"]["motivos"]))  # rige el anterior
        self.assertEqual([x[2] for x in self.documentos("configuracion")], ["vigente", "reemplazado", "reemplazado", "a_revisar"])

    def test_por_la_carpeta_de_entrada(self):
        self.dejar(holgada(), "supuestos.json")
        r = self.pedir("POST", "/entrada")
        self.assertEqual([a["resultado"] for a in r["archivos"]], ["a_revisar"])
        self.espera_a_una_persona(r["ciclo"])

    def test_al_aprobarla_el_pronostico_igual_espera_y_la_nombra(self):
        c = self.b.decidir_version(OBRA, self.llega([holgada()])["documentos"][0]["id"], "aprobar", JEFE)["ciclo"]
        self.espera_a_una_persona(c)
        self.assertIn("configuracion/supuestos-de-la-obra.json (umbral_dias, umbral_uf)", c["motivo"])

    def test_un_contrato(self):
        r = self.llega(contrato_blando())
        self.assertEqual(r["documentos"][0]["resultado"], "a_revisar")
        self.assertEqual(r["ciclo"]["por_revisar"]["fecha_comprometida"], "2027-02-15")  # se calcula con el que rige
        c = self.b.decidir_version(OBRA, r["documentos"][0]["id"], "aprobar", JEFE)["ciclo"]
        self.espera_a_una_persona(c)
        self.assertIn("contrato/contrato.pdf (", c["motivo"])


class Motivos(ConBunker):
    def test_lo_que_tiene_que_mirar_la_persona(self):
        self.partir()
        medir = lambda fecha, informe=None, **campos: [uno(L["medicion_diciembre"], "gantt") | {"contenido": {"datos": {"fecha_avance": fecha, "gasto_general_dia_clp": None, "partidas": [
            p | (campos if p["id"] == "obra_gruesa" else {}) for p in uno(L["medicion_diciembre"], "gantt")["contenido"]["datos"]["partidas"]]}}}, uno(L["medicion_diciembre"], "respaldo", fecha=informe or fecha)]
        for caso, docs, frase in (("chico", medir("2026-12-04"), "Cambio chico, dentro del umbral"), ("grande", mala(), "Cambia 11 días contra la versión 1"), ("programa corrido", [corrida()], "gantt/programa-de-obra.mpp ("),
                                  ("medición vieja", medir("2026-11-10"), "La medición es anterior a la de la versión aprobada"), ("futura", medir("2027-12-04"), "fecha futura"),
                                  ("otro día", medir("2026-12-04", "2026-11-20"), "el informe que lo respalda es del 2026-11-20"), ("término real suelto", medir("2026-12-04", termino_real="2026-12-04"), "planificacion/obra_gruesa/termino_real"),
                                  ("programado", medir("2026-12-04", avance_programado_pct=50), "El avance programado declarado no es el que dan las fechas"), ("anexo", anexo(400), "anexo/anexo-1-aumento-de-plazo.pdf (es nuevo)")):
            with self.subTest(caso):
                c = self.ciclo_con(docs)
                self.espera_a_una_persona(c)
                self.assertIn(frase, ". ".join(c["por_revisar"]["motivos"]))

    def test_una_configuracion_floja_desde_el_principio(self):
        c = self.ciclo_con([holgada() if d["tipo"] == "configuracion" else d for d in L["inicio"]])
        self.assertEqual((c["resultado"], c["vigente"]), ("a_revisar", None))
        self.assertIn("los umbrales (9999 días y 999999 UF)", c["motivo"])

    def test_una_cifra_que_antes_no_existia(self):
        docs = copy.deepcopy(L["inicio"])
        multa = next(d for d in docs if d["tipo"] == "contrato")["contenido"]["datos"]["condiciones"]["multa"]
        multa["confirmada_por"] = None
        self.assertIsNone(self.partir(docs)["vigente"]["costo_uf"]["total"]["max"])
        multa["confirmada_por"] = "Administrador de contrato"
        c = self.b.decidir_version(OBRA, self.llega([uno(docs, "contrato")])["documentos"][0]["id"], "aprobar", JEFE)["ciclo"]
        self.assertEqual((c["resultado"], c["vigente"]["version"]), ("a_revisar", 1))
        self.assertIn("Falta la cifra en UF", c["motivo"])


class NoSeConfirmaSolo(ConBunker):
    def test_un_respaldo_escrito_a_mano_no_dice_confirmada(self):
        self.partir()
        g = uno(L["medicion_diciembre"], "gantt")
        avances = {f"planificacion/{p['id']}/avance_pct": p["avance_pct"] for p in g["contenido"]["datos"]["partidas"]}
        c = self.ciclo_con([g, {"tipo": "respaldo", "nombre": "cualquiera.pdf", "contenido": {"respaldos": avances}, "confianza": 1, "fuente": "Inspección que nadie verificó", "fecha": "2026-12-19"}])
        self.assertEqual(c["por_revisar"]["comprobacion"], "coincide")
        self.assertNotIn('"confirmada"', json.dumps([c, self.pedir("GET", "/historial"), self.pedir("GET")]))
        self.assertNotIn("comprobación confirmada", json.dumps(self.b.avisos(), ensure_ascii=False))
        t = self.b.pronostico("GET", "/traza", params={"obra_id": OBRA, "version_id": c["por_revisar"]["id"]})
        self.assertIn("No se sabe quién cargó cada documento", t["comprobacion"]["detalle"])


class NadaAMedias(ConBunker):
    def volver(self, n):
        u = urlsplit(self.b.urls[n])
        s = _reservar((u.hostname, u.port))
        self.b._procesos[n] = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--fd", str(s.fileno()), "--log-level", "warning"], cwd=AQUI / self.b.carpetas[n], env=self.b._entorno(n),
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=[s.fileno()])
        s.close()
        self.b._esperar(n)

    def test_si_se_corta_despues_de_registrar_la_entrada_se_retoma(self):
        self.partir()
        for d in L["medicion_diciembre"]:
            self.dejar(d)
        self.b._procesos["historico"].send_signal(signal.SIGKILL)
        self.b._procesos["historico"].wait()
        detalle = self.falla(502, lambda: self.pedir("POST", "/entrada"))
        abiertos = lambda: [a["clave"] for a in self.b.avisos() if a["estado"] != "resuelto"]
        con_aviso, aviso = abiertos(), next(a for a in self.b.avisos() if a["clave"] == "pronostico/sin_calcular")
        self.volver("historico")
        r = self.pedir("POST", "/entrada")
        self.assertEqual((r["archivos"], r["ciclo"] and (r["ciclo"]["resultado"], r["ciclo"]["por_revisar"]["version"])), ([], ("a_revisar", 2)))
        self.assertIn("hay que volver a correr el ciclo", detalle)
        self.assertNotIn("sigue vigente", aviso["texto"])
        self.assertIn("pronostico/sin_calcular", con_aviso)
        self.assertNotIn("pronostico/sin_calcular", abiertos())
        self.assertIsNone(self.pedir("POST", "/entrada")["ciclo"])  # ya está al día: no corre nada

    def test_se_ve_si_el_pronostico_esta_viejo(self):
        self.partir()
        self.assertTrue(self.pedir("GET")["al_dia"])
        self.b.apagar("economia")
        self.llega(L["medicion_diciembre"])
        self.assertFalse(self.pedir("GET")["al_dia"])

    def test_una_lista_con_uno_malo_no_deja_nada(self):
        self.partir()
        antes = self.pedir("GET", "/historial")["documentos"]
        sin_contrato = uno(L["anexo_firmado"], "anexo", anexo_de="no-existe.pdf")
        for caso, malo in {"mal formado": {"tipo": "gantt"}, "ni siquiera una ficha": "x", "no calza": sin_contrato, "repetido": L["medicion_diciembre"][0]}.items():
            with self.subTest(caso):
                detalle = self.falla(422, lambda: self.llega([*L["medicion_diciembre"], malo]))
                self.assertEqual(self.pedir("GET", "/historial")["documentos"], antes)
                self.assertIn("Documento 4", detalle)

    def test_decir_despues_cual_vale_deja_una_vigente(self):
        self.partir()
        otra = uno(L["inicio"], "gantt", nombre="otra-gantt.mpp")
        otra["contenido"]["nota"] = "x"
        self.assertEqual(self.ciclo_con([otra])["resultado"], "sin_version")
        r = self.llega([otra | {"reemplaza": ["programa-de-obra.mpp"]}])
        self.assertEqual((r["documentos"][0]["resultado"], r["ciclo"]["resultado"], r["ciclo"]["alertas"]), ("vigente", "a_revisar", []))
        self.assertEqual([x[0] for x in self.documentos("gantt") if x[2] == "vigente"], ["otra-gantt.mpp"])
        self.assertEqual(self.llega([otra])["documentos"][0]["resultado"], "sin_cambios")


class Danos(ConBunker):
    def danar(self, tipo, estado, falta=False):
        d = next(d for d in self.pedir("GET", "/historial")["documentos"] if d["tipo"] == tipo and d["estado"] == estado)
        archivo = Path(f"{self.ruta}.contenidos") / d["hash_contenido"]
        archivo.unlink() if falta else archivo.write_bytes(b"{}")

    def viejo_danado(self, falta):
        self.partir()
        self.b.decidir_version(OBRA, self.ciclo_con(L["medicion_diciembre"])["por_revisar"]["id"], "aprobar", JEFE)
        self.danar("gantt", "reemplazado", falta)
        c = self.pedir("POST", "/ciclo")
        self.assertEqual((c["resultado"], c["vigente"]["version"]), ("sin_cambios", 2))
        self.assertTrue(any("gantt programa-de-obra.mpp v1, reemplazado" in a for a in c["alertas"]), c["alertas"])
        self.assertIn("pronostico/documentos", c["avisos"])
        self.assertEqual([x["documento"] for x in self.pedir("GET")["danadas"]], ["gantt programa-de-obra.mpp v1"])
        self.assertEqual(len(self.pedir("GET", "/historial")["pronosticos"]), 2)
        self.assertGreater(self.pedir("GET", "/exposicion")["total_uf"], 0)

    def test_uno_viejo_danado_no_bota_lo_vigente_y_se_dice_cual(self):
        self.viejo_danado(falta=False)

    def test_tampoco_si_falta(self):
        self.viejo_danado(falta=True)

    def test_uno_vigente_danado_no_se_usa_y_se_repone_mandandolo_de_nuevo(self):
        self.partir()
        self.danar("gantt", "vigente")
        c = self.pedir("POST", "/ciclo")
        self.assertEqual((c["resultado"], c["vigente"]["version"]), ("sin_version", 1))
        self.assertIn("programa-de-obra.mpp cambió después de registrarlo", c["motivo"])
        self.assertEqual(self.ciclo_con([uno(L["inicio"], "gantt")])["resultado"], "sin_cambios")
        self.assertEqual(self.pedir("GET")["danadas"], [])

    def test_si_se_dana_el_pronostico_vigente_el_siguiente_lo_ve_una_persona(self):
        self.partir()
        con = sqlite3.connect(self.ruta)
        self.addCleanup(con.close)
        h = con.execute("select hash_contenido from versiones where tipo = 'pronostico'").fetchone()[0]
        (Path(f"{self.ruta}.contenidos") / h).write_bytes(b"{}")
        c = self.ciclo_con(L["medicion_diciembre"])
        self.assertEqual((c["resultado"], c["vigente"], c["por_revisar"]["version"]), ("a_revisar", None, 2))
        self.assertEqual(self.pedir("GET", "/exposicion")["sin_cifra"], [OBRA])
        self.assertEqual(self.b.decidir_version(OBRA, c["por_revisar"]["id"], "aprobar", JEFE)["ciclo"]["vigente"]["version"], 2)

    def test_no_se_aprueba_si_un_original_cambio_mientras_esperaba(self):
        for lote in (L["inicio"], mala()):
            for d in lote:
                self.dejar(d)
            id = self.pedir("POST", "/entrada")["ciclo"]["por_revisar"]["id"]
            if lote is L["inicio"]:
                self.b.decidir_version(OBRA, id, "aprobar", JEFE)
        gantt = next(d for d in self.pedir("GET", "/historial")["documentos"] if d["tipo"] == "gantt" and d["estado"] == "vigente")
        original = Path(f"{self.ruta}.archivos") / EMPRESA / OBRA / "originales" / gantt["original"]["huella"]
        bueno = original.read_bytes()
        original.write_bytes(b"{}")
        detalle = self.falla(409, lambda: self.b.decidir_version(OBRA, id, "aprobar", JEFE))
        self.assertIn("No se aprueba: programa-de-obra.mpp.json cambió después de registrarlo", detalle)
        self.assertEqual(self.pedir("GET")["vigente"]["version"], 1)
        original.write_bytes(bueno)
        self.assertEqual(self.b.decidir_version(OBRA, id, "aprobar", JEFE)["version"]["estado"], "vigente")


class LaBaseYLasLlaves(ConBunker):
    def test_reemplazar_una_fila_desde_otra_conexion(self):
        for d in L["inicio"]:
            self.dejar(d)
        id = self.pedir("POST", "/entrada")["ciclo"]["por_revisar"]["id"]
        self.b.decidir_version(OBRA, id, "aprobar", JEFE)
        con = sqlite3.connect(self.ruta)
        self.addCleanup(con.close)
        for tabla in ("versiones", "estados", "historico", "entradas"):
            columnas = [x[1] for x in con.execute(f"pragma table_info({tabla})")]
            for caso, elegidas in {"mismo id": columnas, "misma clave, otro id": columnas[1:]}.items():
                if caso != "mismo id" and tabla in ("estados", "historico"):
                    continue  # su única clave es el id: sin él, es una fila nueva
                antes = con.execute(f"select * from {tabla}").fetchall()
                self.assertTrue(antes)
                with self.subTest(tabla=tabla, caso=caso), self.assertRaisesRegex(sqlite3.IntegrityError, "Solo se agrega"):
                    con.execute(f"insert or replace into {tabla} ({', '.join(elegidas)}) select {', '.join(elegidas)} from {tabla} limit 1")
                con.rollback()
                self.assertEqual(con.execute(f"select * from {tabla}").fetchall(), antes)

    def test_con_la_llave_del_supervisor_no_se_aprueba(self):
        self.partir()
        id, datos = self.ciclo_con(mala())["por_revisar"]["id"], self.b.urls["datos"]
        permiso = llamar("POST", datos + "/v1/corridas", "datos", llave=self.b._servicio["datos"], cuerpo={"tenant_id": EMPRESA, "obra_id": OBRA, "agente": "supervisor"})["permiso"]
        pedir = lambda **mas: llamar("POST", f"{datos}/v1/versiones/{id}/decision", "datos", llave=self.b._hacia_datos["supervisor"], permiso=permiso, cuerpo={"decision": "aprobar", "cargo": "Gerente general", **mas})
        self.falla(422, pedir)
        self.falla(403, lambda: pedir(llave_persona="x" * 40))
        self.assertEqual(self.pedir("GET")["vigente"]["version"], 1)


class Calculo(ConBunker):
    """Las cifras, a mano: precio 62.000 UF y multa de 0,05 % al día son 31 UF por día."""

    def setUp(self):
        super().setUp()
        self.docs = copy.deepcopy(L["inicio"])
        self.de = lambda tipo: next(d["contenido"] for d in self.docs if d["tipo"] == tipo)

    def test_un_tope_sin_confirmar_lo_ve_una_persona(self):
        self.de("contrato")["datos"]["condiciones"]["tope_multa"] |= {"valor": 0.1, "confirmada_por": None}
        self.de("respaldo")["respaldos"]["contratos/condiciones/tope_multa"] = 0.1
        c = self.ciclo_con(self.docs)
        self.assertEqual((c["resultado"], (c["por_revisar"] or c["vigente"])["costo_uf"]["multa"]), ("a_revisar", {"min": 62, "max": 155}))
        self.assertIn("tope", c["motivo"])

    def test_si_el_contrato_vence_antes_que_el_programa_se_avisa(self):
        self.de("contrato")["plazo"]["fecha_termino"] = self.de("respaldo")["respaldos"]["contratos/plazo/fecha_termino"] = "2027-02-05"
        for p in self.de("gantt")["datos"]["partidas"]:
            p["avance_pct"] = {"obra_gruesa": 90, "instalaciones": 51, "ventanas": 31}.get(p["id"], 0)
        next(d for d in self.docs if d["nombre"] == "informe-inspeccion.pdf")["contenido"]["respaldos"] = {"planificacion/obra_gruesa/avance_pct": 90, "planificacion/instalaciones/avance_pct": 51, "planificacion/ventanas/avance_pct": 31}
        c = self.partir(self.docs)
        v = c["vigente"]
        self.assertEqual((v["desvio_dias"], v["dias_con_multa"], v["costo_uf"]["multa"]), ({"min": 0, "max": 0}, {"min": 10, "max": 10}, {"min": 310, "max": 310}))
        self.assertTrue(v["accion"]["externa"])
        self.assertIn("pronostico/carta", c["avisos"])


class Apagado(unittest.TestCase):
    def test_apagado_no_deja_nada(self):
        with Backend(sin=SIN) as b:
            b.revisar()
            antes = b.avisos()
            obra, documento = {"obra_id": "edificio"}, uno(L["inicio"], "gantt")
            for metodo, ruta, mas in (("POST", "/ciclo", {"params": obra}), ("POST", "/entrada", {"params": obra}), ("POST", "/documentos", {"cuerpo": obra | {"documentos": [documento]}}), ("GET", "", {"params": obra}), ("GET", "/historial", {"params": obra}),
                                      ("GET", "/exposicion", {"params": obra})):
                with self.subTest(ruta), self.assertRaises(FallaVecino) as e:
                    b.pronostico(metodo, ruta, **mas)
                self.assertEqual(e.exception.codigo, 503)
            with self.assertRaises(FallaVecino) as e:
                b.decidir_version("edificio", 1, "aprobar", JEFE)
            self.assertEqual((e.exception.codigo, b.avisos()), (503, antes))

    def test_encendido_tampoco_toca_una_obra_que_no_guarda_versiones(self):
        with tempfile.TemporaryDirectory() as t, Backend(sin=SIN, pronostico=Path(t) / "v.sqlite") as b:
            for ruta in ("/ciclo", "/entrada"):
                with self.subTest(ruta), self.assertRaises(FallaVecino) as e:
                    b.pronostico("POST", ruta, params={"obra_id": "edificio"})
                self.assertEqual(e.exception.codigo, 409)
            self.assertEqual(b.avisos(), [])


class DriveAMedias(unittest.TestCase):
    def test_no_enciende_y_dice_que_falta(self):
        with patch.dict("os.environ", {"BUNKER_DRIVE_UNIDAD": "unidad", "BUNKER_DRIVE_CARPETA": "carpeta"}), tempfile.TemporaryDirectory() as t, self.assertRaisesRegex(RuntimeError, "Falta BUNKER_DRIVE_LLAVE"):
            with Backend(sin=SIN, empresas=(EMPRESA,), pronostico=Path(t) / "v.sqlite"):
                pass


if __name__ == "__main__":
    unittest.main()
