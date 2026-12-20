import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import main
from app.bandeja import Bandeja
from fastapi.testclient import TestClient

S, A, B = "s" * 32, "a" * 32, "b" * 32
AVISO = {"clave": "caja/falta", "tenant_id": "uno", "obra_id": "o", "severidad": "critica", "para": "Gerente de finanzas",
         "titulo": "Falta caja", "texto": "x", "requiere_decision": True}
DECISION = {"obra_id": "o", "clave": "caja/falta", "decision": "aprobado", "cargo": "Gerente de finanzas"}


class Avisos(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"BUNKER_LLAVES": f"orquestador:{S}", "BUNKER_LLAVES_EMPRESA": f"uno:{A},dos:{B}"}))
        self.enterContext(patch.object(main, "bandeja", Bandeja()))
        self.web = TestClient(main.app)

    def guardar(self, **mas):
        return self.web.post("/v1/avisos", json={**AVISO, **mas}, headers={"X-Bunker-Llave": S}).json()["estado"]

    def ver(self, llave=A):
        return self.web.get("/v1/avisos", headers={"X-Bunker-Llave": llave}).json()

    def decidir(self, llave=A, **mas):
        leida = next((a["huella"] for a in self.ver() if a["clave"] == mas.get("clave", "caja/falta")), "0" * 64)
        return self.web.post("/v1/avisos/decision", json={**DECISION, "huella": leida, **mas}, headers={"X-Bunker-Llave": llave}).status_code

    def test_repetir_no_duplica(self):
        self.assertEqual([self.guardar(), self.guardar(), self.guardar(texto="y")], ["creado", "sin_cambios", "actualizado"])
        self.assertEqual(len(self.ver()), 1)

    def test_los_documentos_informan_y_no_reabren_una_decision(self):
        self.guardar()
        self.assertNotIn("documentos", self.ver()[0])
        antes, papel = self.ver()[0]["huella"], {"estado": "coincide", "nota": "x", "cita": "A 30 días"}
        self.decidir()
        self.assertEqual(self.guardar(documentos=[papel]), "sin_cambios")
        a, = self.ver()
        self.assertEqual((a["estado"], a["huella"], a["documentos"][0]["cita"]), ("aprobado", antes, "A 30 días"))
        self.assertEqual(self.guardar(), "sin_cambios")  # la biblioteca no contestó esta vez
        self.assertNotIn("documentos", self.ver()[0])

    def test_una_empresa_no_ve_ni_decide_lo_de_otra(self):
        self.guardar()
        self.assertEqual(self.ver(B), [])
        self.assertEqual(self.decidir(B), 404)

    def test_se_decide_una_vez_y_nada_se_envia(self):
        self.guardar()
        self.assertEqual([self.decidir(), self.decidir()], [200, 409])
        a, = self.ver()
        self.assertEqual((a["estado"], a["enviado"], a["decision"]["decidio"]), ("aprobado", False, "Gerente de finanzas"))
        self.assertEqual(self.guardar(), "sin_cambios")
        self.guardar(texto="cambió")
        self.assertEqual(self.ver()[0]["estado"], "por_decidir")

    def test_lo_resuelto_se_cierra_solo_si_su_agente_reviso(self):
        self.guardar()
        self.guardar(clave="otro/1")
        cerrar = lambda **c: self.web.post("/v1/avisos/cerrar", headers={"X-Bunker-Llave": S},
                                           json={"tenant_id": "uno", "obra_id": "o", "vigentes": [], "revisados": ["caja"], "falto": [], **c}).json()["cerrados"]
        self.assertEqual(cerrar(vigentes=["caja/falta"]), [])
        self.assertEqual(cerrar(tenant_id="dos"), [])
        self.assertEqual(cerrar(), ["caja/falta"])
        self.assertEqual(self.guardar(), "actualizado")  # si vuelve, queda otra vez por decidir
        self.assertEqual({a["estado"] for a in self.ver()}, {"por_decidir"})

    def revision(self, vigentes=(), falto=(), **mas):
        r = self.web.post("/v1/avisos/cerrar", headers={"X-Bunker-Llave": S},
                          json={"tenant_id": "uno", "obra_id": "o", "vigentes": list(vigentes), "revisados": ["caja"], "falto": list(falto), **mas})
        self.assertEqual(r.status_code, 200)

    def test_guarda_la_fecha_de_cada_tema_tambien_en_una_bandeja_antigua(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "b.db")
            con = sqlite3.connect(ruta)
            con.execute("create table obras (tenant_id text not null, obra_id text not null, nombre text not null, revisada_al text, falto text not null default '[]', datos_al text, primary key (tenant_id, obra_id))")
            con.execute("insert into obras (tenant_id, obra_id, nombre) values ('uno', 'o', 'La obra')")
            con.commit()
            con.close()
            with patch.object(main, "bandeja", Bandeja(ruta)):
                ver = lambda: self.web.get("/v1/semaforo", headers={"X-Bunker-Llave": A}).json()[0]["datos_por_tema"]
                self.assertEqual(ver(), {})
                self.revision(datos_por_tema={"materiales": "2026-10-10T09:00:00-03:00"})
                self.assertEqual(ver(), {"materiales": "2026-10-10T09:00:00-03:00"})
                main.bandeja._con.close()

    def colores(self, llave=A):
        return {o["obra_id"]: o["color"] for o in self.web.get("/v1/semaforo", headers={"X-Bunker-Llave": llave}).json()}

    def test_semaforo_verde_solo_con_revision_completa_y_nada_abierto(self):
        self.assertEqual(self.colores(), {})
        self.revision(obras=[{"obra_id": "o", "nombre": "Uno"}, {"obra_id": "p", "nombre": "Dos"}])
        self.assertEqual(self.colores(), {"o": "verde", "p": "sin_revisar"})  # la que nadie revisó no se ve bien
        self.revision(falto=["contratos"])
        self.assertEqual(self.colores()["o"], "amarillo")
        self.assertEqual(self.colores(B), {})

    def test_semaforo_segun_lo_abierto(self):
        self.guardar(severidad="media")
        self.revision(["caja/falta"])
        self.assertEqual(self.colores()["o"], "amarillo")
        self.guardar()
        self.assertEqual(self.colores()["o"], "rojo")
        self.decidir()
        self.assertEqual(self.colores()["o"], "amarillo")  # decidir no es resolver
        self.revision()
        self.assertEqual(self.colores()["o"], "verde")

    def test_al_aprobar_como_cubrir_la_caja_sigue_rojo_con_otra_razon(self):
        salida = {"clave": "financiamiento/pago/salida", "severidad": "media", "para": "Gerente general", "texto": "Si no aceptan un calendario, combinar la línea del banco y factoring"}
        aprobar = lambda d="aprobado", **c: self.decidir(clave=salida["clave"], cargo="Gerente general", decision=d, motivo="no calza")
        ver = lambda: next((o["color"], o["razon"]) for o in self.web.get("/v1/semaforo", headers={"X-Bunker-Llave": A}).json())
        normal = ("rojo", "1 aviso crítico por decidir. Primero: Falta caja")
        self.guardar(), self.guardar(**salida), self.revision(["caja/falta", salida["clave"]])
        self.assertEqual(ver(), normal)
        self.assertEqual(aprobar(), 200)
        listo = "Ya decidiste. Falta la respuesta de la inmobiliaria"
        self.assertEqual(ver(), ("rojo", listo))
        self.guardar(clave="materiales/x", titulo="Falta silicona")  # otro crítico no se esconde
        self.assertEqual(ver(), ("rojo", listo + ". Además, 1 aviso crítico por decidir. Primero: Falta silicona"))
        self.decidir(clave="materiales/x")
        self.guardar(), self.guardar(**salida)  # repetir la revisión no cambia nada
        self.assertEqual(ver(), ("rojo", listo))
        self.guardar(texto="faltan 200")  # cambió la falta después de decidir
        self.assertEqual(ver(), normal)
        self.guardar(**{**salida, "texto": "usar la línea del banco"})  # cambió la salida: se decide de nuevo
        self.assertEqual(ver(), normal)
        aprobar()
        self.assertEqual(ver(), ("rojo", listo))
        self.guardar(**{**salida, "texto": "Ninguna salida alcanza por sí sola"})
        aprobar()
        self.assertEqual(ver(), normal)
        self.guardar(**salida)
        aprobar("rechazado")
        self.assertEqual(ver(), normal)

    def test_una_revision_vieja_no_es_verde(self):
        self.revision()
        manana = datetime.now(timezone.utc) + timedelta(hours=27)
        self.assertEqual(main.bandeja.semaforo("uno", manana)[0]["color"], "sin_revisar")
        self.guardar()
        self.assertEqual(main.bandeja.semaforo("uno", manana)[0]["color"], "rojo")  # lo grave que ya se sabe no se tapa

    def test_datos_viejos_no_dan_verde(self):
        hace = lambda dias: (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat()
        self.revision(datos_al=hace(2))
        self.assertEqual(self.colores()["o"], "verde")
        self.revision(datos_al=hace(8))
        self.assertEqual(self.colores()["o"], "amarillo")

    def test_hay_que_decir_que_falto(self):
        r = self.web.post("/v1/avisos/cerrar", headers={"X-Bunker-Llave": S}, json={"tenant_id": "uno", "obra_id": "o", "vigentes": [], "revisados": []})
        self.assertEqual(r.status_code, 422)

    def test_no_se_aprueba_lo_que_cambio_despues_de_leerlo(self):
        self.guardar(texto="faltan 100")
        leida = self.ver()[0]["huella"]
        self.guardar(texto="faltan 900")
        self.assertEqual(self.decidir(huella=leida), 409)
        self.assertEqual(self.ver()[0]["estado"], "por_decidir")

    def test_rechazar_pide_el_motivo(self):
        self.guardar()
        self.assertIsNone(self.ver()[0]["decision"])
        self.assertEqual([self.decidir(decision="rechazado"), self.decidir(decision="rechazado", motivo="ya se pagó")], [422, 200])
        self.assertEqual(self.ver()[0]["decision"]["motivo"], "ya se pagó")

    def test_decide_el_cargo_que_corresponde(self):
        self.guardar()
        self.assertEqual([self.decidir(cargo="Jefe de bodega"), self.decidir(cargo="Cualquiera")], [403, 422])

    def test_queda_registrado_que_se_aprobo(self):
        self.guardar(texto="faltan 100")
        self.decidir(motivo="de acuerdo")
        self.guardar(texto="faltan 900")
        r = self.web.get("/v1/registro", headers={"X-Bunker-Llave": A}).json()
        self.assertEqual([(x["que"], x["contenido"]["texto"]) for x in r], [("creado", "faltan 100"), ("aprobado", "faltan 100"), ("actualizado", "faltan 900")])
        self.assertEqual((r[1]["cargo"], r[1]["motivo"]), ("Gerente de finanzas", "de acuerdo"))
        self.assertEqual(self.web.get("/v1/registro", headers={"X-Bunker-Llave": B}).json(), [])

    def test_datos_mas_nuevos_no_reabren_una_decision(self):
        self.guardar(datos_al="2026-12-18T09:00:00Z")
        self.decidir()
        self.assertEqual(self.guardar(datos_al="2026-12-19T09:00:00Z"), "sin_cambios")
        a, = self.ver()
        self.assertEqual((a["estado"], a["datos_al"][:10]), ("aprobado", "2026-12-19"))

    def escalar(self, horas, llave=S, tenant="uno", **mas):
        ahora = (datetime.now(timezone.utc) + timedelta(hours=horas)).isoformat()
        r = self.web.post("/v1/avisos/escalar", json={"tenant_id": tenant, "ahora": ahora, **mas}, headers={"X-Bunker-Llave": llave})
        return [e["clave"] for e in r.json()["escalados"]] if r.status_code == 200 else r.status_code

    def test_si_nadie_decide_a_tiempo_sube_al_gerente_general(self):
        self.guardar()
        self.assertEqual(self.decidir(cargo="Gerente general"), 403)  # antes del plazo no le toca
        self.assertEqual([self.escalar(3.9), self.escalar(4.1), self.escalar(5)], [[], ["caja/falta"], []])  # una sola vez
        a, = self.ver()
        self.assertEqual((a["escalado_a"], a["estado"], a["para"], a["enviado"]), ("Gerente general", "por_decidir", "Gerente de finanzas", False))
        r = self.web.get("/v1/registro", headers={"X-Bunker-Llave": A}).json()[-1]
        self.assertEqual((r["que"], r["cargo"]), ("escalado", "Gerente general"))
        self.assertIn("Gerente de finanzas no decidió en 4 horas", r["motivo"])
        self.assertEqual(self.decidir(cargo="Jefe de bodega"), 403)
        self.assertEqual(self.decidir(cargo="Gerente general"), 200)
        self.assertEqual(self.ver()[0]["decision"]["decidio"], "Gerente general")

    def test_el_cargo_original_todavia_puede_decidir(self):
        self.guardar()
        self.escalar(5)
        self.assertEqual(self.decidir(), 200)

    def test_el_plazo_depende_de_la_severidad(self):
        self.guardar(clave="a/1", severidad="media")
        self.guardar(clave="a/2", severidad="baja")
        self.assertEqual([self.escalar(23), self.escalar(25), self.escalar(169)], [[], ["a/1"], ["a/2"]])

    def test_cambiar_el_texto_no_regala_plazo_ni_borra_el_escalamiento(self):
        self.guardar()
        antes = self.ver()[0]["decidir_antes_de"]
        self.guardar(texto="un día más de atraso")
        self.assertEqual(self.ver()[0]["decidir_antes_de"], antes)
        self.escalar(5)
        self.guardar(texto="dos días más")
        self.assertEqual(self.ver()[0]["escalado_a"], "Gerente general")

    def test_lo_decidido_no_sube_y_si_vuelve_parte_de_cero(self):
        self.guardar()
        self.decidir()
        self.assertEqual(self.escalar(5), [])
        self.guardar(texto="cambió")
        self.assertIsNone(self.ver()[0]["escalado_a"])
        self.assertEqual(self.escalar(5), ["caja/falta"])

    def test_solo_sube_lo_que_pide_decision_y_no_es_del_gerente(self):
        self.guardar(clave="a/1", requiere_decision=False)
        self.guardar(clave="a/2", para="Gerente general")
        self.assertEqual(self.escalar(900), [])

    def test_escalar_respeta_empresa_obra_y_llave(self):
        self.guardar()
        self.assertEqual([self.escalar(5, tenant="dos"), self.escalar(5, obra_id="otra"), self.escalar(5, llave=A)], [[], [], 403])
        self.assertEqual(self.escalar(5, ahora="2027-01-01T00:00:00"), 422)  # sin zona horaria no se sabe qué hora es
        self.assertEqual(self.escalar(5, obra_id="o"), ["caja/falta"])

    def test_ordena_por_prioridad_y_lo_critico_primero(self):
        for clave, severidad, prioridad in (("a/1", "media", 900), ("a/2", "critica", 10), ("a/3", "critica", 50), ("a/4", "baja", 950)):
            self.guardar(clave=clave, severidad=severidad, prioridad=prioridad)
        self.assertEqual([a["clave"] for a in self.ver()], ["a/3", "a/2", "a/4", "a/1"])

    def test_cambiar_la_prioridad_no_reabre_lo_decidido(self):
        self.guardar(prioridad=1)
        self.decidir()
        self.assertEqual((self.guardar(prioridad=9), self.ver()[0]["prioridad"], self.ver()[0]["estado"]), ("sin_cambios", 9, "aprobado"))

    def test_abre_una_bandeja_guardada_antes_de_este_cambio(self):
        from app.bandeja import TABLAS
        with tempfile.TemporaryDirectory() as d:
            con = sqlite3.connect(f"{d}/b.db")
            con.executescript(TABLAS)
            con.execute("insert into avisos values ('uno','o','a/1','critica','Jefe de obra','t','x','','',1,'por_decidir','2026-12-19T10:00:00+00:00',null)")
            con.commit()
            con.close()
            b = Bandeja(f"{d}/b.db")
            self.assertEqual(len(b.escalar("uno", datetime(2026, 12, 19, 15, tzinfo=timezone.utc), main.HORAS)), 1)
            self.assertEqual(Bandeja(f"{d}/b.db").listar("uno")[0]["escalado_a"], "Gerente general")

    def test_lo_critico_va_primero(self):
        self.guardar(clave="b", severidad="baja", requiere_decision=False)
        self.guardar()
        self.assertEqual([a["severidad"] for a in self.ver()], ["critica", "baja"])
        self.assertEqual(self.decidir(clave="b"), 409)
