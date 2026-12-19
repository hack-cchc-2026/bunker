"""Lo que encontró una revisión independiente: formas de saltarse a la persona, de confirmarse solo o de dejar el pronóstico viejo. Cada una falló antes de corregirla."""
import copy
import json
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402
from levantar import AQUI, Backend, _reservar  # noqa: E402
from mostrar_pronostico import EMPRESA, OBRA, SIN, llegadas  # noqa: E402

L = llegadas(OBRA)
JEFE = "Administrador de obra"


def uno(lista, tipo, **mas):
    return copy.deepcopy(next(d for d in lista if d["tipo"] == tipo)) | mas


def mala():
    """13 a 18 días, con avance suficiente para que solo la frenen los umbrales."""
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
        """La primera versión, de 3 a 5 días, sigue vigente."""
        self.assertEqual((c["vigente"]["version"], c["vigente"]["desvio_dias"], bool(c["por_revisar"])), (1, {"min": 3, "max": 5}, True), c["motivo"])


class SaltarseALaPersona(ConBunker):
    """Con solo la llave de la empresa, ningún documento publica lo que ya esperaba a una persona."""

    def setUp(self):
        super().setUp()
        self.llega(L["inicio"])
        self.espera_a_una_persona(self.ciclo_con(mala()))

    def test_subir_el_umbral_no_publica(self):
        r = self.llega([holgada()])
        self.assertEqual([d["resultado"] for d in r["documentos"]], ["a_revisar"])
        self.espera_a_una_persona(r["ciclo"])
        self.assertIn("pronostico/documentos_por_revisar", r["ciclo"]["avisos"])
        self.assertIn("el umbral es 10", r["ciclo"]["por_revisar"]["cambios"][0]["motivo"])  # rige el anterior

    def test_tampoco_con_otro_nombre_ni_diciendo_que_reemplaza(self):
        for d in (holgada(nombre="otros-supuestos.json"), holgada(nombre="mas-supuestos.json", reemplaza=["supuestos-de-la-obra.json"])):
            r = self.llega([d])
            self.assertEqual(r["documentos"][0]["resultado"], "a_revisar")
            self.espera_a_una_persona(r["ciclo"])
        self.assertEqual([x[2] for x in self.documentos("configuracion")], ["vigente", "reemplazado", "a_revisar"])

    def test_tampoco_por_la_carpeta_de_entrada(self):
        self.dejar(holgada(), "supuestos.json")
        r = self.pedir("POST", "/entrada")
        self.assertEqual([a["resultado"] for a in r["archivos"]], ["a_revisar"])
        self.espera_a_una_persona(r["ciclo"])

    def test_una_persona_aprueba_la_configuracion_y_el_pronostico_lo_aprueba_aparte(self):
        id = self.llega([holgada()])["documentos"][0]["id"]
        c = self.b.decidir_version(OBRA, id, "aprobar", JEFE)["ciclo"]
        self.espera_a_una_persona(c)
        self.assertIn("ya esperaba a una persona", c["motivo"])
        self.assertEqual(self.b.decidir_version(OBRA, c["por_revisar"]["id"], "aprobar", JEFE)["ciclo"]["vigente"]["desvio_dias"]["max"], 18)

    def test_un_anexo_un_contrato_u_otra_medicion_tampoco(self):
        for caso, docs in {"anexo inventado": anexo(400), "contrato blando": contrato_blando(), "la medición anterior": L["medicion_diciembre"]}.items():
            with self.subTest(caso):
                self.espera_a_una_persona(self.ciclo_con(docs))

    def test_correr_el_programa_tampoco(self):
        self.espera_a_una_persona(self.ciclo_con([corrida()]))


class PrepararElTerreno(ConBunker):
    """Lo mismo, pero antes de que llegue la medición mala: cambiar contra qué se mide también lo ve una persona."""

    def probar(self, docs, frase):
        self.llega(L["inicio"])
        c = self.ciclo_con(docs)
        self.espera_a_una_persona(c)
        self.assertIn(frase, c["motivo"])

    def test_un_anexo(self):
        self.probar(anexo(400), "los aumentos de plazo")

    def test_el_contrato(self):
        self.probar(contrato_blando(), "la multa del contrato")

    def test_las_fechas_del_programa(self):
        self.probar([corrida(), uno(mala(), "respaldo")], "las fechas del programa")

    def test_una_obra_que_parte_si_entra_directo(self):
        c = self.ciclo_con([*L["inicio"], *L["anexo_firmado"]])
        self.assertEqual((c["resultado"], self.documentos("configuracion")[0][2]), ("vigente", "vigente"))


class NoSeConfirmaSolo(ConBunker):
    def test_un_respaldo_escrito_a_mano_no_dice_confirmada(self):
        self.llega(L["inicio"])
        g = uno(L["medicion_diciembre"], "gantt")
        avances = {f"planificacion/{p['id']}/avance_pct": p["avance_pct"] for p in g["contenido"]["datos"]["partidas"]}
        c = self.ciclo_con([g, {"tipo": "respaldo", "nombre": "cualquiera.pdf", "contenido": {"respaldos": avances}, "confianza": 1, "fuente": "Inspección que nadie verificó", "fecha": "2026-12-19"}])
        self.assertEqual(c["vigente"]["comprobacion"], "coincide")
        self.assertNotIn('"confirmada"', json.dumps([c, self.pedir("GET", "/historial"), self.pedir("GET")]))
        self.assertNotIn("comprobación confirmada", json.dumps(self.b.avisos(), ensure_ascii=False))
        t = self.b.pronostico("GET", "/traza", params={"obra_id": OBRA, "version_id": c["vigente"]["id"]})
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
        self.llega(L["inicio"])
        for d in L["medicion_diciembre"]:
            self.dejar(d)
        self.b._procesos["historico"].send_signal(signal.SIGKILL)
        self.b._procesos["historico"].wait()
        detalle = self.falla(502, lambda: self.pedir("POST", "/entrada"))
        abiertos = lambda: [a["clave"] for a in self.b.avisos() if a["estado"] != "resuelto"]
        con_aviso = abiertos()
        self.volver("historico")
        r = self.pedir("POST", "/entrada")
        self.assertEqual((r["archivos"], r["ciclo"] and (r["ciclo"]["resultado"], r["ciclo"]["vigente"]["version"])), ([], ("vigente", 2)))
        self.assertIn("el pronóstico no se actualizó", detalle)
        self.assertIn("pronostico/sin_calcular", con_aviso)
        self.assertNotIn("pronostico/sin_calcular", abiertos())
        self.assertIsNone(self.pedir("POST", "/entrada")["ciclo"])  # ya está al día: no corre nada

    def test_se_ve_si_el_pronostico_esta_viejo(self):
        self.llega(L["inicio"])
        self.assertTrue(self.pedir("GET")["al_dia"])
        self.b.apagar("economia")
        self.llega(L["medicion_diciembre"])
        self.assertFalse(self.pedir("GET")["al_dia"])

    def test_una_lista_con_uno_malo_no_deja_nada(self):
        self.llega(L["inicio"])
        antes = self.pedir("GET", "/historial")["documentos"]
        sin_contrato = uno(L["anexo_firmado"], "anexo", anexo_de="no-existe.pdf")
        for caso, malo in {"mal formado": {"tipo": "gantt"}, "ni siquiera una ficha": "x", "no calza": sin_contrato, "repetido": L["medicion_diciembre"][0]}.items():
            with self.subTest(caso):
                detalle = self.falla(422, lambda: self.llega([*L["medicion_diciembre"], malo]))
                self.assertEqual(self.pedir("GET", "/historial")["documentos"], antes)
                self.assertIn("Documento 4", detalle)

    def test_decir_despues_cual_vale_deja_una_vigente(self):
        self.llega(L["inicio"])
        otra = uno(L["inicio"], "gantt", nombre="otra-gantt.mpp")
        otra["contenido"]["nota"] = "x"
        self.assertEqual(self.ciclo_con([otra])["resultado"], "sin_version")
        r = self.llega([otra | {"reemplaza": ["programa-de-obra.mpp"]}])
        self.assertEqual((r["documentos"][0]["resultado"], r["ciclo"]["resultado"], r["ciclo"]["alertas"]), ("vigente", "vigente", []))
        self.assertEqual([x[0] for x in self.documentos("gantt") if x[2] == "vigente"], ["otra-gantt.mpp"])
        self.assertEqual(self.llega([otra])["documentos"][0]["resultado"], "sin_cambios")


class Danos(ConBunker):
    def danar(self, tipo, estado, falta=False):
        d = next(d for d in self.pedir("GET", "/historial")["documentos"] if d["tipo"] == tipo and d["estado"] == estado)
        archivo = Path(f"{self.ruta}.contenidos") / d["hash_contenido"]
        archivo.unlink() if falta else archivo.write_bytes(b"{}")

    def viejo_danado(self, falta):
        self.llega(L["inicio"])
        self.llega(L["medicion_diciembre"])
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
        self.llega(L["inicio"])
        self.danar("gantt", "vigente")
        c = self.pedir("POST", "/ciclo")
        self.assertEqual((c["resultado"], c["vigente"]["version"]), ("sin_version", 1))
        self.assertIn("programa-de-obra.mpp cambió después de registrarlo", c["motivo"])
        self.assertEqual(self.ciclo_con([uno(L["inicio"], "gantt")])["resultado"], "sin_cambios")
        self.assertEqual(self.pedir("GET")["danadas"], [])

    def test_si_se_dana_el_pronostico_vigente_el_siguiente_lo_ve_una_persona(self):
        self.llega(L["inicio"])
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
            c = self.pedir("POST", "/entrada")["ciclo"]
        id = c["por_revisar"]["id"]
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
        self.pedir("POST", "/entrada")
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
        self.llega(L["inicio"])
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
        self.assertEqual((c["resultado"], (c["por_revisar"] or c["vigente"])["costo_uf"]["multa"]), ("a_revisar", {"min": 93, "max": 155}))
        self.assertIn("tope", c["motivo"])

    def test_si_el_contrato_vence_antes_que_el_programa_se_avisa(self):
        self.de("contrato")["plazo"]["fecha_termino"] = self.de("respaldo")["respaldos"]["contratos/plazo/fecha_termino"] = "2027-02-05"
        for p in self.de("gantt")["datos"]["partidas"]:
            p["avance_programado_pct"] = p["avance_pct"]
        c = self.ciclo_con(self.docs)
        v = c["vigente"]
        self.assertEqual((v["desvio_dias"], v["dias_con_multa"], v["costo_uf"]["multa"]), ({"min": 0, "max": 0}, {"min": 10, "max": 10}, {"min": 310, "max": 310}))
        self.assertTrue(v["accion"]["externa"])
        self.assertIn("pronostico/carta", c["avisos"])


class DriveAMedias(unittest.TestCase):
    def test_no_enciende_y_dice_que_falta(self):
        with patch.dict("os.environ", {"BUNKER_DRIVE_UNIDAD": "unidad", "BUNKER_DRIVE_CARPETA": "carpeta"}), tempfile.TemporaryDirectory() as t, self.assertRaisesRegex(RuntimeError, "Falta BUNKER_DRIVE_LLAVE"):
            with Backend(sin=SIN, empresas=(EMPRESA,), pronostico=Path(t) / "v.sqlite"):
                pass


if __name__ == "__main__":
    unittest.main()
