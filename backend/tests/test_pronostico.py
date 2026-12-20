"""El ciclo del pronóstico con todos los servicios de verdad. Empresa, obras y documentos inventados."""
import copy
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402
from levantar import Backend  # noqa: E402
from mostrar_pronostico import EMPRESA, OBRA, SIN, llegadas  # noqa: E402

L = llegadas(OBRA)


class Pronostico(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.b = self.enterContext(Backend(sin=SIN, empresas=(EMPRESA, "constructora-dos"), pronostico=self.carpeta / "v.sqlite"))

    def llega(self, documentos, obra=OBRA):
        return self.b.pronostico("POST", "/documentos", cuerpo={"obra_id": obra, "documentos": documentos})["ciclo"]

    def falla(self, codigo, hacer):
        with self.assertRaises(FallaVecino) as e:
            hacer()
        self.assertEqual(e.exception.codigo, codigo)

    def historial(self):
        return self.b.pronostico("GET", "/historial", params={"obra_id": OBRA})

    def test_el_ciclo_completo(self):
        c = self.llega(L["inicio"])
        self.assertEqual((c["resultado"], c["vigente"], c["por_revisar"]["desvio_dias"], c["falto"], c["alertas"]), ("a_revisar", None, {"min": 2, "max": 5}, [], []))
        self.assertIn("Es la primera versión: fija el programa, el contrato y los umbrales (10 días y 600 UF)", c["motivo"])
        self.assertEqual({n: x["estado"] for n, x in c["lecturas"].items()}, {"planificacion": "ok", "caja": "ok", "contratos": "ok"})
        self.assertEqual(c["lecturas"]["caja"]["costos"]["costo_real_uf"], 26400)
        # El mismo estimador y el agente de planificación cuentan igual los días de una partida
        self.assertTrue(any("entre 2 y 5 días" in h["titulo"] for h in c["lecturas"]["planificacion"]["hallazgos"]))

        c = self.b.decidir_version(OBRA, c["por_revisar"]["id"], "aprobar", "Gerente general")["ciclo"]
        self.assertEqual((c["resultado"], c["vigente"]["version"]), ("sin_cambios", 1))

        c = self.llega(L["medicion_diciembre"])  # chica y coincide: igual espera a una persona
        self.assertEqual((c["resultado"], c["vigente"]["version"], c["por_revisar"]["desvio_dias"], len(c["por_revisar"]["motivos"])), ("a_revisar", 1, {"min": 6, "max": 11}, 1))
        self.assertIn("presupuesto/control-de-costos.xlsx (", c["motivo"])  # los costos no tienen otro documento que los respalde
        self.assertEqual(self.b.pronostico("POST", "/ciclo", params={"obra_id": OBRA})["resultado"], "sin_cambios")  # repetir no crea versiones

        c = self.llega(L["medicion_mala"])
        self.assertEqual((c["resultado"], c["vigente"]["version"], c["por_revisar"]["version"], c["por_revisar"]["desvio_dias"]), ("a_revisar", 1, 3, {"min": 12, "max": 20}))
        self.assertIn("el umbral es 10", c["motivo"])
        self.assertIn("pronostico/por_revisar", c["avisos"])
        aprobar = lambda **k: self.b.decidir_version(OBRA, c["por_revisar"]["id"], "aprobar", "Administrador de obra", **k)
        self.falla(403, lambda: aprobar(persona="x" * 40))
        self.falla(403, lambda: aprobar(persona=self.b.llave()))  # la de la empresa no alcanza
        self.falla(403, lambda: aprobar(persona=self.b._persona["constructora-dos"]))  # ni la de una persona de otra empresa
        self.assertEqual(aprobar()["ciclo"]["vigente"]["version"], 3)
        self.falla(409, aprobar)

        # La carta: aprobarla no envía nada y no cambia el pronóstico
        carta = next(a for a in self.b.avisos() if a["clave"] == "pronostico/carta")
        self.assertEqual((carta["estado"], carta["enviado"], carta["para"]), ("por_decidir", False, "Administrador de contrato"))
        r = llamar("POST", self.b.urls["notificaciones"] + "/v1/avisos/decision", "notificaciones", llave=self.b.llave(), cuerpo={
            "obra_id": OBRA, "clave": carta["clave"], "decision": "aprobado", "huella": carta["huella"], "cargo": carta["para"]})
        self.assertFalse(r["enviado"])
        c = self.b.pronostico("POST", "/ciclo", params={"obra_id": OBRA})
        self.assertEqual((c["resultado"], c["vigente"]["version"]), ("sin_cambios", 3))

        # El anexo firmado mueve la fecha comprometida y la multa. El atraso real sigue igual
        antes, c = c["vigente"], self.llega(L["anexo_firmado"])
        nuevo = c["por_revisar"]
        self.assertEqual(nuevo["desvio_dias"], antes["desvio_dias"])
        self.assertEqual((antes["dias_con_multa"], nuevo["dias_con_multa"]), ({"min": 12, "max": 20}, {"min": 0, "max": 8}))
        self.assertLess(nuevo["costo_uf"]["multa"]["max"], antes["costo_uf"]["multa"]["max"])

        h = self.historial()
        self.assertEqual([(p["version"], p["estado"]) for p in h["pronosticos"]], [(1, "reemplazado"), (2, "reemplazado"), (3, "vigente"), (4, "a_revisar")])
        aprobada = [e for e in h["eventos"] if e["que"] == "aprobada"][-1]
        self.assertEqual((aprobada["quien"], aprobada["de_version"], aprobada["a_version"]), ("Administrador de obra", "pronostico v1, pronostico v2", "pronostico v3"))

        # Cada número llega a un documento del registro, con la misma huella
        huellas = {d["id"]: d["hash_contenido"] for d in h["documentos"]}
        t = self.b.pronostico("GET", "/traza", params={"obra_id": OBRA, "version_id": nuevo["id"]})
        origenes = [u["origen"] for n in t["numeros"] for u in n["usa"]]
        self.assertTrue(all(huellas[o["id"]] == o["hash_contenido"] if "documento" in o else o["url"] for o in origenes))
        self.assertIn("anexo/anexo-1-aumento-de-plazo.pdf", {o.get("documento") for o in origenes})

        # La llave de la persona no quedó guardada en ninguna parte del registro ni salió en las respuestas
        persona = self.b._persona[EMPRESA]
        self.assertNotIn(persona, json.dumps([h, c, t]))
        for archivo in self.carpeta.rglob("*"):
            self.assertFalse(archivo.is_file() and persona.encode() in archivo.read_bytes(), archivo)

    def test_el_mismo_documento_en_los_dos_lados_no_confirma(self):
        docs = copy.deepcopy(L["inicio"])
        gantt, informe = next(d for d in docs if d["tipo"] == "gantt"), next(d for d in docs if d["nombre"] == "informe-inspeccion.pdf")
        gantt["contenido"] |= informe["contenido"]  # la Gantt trae su propio «respaldo»
        copia = [gantt | {"tipo": "respaldo", "nombre": "informe.pdf", "fuente": "Otra fuente"} if d is informe else d for d in docs]  # y llega otra vez, con otro nombre y otra fuente
        self.falla(422, lambda: self.llega(copia))
        informe["fuente"] = gantt["fuente"]  # o el informe es de los mismos que hicieron la Gantt
        c = self.llega(docs)
        self.assertEqual((c["resultado"], c["vigente"], c["por_revisar"]["comprobacion"]), ("a_revisar", None, "sin_contraste"))
        self.assertIn("Sin segunda fuente para: planificacion/obra_gruesa/avance_pct", c["motivo"])

    def test_si_otra_fuente_dice_algo_distinto_se_dice(self):
        docs = copy.deepcopy(L["inicio"])
        next(d for d in docs if d["nombre"] == "informe-inspeccion.pdf")["contenido"]["respaldos"]["planificacion/obra_gruesa/avance_pct"] = 70
        c = self.llega(docs)
        self.assertEqual((c["resultado"], c["por_revisar"]["comprobacion"]), ("a_revisar", "contradicha"))

    def test_dos_gantt_vigentes_se_reportan_y_el_pronostico_anterior_sigue(self):
        self.b.primera_version(OBRA, L["inicio"])
        otra = copy.deepcopy(next(d for d in L["medicion_diciembre"] if d["tipo"] == "gantt")) | {"nombre": "otra-gantt.mpp"}
        c = self.llega([otra])
        self.assertEqual((c["resultado"], c["vigente"]["version"], c["lecturas"]["planificacion"]["estado"]), ("sin_version", 1, "error"))
        self.assertIn("Hay 2 documentos vigentes de tipo gantt", c["motivo"])
        c = self.llega([otra | {"reemplaza": ["programa-de-obra.mpp"], "fecha": "2026-12-05", "contenido": otra["contenido"] | {"nota": "dice cuál vale"}}])
        self.assertEqual(c["alertas"], [])
        self.assertIn(("resuelta", "historico"), [(e["que"], e["quien"]) for e in self.historial()["eventos"]])

    def test_sin_la_fuente_externa_no_se_publica_y_lo_anterior_sigue(self):
        self.b.primera_version(OBRA, L["inicio"])
        self.b.apagar("economia")
        c = self.llega(L["medicion_diciembre"])
        self.assertEqual((c["resultado"], c["vigente"]["version"]), ("sin_version", 1))

    def test_un_documento_malo_no_reemplaza_al_bueno(self):
        self.b.primera_version(OBRA, L["inicio"])
        mala = copy.deepcopy(next(d for d in L["inicio"] if d["tipo"] == "gantt"))
        mala["contenido"]["datos"]["partidas"][0]["depende_de"] = ["recepcion"]
        self.falla(422, lambda: self.llega([mala]))
        self.assertEqual([d["version"] for d in self.historial()["documentos"] if d["tipo"] == "gantt"], [1])

    def test_lo_que_una_persona_rechaza_no_vuelve_a_aparecer(self):
        self.b.primera_version(OBRA, L["inicio"])
        id = self.llega(L["medicion_mala"])["por_revisar"]["id"]
        c = self.b.decidir_version(OBRA, id, "rechazar", "Administrador de obra", "La medición está mal")["ciclo"]
        self.assertEqual((c["resultado"], c["motivo"], c["vigente"]["version"], c["por_revisar"]), ("sin_cambios", "Una persona ya rechazó este mismo cálculo", 1, None))

    def dejar(self, nombre, contenido):
        carpeta = self.carpeta / "v.sqlite.archivos" / EMPRESA / OBRA / "entrada"
        (carpeta / nombre).parent.mkdir(parents=True, exist_ok=True)
        (carpeta / nombre).write_bytes(contenido if isinstance(contenido, bytes) else json.dumps(contenido).encode())

    def revisar_entrada(self):
        return self.b.pronostico("POST", "/entrada", params={"obra_id": OBRA})

    def test_la_carpeta_de_entrada(self):
        """Sin Drive configurado usa una carpeta local, con las mismas reglas."""
        for d in L["inicio"]:
            self.dejar(d["nombre"] + ".json", d)
        self.dejar("Plano estructural.dwg", b"contenido que nadie sabe leer")
        self.dejar("presupuesto-roto.json", L["inicio"][4] | {"contenido": {"datos": {"fecha_avance": "2026-12-01", "partidas": []}}})
        r = self.revisar_entrada()
        self.assertEqual((len(r["archivos"]), r["quedan"], r["falla"]), (9, 0, None))
        self.assertEqual((r["ciclo"]["resultado"], r["ciclo"]["por_revisar"]["version"]), ("a_revisar", 1))
        self.b.decidir_version(OBRA, r["ciclo"]["por_revisar"]["id"], "aprobar", "Gerente general")
        esperan = {x["nombre"]: x["motivo"] for x in r["ciclo"]["sin_leer"]}
        self.assertEqual(esperan["plano-estructural.dwg"], "Bunker todavía no sabe leer archivos .dwg")
        self.assertIn("no se puede usar", esperan["presupuesto-roto.json"])
        self.assertIn("pronostico/sin_leer", r["ciclo"]["avisos"])
        r = self.revisar_entrada()
        self.assertEqual((r["archivos"], r["ciclo"]), ([], None))  # nada nuevo: no corre nada
        self.assertTrue(all(d["original"]["donde"].startswith("local:") for d in self.historial()["documentos"]))

        # Alguien cambia un original guardado: no se calcula con él y sigue el pronóstico anterior
        gantt = next(d for d in self.historial()["documentos"] if d["tipo"] == "gantt")
        (self.carpeta / "v.sqlite.archivos" / EMPRESA / OBRA / "originales" / gantt["original"]["huella"]).write_bytes(b"{}")
        c = self.b.pronostico("POST", "/ciclo", params={"obra_id": OBRA})
        self.assertEqual((c["resultado"], c["vigente"]["version"], c["lecturas"]["planificacion"]["estado"]), ("sin_version", 1, "error"))
        self.assertIn("programa-de-obra.mpp.json cambió después de registrarlo", c["motivo"])

    def test_la_entrada_ordenada_por_tema(self):
        """El mismo resultado que con los archivos sueltos. Lo que deja dudas espera a una persona y, cuando alguien lo mueve, entra."""
        en = {"contrato": "1-contratos", "configuracion": "1-contratos", "flujo_caja": "2-pagos-y-caja", "presupuesto": "2-pagos-y-caja", "respaldo": "4-programa", "gantt": "4-programa"}
        for d in L["inicio"]:
            self.dejar(f"{'3-materiales' if d['tipo'] == 'gantt' else '5-por-clasificar' if d['tipo'] == 'presupuesto' else en[d['tipo']]}/{d['nombre']}.json", d)
        self.dejar("1-contratos/plano.dwg", b"uno")
        self.dejar("4-programa/plano.dwg", b"otro")
        self.dejar("fotos/x.json", {})
        r = self.revisar_entrada()
        self.assertEqual((len(r["archivos"]), r["quedan"], r["falla"], r["ignoradas"], r["ciclo"]["resultado"]), (9, 0, None, ["fotos"], "sin_version"))
        esperan = {x["nombre"]: x["motivo"] for x in r["ciclo"]["sin_leer"]}
        self.assertEqual(set(esperan), {"3-materiales-programa-de-obra.mpp.json", "5-por-clasificar-control-de-costos.xlsx.json", "1-contratos-plano.dwg", "4-programa-plano.dwg"})
        self.assertIn("Está en 3-materiales, pero lo leído es un documento de tipo gantt", esperan["3-materiales-programa-de-obra.mpp.json"])
        self.assertIn("mismo nombre y distinto contenido en 4-programa", esperan["1-contratos-plano.dwg"])
        self.assertIn("fotos", next(a for a in self.b.avisos() if a["clave"] == "pronostico/carpetas")["texto"])
        self.assertEqual(self.revisar_entrada()["archivos"], [])

        entrada = self.carpeta / "v.sqlite.archivos" / EMPRESA / OBRA / "entrada"
        for de, a in (("3-materiales/programa-de-obra.mpp.json", "4-programa"), ("5-por-clasificar/control-de-costos.xlsx.json", "2-pagos-y-caja")):
            (entrada / de).rename(entrada / a / de.split("/")[1])
        r = self.revisar_entrada()
        self.assertEqual({(a["carpeta"], a["tipo"], a["resultado"]) for a in r["archivos"]}, {("4-programa", "gantt", "vigente"), ("2-pagos-y-caja", "presupuesto", "vigente")})
        self.assertEqual((r["ciclo"]["resultado"], r["ciclo"]["por_revisar"]["desvio_dias"]), ("a_revisar", {"min": 2, "max": 5}))
        self.assertEqual({x["nombre"] for x in r["ciclo"]["sin_leer"]}, {"1-contratos-plano.dwg", "4-programa-plano.dwg"})  # los movidos ya no esperan
        self.assertEqual({d["tipo"]: d["original"]["carpeta"] for d in self.historial()["documentos"] if d["estado"] == "vigente"}, en)

        for a in list((entrada / "1-contratos").glob("*.json")):  # moverlos después, con igual contenido, no los trae de nuevo
            a.rename(entrada / a.name)
        r = self.revisar_entrada()
        self.assertEqual((r["archivos"], r["ciclo"]), ([], None))

    def test_si_no_se_llega_a_drive_se_dice_y_nada_queda_a_medias(self):
        with unittest.mock.patch.dict("os.environ", {"BUNKER_DRIVE_LLAVE": "/no/existe/llave.json", "BUNKER_DRIVE_UNIDAD": "unidad", "BUNKER_DRIVE_CARPETA": "carpeta"}), tempfile.TemporaryDirectory() as t, \
                Backend(sin=SIN, empresas=(EMPRESA,), pronostico=Path(t) / "v.sqlite") as b:
            self.assertEqual([n for n in b.carpetas if any(k.startswith("BUNKER_DRIVE_") for k in b._entorno(n))], ["datos"])  # nadie más sabe dónde está la llave
            r = b.pronostico("POST", "/entrada", params={"obra_id": OBRA})
            self.assertEqual((r["archivos"], r["ciclo"]), ([], None))
            self.assertIn("Google Drive no responde", r["falla"])
            self.assertEqual(b.pronostico("GET", "/historial", params={"obra_id": OBRA})["documentos"], [])

    def test_la_exposicion_se_suma_por_empresa(self):
        uno = self.b.primera_version(OBRA, L["inicio"])["vigente"]["costo_uf"]["total"]["max"]
        dos = self.b.primera_version("bodega-mirador", llegadas("bodega-mirador")["inicio"])["vigente"]["costo_uf"]["total"]["max"]
        r = self.b.pronostico("GET", "/exposicion", params={"obra_id": OBRA})
        self.assertEqual((r["rut_empresa"], r["total_uf"], len(r["obras"])), ("99.999.999-9", round(uno + dos, 1), 2))

    def test_otra_empresa_no_ve_la_obra(self):
        self.falla(404, lambda: self.b.pronostico("GET", "/historial", empresa="constructora-dos", params={"obra_id": OBRA}))

    def test_nadie_llega_al_registro_con_la_llave_de_otro(self):
        """Con los servicios de verdad: economia ni siquiera tiene llave de datos, y el orquestador no usa el permiso que abre para el supervisor."""
        self.assertNotIn("economia", self.b._hacia_datos)
        entorno = self.b._entorno("economia")
        self.assertEqual([k for k in entorno if k.startswith("BUNKER_")], ["BUNKER_LLAVES"])
        self.assertEqual([n for n in self.b.carpetas if "BUNKER_LLAVES_PERSONA" in self.b._entorno(n)], ["datos", "supervisor"])
        datos, orquestador = self.b.urls["datos"], self.b._servicio["datos"]
        permiso = llamar("POST", datos + "/v1/corridas", "datos", llave=orquestador, cuerpo={"tenant_id": EMPRESA, "obra_id": OBRA, "agente": "supervisor"})["permiso"]
        for llave in (orquestador, self.b._servicio["economia"], self.b._hacia_datos["historico"], self.b._hacia_datos["caja"]):
            self.falla(403, lambda: llamar("POST", datos + "/v1/versiones", "datos", llave=llave, permiso=permiso, cuerpo={}))
            self.falla(403, lambda: llamar("GET", datos + "/v1/vigentes", "datos", llave=llave, permiso=permiso))


class LaDemoNoCambia(unittest.TestCase):
    def test_sin_pedirlo_no_aparece_nada_nuevo(self):
        b = Backend()
        [p.close() for p in b._puertos.values()]
        self.assertFalse({"historico", "economia"} & set(b.carpetas))
        self.assertFalse(any("BUNKER_VERSIONES" in b._entorno(n) or "BUNKER_LLAVES_PERSONA" in b._entorno(n) for n in b.carpetas))


if __name__ == "__main__":
    unittest.main()
