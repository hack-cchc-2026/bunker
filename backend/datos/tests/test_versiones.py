"""Versiones que no se pisan y permisos comprobados en el servidor. Cada prohibición tiene su prueba, con respuesta 403."""
import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from app import main
from app.almacen import huella_de
from app.versiones import Choque, Versiones, huella
from fastapi.testclient import TestClient

INTERNOS = ("planificacion", "caja", "contratos", "materiales", "financiamiento")
LLAVES = {n: n.ljust(32, "x") for n in ("orquestador", "supervisor", "historico", "economia", *INTERNOS)}
EMPRESA, OBRA = "constructora-versiones", "edificio-mirador"
CAMINOS = {"publicar": ("POST", "/v1/versiones"), "decidir": ("POST", "/v1/versiones/1/decision"), "vigentes": ("GET", "/v1/vigentes"), "todas": ("GET", "/v1/versiones"),
           "leer_historico": ("GET", "/v1/historico"), "anotar": ("POST", "/v1/historico"), "tema": ("GET", "/v1/tema"), "costos": ("GET", "/v1/costos"),
           "respaldo": ("GET", "/v1/respaldo?ref=caja/x")}
PERSONA = {"llave_persona": "persona".ljust(32, "x")}
EVENTO = {"clave": "cambio/1", "que": "publicada", "detalle": "", "quien": "supervisor", "cuando": "2026-12-01T10:00:00Z"}


def nueva(tipo="gantt", nombre="gantt.mpp", datos=1, sobre=None, **mas):
    return {"tipo": tipo, "nombre": nombre, "contenido": {"datos": datos}, "estado": "vigente", "sobre": sobre, "confianza": 0.9, "fuente": "Oficina técnica", "fecha": "2026-12-01", **mas}


class ConRegistro(unittest.TestCase):
    def setUp(self):
        carpeta = self.enterContext(tempfile.TemporaryDirectory())
        self.ruta = str(Path(carpeta) / "versiones.sqlite")
        self.enterContext(patch.dict(os.environ, {"BUNKER_VERSIONES": self.ruta, "BUNKER_LLAVES": ",".join(f"{n}:{s}" for n, s in LLAVES.items()), "BUNKER_LLAVES_PERSONA": f"{EMPRESA}:{PERSONA['llave_persona']}"}))
        self.web = TestClient(main.app)

    def abrir(self, agente, empresa=EMPRESA, obra=OBRA):
        return self.web.post("/v1/corridas", json={"tenant_id": empresa, "obra_id": obra, "agente": agente}, headers={"X-Bunker-Llave": LLAVES["orquestador"]})

    def pedir(self, quien, metodo, ruta, cuerpo=None, permiso_de=None, obra=OBRA, empresa=EMPRESA):
        permiso = self.abrir(permiso_de or quien, empresa, obra).json()["permiso"]
        return self.web.request(metodo, ruta, json=cuerpo, headers={"Authorization": f"Bearer {permiso}", "X-Bunker-Llave": LLAVES[quien]})

    def publicar(self, n, **mas):
        return self.pedir("supervisor", "POST", "/v1/versiones", n, **mas)

    def usar(self, quien, camino, **mas):
        metodo, ruta = CAMINOS[camino]
        cuerpo = {"publicar": nueva(), "decidir": {"decision": "aprobar", "cargo": "Gerente general", **PERSONA}, "anotar": [EVENTO]}.get(camino)
        return self.pedir(quien, metodo, ruta, cuerpo, **mas).status_code


class Permisos(ConRegistro):
    def prohibido(self, quien, *caminos, **mas):
        for x in caminos:
            with self.subTest(quien=quien, camino=x):
                self.assertEqual(self.usar(quien, x, **mas), 403)

    def test_un_agente_interno_no_escribe_ni_ve_versiones_viejas(self):
        for agente in INTERNOS:
            self.prohibido(agente, "publicar", "decidir", "vigentes", "todas", "leer_historico", "anotar", "respaldo")

    def test_el_orquestador_no_escribe_ni_lee_versiones(self):
        self.prohibido("orquestador", "publicar", "decidir", "vigentes", "todas", "leer_historico", "anotar", "respaldo", "costos")

    def test_el_orquestador_no_puede_usar_un_permiso_de_supervisor(self):
        """Es quien abre los permisos, así que lo tiene en la mano. `datos` exige además la llave del supervisor."""
        self.assertEqual(self.abrir("supervisor").status_code, 201)
        self.prohibido("orquestador", *CAMINOS, permiso_de="supervisor")
        self.prohibido("orquestador", *CAMINOS, permiso_de="historico")

    def test_el_historico_solo_escribe_en_su_tabla(self):
        self.prohibido("historico", "publicar", "decidir", "vigentes", "tema", "costos", "respaldo")
        self.assertEqual((self.usar("historico", "anotar"), self.usar("historico", "todas")), (201, 200))

    def test_el_supervisor_no_toca_el_historico(self):
        self.prohibido("supervisor", "todas", "leer_historico", "anotar", "tema", "costos")
        self.assertEqual((self.usar("supervisor", "publicar"), self.usar("supervisor", "vigentes")), (201, 200))

    def test_economia_no_ve_nada_de_la_empresa(self):
        self.assertEqual(self.abrir("economia").status_code, 403)  # no hay permiso para ella
        self.prohibido("economia", *CAMINOS, permiso_de="supervisor")  # y uno prestado no le sirve

    def test_solo_el_orquestador_abre_permisos(self):
        for quien in LLAVES.keys() - {"orquestador"}:
            r = self.web.post("/v1/corridas", json={"tenant_id": EMPRESA, "obra_id": OBRA, "agente": "supervisor"}, headers={"X-Bunker-Llave": LLAVES[quien]})
            self.assertEqual(r.status_code, 403, quien)

    def test_el_interno_lee_solo_lo_vigente_y_solo_su_tema(self):
        v1 = self.publicar(nueva(datos={"a": 1})).json()["version"]["id"]
        self.publicar(nueva("presupuesto", "ppto.xlsx", {"costo": 1}))
        self.publicar(nueva(datos={"a": 2}, sobre=v1))
        self.publicar(nueva(datos={"a": 3}, sobre=v1 + 2, estado="a_revisar"))
        self.assertEqual(self.pedir("planificacion", "GET", "/v1/tema").json()["datos"], {"a": 2, "fecha": "2026-12-01"})
        self.assertIsNone(self.pedir("caja", "GET", "/v1/tema").json()["datos"])
        self.assertEqual(self.pedir("caja", "GET", "/v1/costos").json()["datos"], {"costo": 1, "fecha": "2026-12-01"})
        for agente in set(INTERNOS) - {"caja"}:
            self.prohibido(agente, "costos")

    def test_una_obra_no_ve_ni_reemplaza_lo_de_otra(self):
        uno = self.publicar(nueva()).json()["version"]["id"]
        self.assertEqual(self.pedir("supervisor", "GET", "/v1/vigentes", obra="bodega-mirador").json()["vigentes"], [])
        self.assertEqual(self.publicar(nueva(reemplaza_a=[uno]), obra="bodega-mirador").status_code, 422)
        self.assertEqual(self.pedir("supervisor", "POST", f"/v1/versiones/{uno}/decision", {"decision": "aprobar", "cargo": "Gerente general", **PERSONA}, obra="bodega-mirador").status_code, 404)

    def test_las_obras_de_siempre_no_usan_el_registro(self):
        self.assertEqual(self.pedir("caja", "GET", "/v1/tema", empresa="constructora-demo", obra="edificio").json()["datos"]["pago"]["dias_avisados"], 75)
        self.assertEqual(self.publicar(nueva(), empresa="constructora-demo", obra="edificio").status_code, 409)

    def test_sin_ruta_no_hay_registro(self):
        with patch.dict(os.environ):
            del os.environ["BUNKER_VERSIONES"]
            self.assertEqual(self.usar("supervisor", "vigentes"), 503)


class Reglas(ConRegistro):
    def vigentes(self):
        return [(v["nombre"], v["version"]) for v in self.pedir("supervisor", "GET", "/v1/vigentes").json()["vigentes"]]

    def estados(self):
        return {v["id"]: v["estado"] for v in self.pedir("historico", "GET", "/v1/versiones").json()["versiones"]}

    def test_mismo_nombre_y_otro_contenido_es_una_version_nueva_y_la_anterior_sigue(self):
        a = self.publicar(nueva(datos=1)).json()["version"]
        b = self.publicar(nueva(datos=2, sobre=a["id"])).json()["version"]
        self.assertEqual((a["version"], b["version"], b["reemplaza_a"], b["autor"]), (1, 2, [a["id"]], "supervisor"))
        todas = self.pedir("historico", "GET", "/v1/versiones").json()["versiones"]
        self.assertEqual([(v["estado"], v["contenido"], v["rut_empresa"]) for v in todas], [("reemplazado", {"datos": 1}, "99.999.999-9"), ("vigente", {"datos": 2}, "99.999.999-9")])
        self.assertEqual(todas[0]["hash_contenido"], huella({"datos": 1}))

    def test_mismo_nombre_y_mismo_contenido_no_se_guarda_dos_veces(self):
        a = self.publicar(nueva()).json()
        b = self.publicar(nueva(sobre=a["version"]["id"])).json()
        self.assertEqual((a["nueva"], b["nueva"], b["version"]["id"]), (True, False, a["version"]["id"]))
        self.assertTrue(self.publicar(nueva(nombre="copia.mpp")).json()["nueva"])  # con otro nombre sí: lo reporta el histórico
        informe = lambda **x: self.publicar(nueva("respaldo", "informe.pdf", contenido={"respaldos": {"a": 1}}, **x)).json()
        id = informe()["version"]["id"]
        self.assertEqual((informe(sobre=id)["nueva"], informe(sobre=id, fecha="2026-12-08")["nueva"]), (False, True))  # mismos avances, otra medición

    def test_un_contrato_nuevo_reemplaza_al_anterior_y_a_sus_anexos_cuando_una_persona_lo_aprueba(self):
        c = self.publicar(nueva("contrato", "contrato.pdf")).json()["version"]["id"]
        a = self.publicar(nueva("anexo", "anexo-1.pdf", anexo_de=c)).json()["version"]["id"]
        refundido = nueva("contrato", "contrato-refundido.pdf", 2, reemplaza_a=[c, a])
        self.assertEqual(self.publicar(refundido).status_code, 409)  # no entra directo, aunque el supervisor lo pida
        n = self.publicar(refundido | {"estado": "a_revisar"}).json()["version"]
        self.assertEqual(self.estados(), {c: "vigente", a: "vigente", n["id"]: "a_revisar"})
        self.decidir(n["id"], "aprobar")
        self.assertEqual((n["version"], self.estados()), (2, {c: "reemplazado", a: "reemplazado", n["id"]: "vigente"}))

    def test_si_uno_espera_el_siguiente_con_ese_nombre_no_entra_directo(self):
        a = self.publicar(nueva(estado="a_revisar")).json()["version"]["id"]
        self.assertEqual(self.publicar(nueva(datos=2)).status_code, 409)
        self.assertEqual(self.publicar(nueva(datos=2, estado="a_revisar", reemplaza_a=[a])).status_code, 201)

    def test_si_la_version_cambio_se_rechaza(self):
        a = self.publicar(nueva(datos=1)).json()["version"]["id"]
        self.assertEqual(self.publicar(nueva(datos=2, sobre=a)).status_code, 201)
        self.assertEqual(self.publicar(nueva(datos=3, sobre=a)).status_code, 409)
        self.assertEqual(self.publicar(nueva(datos=3)).status_code, 409)
        self.assertEqual(self.vigentes(), [("gantt.mpp", 2)])

    def test_un_pronostico_se_rechaza_si_llego_otro_documento(self):
        a = self.publicar(nueva(datos=1)).json()["version"]["id"]
        p = lambda **x: nueva("pronostico", "pronostico", **x)
        self.publicar(nueva(datos=2, sobre=a))
        self.assertEqual(self.publicar(p(calculado_con=[a])).status_code, 409)
        self.assertEqual(self.publicar(p()).status_code, 422)  # no dice con qué se calculó
        self.assertEqual(self.publicar(p(calculado_con=[a + 1])).status_code, 201)

    def test_ningun_pronostico_nace_vigente(self):
        """Aunque lo pida el supervisor, aunque ya haya uno aprobado y aunque diga que todo coincide."""
        p = lambda datos, **x: self.publicar(nueva("pronostico", "pronostico", datos, calculado_con=[], estado="vigente", confianza=1, **x)).json()["version"]
        uno = p(1)
        self.assertEqual(uno["estado"], "a_revisar")
        self.decidir(uno["id"], "aprobar")
        self.assertEqual((p(2, sobre=uno["id"])["estado"], self.estados()[uno["id"]]), ("a_revisar", "vigente"))
        lote = self.pedir("supervisor", "POST", "/v1/versiones/lote", {"versiones": [nueva("pronostico", "pronostico", 3, calculado_con=[], sobre=uno["id"])]}).json()
        self.assertEqual(lote[0]["version"]["estado"], "a_revisar")

    def decidir(self, id, decision):
        return self.pedir("supervisor", "POST", f"/v1/versiones/{id}/decision", {"decision": decision, "cargo": "Administrador de obra", "motivo": "x", **PERSONA})

    def test_por_revisar_no_vale_hasta_que_una_persona_aprueba_y_queda_su_cargo(self):
        a = self.publicar(nueva(datos=1)).json()["version"]["id"]
        b = self.publicar(nueva(datos=2, sobre=a, estado="a_revisar")).json()["version"]["id"]
        self.assertEqual(self.estados(), {a: "vigente", b: "a_revisar"})
        self.assertEqual(self.decidir(b, "aprobar").json()["estado"], "vigente")
        self.assertEqual(self.estados(), {a: "reemplazado", b: "vigente"})
        self.assertEqual(self.decidir(b, "aprobar").status_code, 409)
        cambios = self.pedir("historico", "GET", "/v1/versiones").json()["cambios"]
        self.assertEqual([(c["que"], c["quien"]) for c in cambios], [("publicada", "supervisor"), ("por_revisar", "supervisor"), ("aprobada", "Administrador de obra"), ("reemplazada", "Administrador de obra")])

    def test_rechazar_deja_la_anterior_vigente(self):
        a = self.publicar(nueva(datos=1)).json()["version"]["id"]
        b = self.publicar(nueva(datos=2, sobre=a, estado="a_revisar")).json()["version"]["id"]
        self.decidir(b, "rechazar")
        self.assertEqual(self.estados(), {a: "vigente", b: "reemplazado"})

    def test_no_se_aprueba_algo_calculado_sobre_una_version_que_ya_no_vale(self):
        a = self.publicar(nueva(datos=1)).json()["version"]["id"]
        b = self.publicar(nueva(datos=2, sobre=a, estado="a_revisar")).json()["version"]["id"]
        c = self.publicar(nueva(datos=3, sobre=a, estado="a_revisar")).json()["version"]["id"]
        self.assertEqual(self.decidir(c, "aprobar").status_code, 200)
        self.assertEqual(self.decidir(b, "aprobar").status_code, 409)

    def test_la_base_no_deja_editar_ni_borrar(self):
        self.publicar(nueva())
        self.usar("historico", "anotar")
        con = sqlite3.connect(self.ruta)
        self.addCleanup(con.close)
        for tabla in ("versiones", "estados", "historico"):
            for orden in (f"delete from {tabla}", f"update {tabla} set rowid = rowid"):
                with self.subTest(orden), self.assertRaisesRegex(sqlite3.IntegrityError, "Solo se agrega"):
                    con.execute(orden)

    def test_dos_vigentes_del_mismo_tipo_no_se_elige_en_silencio(self):
        self.publicar(nueva())
        self.publicar(nueva(nombre="otra.mpp", datos=2))
        self.assertEqual(self.usar("planificacion", "tema"), 409)

    def test_un_documento_no_se_confirma_solo(self):
        ref = "planificacion/x/avance_pct"
        ver = lambda: self.pedir("supervisor", "GET", f"/v1/respaldo?ref={ref}").json()["respaldo"]
        contenido = {"datos": 1, "respaldos": {ref: 40}}
        self.publicar(nueva(contenido=contenido))
        self.assertIsNone(ver())  # trae su propio respaldo: no cuenta
        for caso, mas in {"mismo archivo, con otro nombre y otra fuente": {"contenido": contenido, "fuente": "Inspección técnica"},
                          "misma fuente": {"contenido": {"respaldos": {ref: 40}}, "fuente": "oficina técnica "},
                          "mismo nombre": {"contenido": {"respaldos": {ref: 40}}, "fuente": "Inspección técnica", "nombre": "gantt.mpp"}}.items():
            with self.subTest(caso):
                self.assertEqual(self.publicar({**nueva("respaldo", caso[:6].replace(" ", "-") + ".pdf"), **mas}).status_code, 201)
                self.assertIsNone(ver())
        self.publicar(nueva("respaldo", "informe.pdf", contenido={"respaldos": {ref: 41}}, fuente="Inspección técnica"))
        self.assertEqual(ver(), {"valor": 41, "documento": "Inspección técnica"})

    def test_un_contenido_cambiado_por_fuera_no_se_entrega(self):
        h = self.publicar(nueva()).json()["version"]["hash_contenido"]
        archivo = Path(f"{self.ruta}.contenidos") / h
        archivo.write_text('{"datos":999}')
        self.assertEqual(self.usar("planificacion", "tema"), 503)
        archivo.unlink()
        fila = self.pedir("historico", "GET", "/v1/versiones").json()["versiones"][0]  # a quien mira todo se le dice cuál está dañada
        self.assertEqual((fila["contenido"], fila["danado"]), (None, "ya no está en el almacén"))

    def test_el_almacen_se_puede_cambiar(self):
        """Lo que tendría que cumplir el de Drive: guardar y leer por huella."""
        class EnMemoria(dict):
            def guardar(self, b, nombre=""):
                self[huella_de(b)] = b
                return huella_de(b)
            leer = dict.__getitem__
        almacen = EnMemoria()
        with tempfile.TemporaryDirectory() as carpeta:
            v = Versiones(f"{carpeta}/v.sqlite", almacen)
            self.addCleanup(v._con.close)
            fila, _ = v.agregar("1-9", "o", "supervisor", tipo="gantt", nombre="g", contenido={"a": 1}, estado="vigente", reemplaza_a=[], sobre=None, calculado_con=None, anexo_de=None,
                                confianza=1, fuente="f", fecha="2026-12-01")
            self.assertEqual((fila["contenido"], list(almacen)), ({"a": 1}, [fila["hash_contenido"]]))
            self.assertFalse(Path(f"{carpeta}/v.sqlite.contenidos").exists())

    def test_el_historico_no_repite_un_evento_y_una_alerta_se_puede_cerrar(self):
        alerta = EVENTO | {"clave": "alerta/x", "que": "alerta"}
        anotar = lambda e: self.pedir("historico", "POST", "/v1/historico", [e]).json()["nuevos"]
        alertas = lambda: [a["clave"] for a in self.pedir("supervisor", "GET", "/v1/vigentes").json()["alertas"]]
        self.assertEqual((anotar(alerta), anotar(alerta), alertas()), (["alerta/x"], [], ["alerta/x"]))
        anotar(alerta | {"que": "resuelta"})
        self.assertEqual(alertas(), [])


class AlMismoTiempo(unittest.TestCase):
    def test_versiones_y_cambios_se_leen_del_mismo_instante(self):
        with tempfile.TemporaryDirectory() as carpeta:
            uno, otro = (Versiones(f"{carpeta}/v.sqlite") for _ in range(2))
            comun = dict(tipo="gantt", estado="vigente", reemplaza_a=[], calculado_con=None, anexo_de=None, confianza=1, fuente="f", fecha="2026-12-01", sobre=None)
            uno.agregar("1-9", "o", "supervisor", nombre="a", contenido={}, **comun)
            cambios = uno.cambios

            def llega_otro_entremedio(*a):
                otro._con.execute("pragma busy_timeout = 0")
                try:
                    otro.agregar("1-9", "o", "supervisor", nombre="b", contenido={}, **comun)
                except sqlite3.OperationalError:
                    pass  # la base ocupada también sirve: lo que importa es que no se mezclen
                return cambios(*a)
            with patch.object(uno, "cambios", llega_otro_entremedio):
                versiones, vistos = uno.todo("1-9", "o")
            self.assertLessEqual({c["version_id"] for c in vistos}, {v["id"] for v in versiones})
            [r._con.close() for r in (uno, otro)]

    def test_de_dos_escrituras_a_la_vez_entra_una(self):
        """Dos conexiones distintas al mismo archivo, como dos procesos."""
        with tempfile.TemporaryDirectory() as carpeta:
            ruta, salida, juntos = str(Path(carpeta) / "v.sqlite"), [], threading.Barrier(2)
            comun = dict(tipo="gantt", nombre="g", estado="vigente", reemplaza_a=[], calculado_con=None, anexo_de=None, confianza=1, fuente="f", fecha="2026-12-01")
            registros = [Versiones(ruta), Versiones(ruta)]
            base = registros[0].agregar("1-9", "o", "supervisor", contenido={"a": 0}, sobre=None, **comun)[0]["id"]

            def escribir(i):
                juntos.wait()
                try:
                    salida.append(registros[i].agregar("1-9", "o", "supervisor", contenido={"a": i + 1}, sobre=base, **comun)[0]["version"])
                except Choque:
                    salida.append("choque")
            hilos = [threading.Thread(target=escribir, args=(i,)) for i in (0, 1)]
            [h.start() for h in hilos], [h.join() for h in hilos]
            self.assertCountEqual(salida, [2, "choque"])
            self.assertEqual([v["estado"] for v in registros[0].todas("1-9", "o")], ["reemplazado", "vigente"])
            [r._con.close() for r in registros]


if __name__ == "__main__":
    unittest.main()
