import json
import os
import unittest
from unittest.mock import patch

from app import main
from app.corridas import VIGENCIA, Corridas, PermisoInvalido
from fastapi.testclient import TestClient

S, B = "s" * 32, "b" * 32
AGENTES = {n: n.ljust(32, "x") for n in ("caja", "financiamiento", "contratos", "supervisor", "sin_archivo")}


class Datos(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES": f"orquestador:{S},buzon:{B}," + ",".join(f"{n}:{x}" for n, x in AGENTES.items())}))
        self.enterContext(patch.dict(main.casos._avisos, clear=True))
        self.web = TestClient(main.app)

    def abrir(self, agente, tenant="constructora-demo", obra="edificio"):
        r = self.web.post("/v1/corridas", json={"tenant_id": tenant, "obra_id": obra, "agente": agente}, headers={"X-Bunker-Llave": S})
        self.dueno = {**getattr(self, "dueno", {}), r.json().get("permiso"): agente}
        return r

    def con(self, c, quien=None):
        return {"Authorization": f"Bearer {c['permiso']}", "X-Bunker-Llave": AGENTES[quien or self.dueno[c["permiso"]]]}

    def test_un_permiso_prestado_no_sirve(self):
        c = self.abrir("contratos").json()
        for quien in ("caja", "supervisor"):
            self.assertEqual(self.web.get("/v1/tema", headers=self.con(c, quien)).status_code, 403)
        self.assertEqual(self.web.get("/v1/tema", headers={**self.con(c), "X-Bunker-Llave": S}).status_code, 403)
        self.assertEqual(self.web.get("/v1/tema", headers={"Authorization": f"Bearer {c['permiso']}"}).status_code, 401)
        self.assertEqual(self.web.get("/v1/tema", headers=self.con(c)).status_code, 200)

    def test_solo_la_biblioteca_pregunta_de_quien_es_un_permiso(self):
        c, llave = self.abrir("caja").json(), "l" * 32
        pedir = lambda x, ruta="/v1/corrida", p=c["permiso"]: self.web.get(ruta, headers={"Authorization": f"Bearer {p}", "X-Bunker-Llave": x})
        with patch.dict(os.environ, {"BUNKER_LLAVES": os.environ["BUNKER_LLAVES"] + f",biblioteca:{llave}"}):
            self.assertEqual(pedir(llave).json(), {"tenant_id": "constructora-demo", "obra_id": "edificio", "run_id": c["run_id"], "agente": "caja"})
            for otra in (S, B, *AGENTES.values()):
                self.assertEqual(pedir(otra).status_code, 403)
            self.assertEqual(pedir(llave, p="inventado").status_code, 401)
            self.assertEqual([pedir(llave, r).status_code for r in ("/v1/tema", "/v1/respaldo?ref=caja/pago/dias_avisados")], [403, 403])
            self.web.delete(f"/v1/corridas/{c['run_id']}", headers={"X-Bunker-Llave": S})
            self.assertEqual(pedir(llave).status_code, 401)

    def test_un_correo_puede_empeorar_el_aviso_pero_no_mejorarlo(self):
        self.assertEqual(self.avisar(dias_avisados=60).status_code, 422)
        self.assertEqual(main.casos._avisos, {})
        self.assertEqual(self.avisar(dias_avisados=75).status_code, 201)

    def test_cada_empresa_ve_lo_suyo(self):
        for tenant, dias in (("constructora-demo", 75), ("constructora-dos", 30)):
            c = self.abrir("caja", tenant).json()
            r = self.web.get("/v1/tema", headers=self.con(c)).json()
            self.assertEqual((r["tenant_id"], r["run_id"], r["datos"]["pago"]["dias_avisados"]), (tenant, c["run_id"], dias))

    def test_obra_ajena_o_ruta_rara_no_existe(self):
        for tenant, obra in (("nadie", "edificio"), ("..", "ejemplos"), ("constructora-demo", "../constructora-dos/edificio")):
            self.assertEqual(self.abrir("caja", tenant, obra).status_code, 404)

    def test_un_agente_no_ve_otro_tema_ni_respaldos(self):
        c = self.abrir("sin_archivo").json()
        self.assertIsNone(self.web.get("/v1/tema", headers=self.con(c)).json()["datos"])
        self.assertEqual(self.web.get("/v1/respaldo", params={"ref": "caja/pago/dias_avisados"}, headers=self.con(c)).status_code, 403)

    def test_el_supervisor_ve_respaldos_y_no_temas(self):
        c = self.abrir("supervisor").json()
        self.assertEqual(self.web.get("/v1/tema", headers=self.con(c)).status_code, 403)
        pedir = lambda ref: self.web.get("/v1/respaldo", params={"ref": ref}, headers=self.con(c)).json()["respaldo"]
        self.assertEqual(pedir("caja/pago/dias_avisados")["valor"], 75)
        self.assertIsNone(pedir("caja/no/existe"))
        self.assertIsNone(pedir("../caja/pago"))

    def test_permiso_cerrado_vencido_o_falso(self):
        c = self.abrir("caja").json()
        self.web.delete(f"/v1/corridas/{c['run_id']}", headers={"X-Bunker-Llave": S})
        self.assertEqual(self.web.get("/v1/tema", headers=self.con(c)).status_code, 401)
        ahora = [0.0]
        corridas = Corridas(lambda: ahora[0])
        _, permiso = corridas.abrir("t", "o", "caja")
        self.assertNotIn(permiso, str(corridas._abiertas))  # solo queda la huella
        ahora[0] = VIGENCIA
        with self.assertRaises(PermisoInvalido):
            corridas.de(permiso)

    def avisar(self, llave=B, **mas):
        return self.web.post("/v1/avisos-de-pago", headers={"X-Bunker-Llave": llave}, json={
            "tenant_id": "constructora-demo", "obra_id": "edificio", "dias_avisados": 80, "fecha_aviso": "2026-12-19", "documento": "Correo", **mas})

    def test_el_buzon_ve_el_plazo_vigente(self):
        ver = lambda llave=B, obra="edificio": self.web.get("/v1/avisos-de-pago", headers={"X-Bunker-Llave": llave}, params={"tenant_id": "constructora-demo", "obra_id": obra})
        self.assertEqual((ver().json()["dias_avisados"], ver().json()["actualizado"]), (75, None))
        self.avisar()
        self.assertEqual((ver().json()["dias_avisados"], ver().json()["fecha_aviso"]), (80, "2026-12-19"))
        self.assertEqual(ver().json()["actualizado"], self.web.get("/v1/tema", headers=self.con(self.abrir("caja").json())).json()["actualizado"])
        self.assertEqual([ver(obra="no-existe").status_code, ver(llave=S).status_code], [404, 403])

    def test_un_aviso_de_pago_cambia_caja_y_financiamiento_con_su_respaldo(self):
        ver = lambda agente, **de: self.web.get("/v1/tema", headers=self.con(self.abrir(agente, **de).json())).json()
        antes, contratos = ver("caja"), ver("contratos")["datos"]
        self.assertEqual(self.avisar().status_code, 201)
        for tema in ("caja", "financiamiento"):
            r = ver(tema)
            self.assertEqual(r["datos"]["pago"], {"fecha_aviso": "2026-12-19", "dias_pactados": 30, "dias_avisados": 80})
            self.assertNotEqual(r["actualizado"], antes["actualizado"])
            s = self.web.get("/v1/respaldo", params={"ref": f"{tema}/pago/dias_avisados"}, headers=self.con(self.abrir("supervisor").json())).json()
            self.assertEqual(s["respaldo"], {"valor": 80, "documento": "Correo"})
        self.assertEqual(ver("contratos")["datos"], contratos)  # lo pactado no cambia por un correo
        self.assertEqual(ver("caja", tenant="constructora-dos")["datos"]["pago"]["dias_avisados"], 30)
        self.avisar(dias_avisados=90)
        self.assertEqual(ver("caja")["datos"]["pago"], ver("financiamiento")["datos"]["pago"])

    def test_los_ejemplos_dicen_el_mismo_pago_en_caja_y_financiamiento(self):
        for empresa in ("constructora-demo", "constructora-piloto"):
            for o in main.casos.obras(empresa):
                caja, financiamiento = (main.casos.tema(empresa, o["obra_id"], t)[1]["pago"] for t in ("caja", "financiamiento"))
                self.assertEqual(caja, financiamiento, (empresa, o["obra_id"]))

    def test_la_empresa_piloto_cambia_solo_lo_que_dice_el_readme(self):
        def hojas(x, ruta=""):
            pares = x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else None
            return {ruta: x} if pares is None else {k: v for clave, y in pares for k, v in hojas(y, f"{ruta}>{clave}").items()}
        demo, piloto = (hojas({str(a.relative_to(raiz)): json.loads(a.read_text(encoding="utf-8")) for a in raiz.rglob("*.json")})
                        for raiz in (main.casos._carpeta / e for e in ("constructora-demo", "constructora-piloto")))
        piloto = {k: v for k, v in piloto.items() if ">datos>sensibilidad>" not in k}  # las compras simuladas, que solo tiene la piloto
        self.assertEqual(demo.keys(), piloto.keys())
        pago = {f">edificio/{t}.json>{r}" for t in ("caja", "financiamiento")
                for r in ("datos>pago>fecha_aviso", "datos>pago>dias_avisados", f"respaldos>{t}/pago/dias_avisados>valor", f"respaldos>{t}/pago/dias_avisados>documento")}
        self.assertEqual({k for k in demo if demo[k] != piloto[k]}, pago | {
            ">edificio/contratos.json>datos>estados_de_pago>1>retenido_clp", ">edificio/contratos.json>respaldos>contratos/ep-10/retenido_clp>valor",
            ">edificio/materiales.json>datos>materiales>1>pedido_llega"})

    def test_solo_el_buzon_avisa_y_con_datos_validos(self):
        self.assertEqual(self.avisar(llave=S).status_code, 403)
        self.assertEqual(self.web.post("/v1/corridas", json={"tenant_id": "constructora-demo", "obra_id": "edificio", "agente": "caja"}, headers={"X-Bunker-Llave": B}).status_code, 403)
        self.assertEqual(self.avisar(obra_id="nadie").status_code, 404)
        for malo in ({"dias_avisados": 0}, {"dias_avisados": 366}, {"dias_avisados": "80"}, {"dias_pactados": 50}):
            self.assertEqual(self.avisar(**malo).status_code, 422)
        with patch.object(main.casos, "tema", return_value=(None, None)):
            self.assertEqual(self.avisar().status_code, 409)
        self.assertEqual(main.casos._avisos, {})

    def test_solo_el_orquestador_abre_corridas(self):
        r = self.web.post("/v1/corridas", json={"tenant_id": "constructora-demo", "obra_id": "edificio", "agente": "caja"})
        self.assertEqual(r.status_code, 401)
