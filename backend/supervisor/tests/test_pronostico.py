import copy
import unittest
from datetime import date

from app.documentos import Documento, preparar, preparar_lista
from app.pronostico import SinPronostico, armar, calcular, evidencia, referencia, separar
from bunker_shared.contratos import Veredicto
from tests.test_estimar_desvio import caso

SI, NO = (Veredicto(hallazgo_id="p", resultado=r, detalle=d) for r, d in (("confirmada", "Calza"), ("sin_contraste", "Sin segunda fuente para: x")))


def version(id, tipo, contenido, nombre=None, **mas):
    return {"id": id, "tipo": tipo, "nombre": nombre or tipo, "version": 1, "hash_contenido": "h", "fuente": tipo, "fecha": "2026-11-10", "contenido": contenido, "aprobada_por_persona": False, **mas}


def leido(**k):
    c = caso(**k)
    conf = c["configuracion"] | {"umbral_dias": 10, "umbral_uf": 10_000}
    return {"vigentes": [version(1, "contrato", c["contrato"]), version(2, "gantt", {"datos": c["gantt"]}), version(3, "presupuesto", {"datos": c["presupuesto"]}), version(4, "configuracion", {"datos": conf})],
            "por_revisar": [], "configurada": True, "rechazado": None, "alertas": []}


def publicar(l, veredicto=SI, **mas):
    return armar(l, calcular(l["vigentes"], []), [], veredicto, **mas)


def con_avance(l, pct):
    l = copy.deepcopy(l)
    l["vigentes"][1]["contenido"]["datos"]["partidas"][0]["avance_pct"] = pct
    return l


def como_vigente(l, cuerpo, id=9, **mas):
    return l | {"vigentes": [v for v in l["vigentes"] if v["tipo"] != "pronostico"] + [version(id, "pronostico", cuerpo["contenido"], version=id, **mas)]}


class Decidir(unittest.TestCase):
    def test_un_cambio_chico_y_confirmado_vale_solo(self):
        cuerpo, _, _ = publicar(con_avance(leido(), 38))  # 2 a 6 días
        self.assertEqual((cuerpo["estado"], cuerpo["motivo"], cuerpo["calculado_con"]), ("vigente", "", [1, 2, 3, 4]))

    def test_sobre_el_umbral_lo_revisa_una_persona(self):
        cuerpo, _, _ = publicar(leido())  # 8 a 25 días
        self.assertEqual((cuerpo["estado"], cuerpo["motivo"]), ("a_revisar", "Cambia 25 días contra el programa, y el umbral es 10"))

    def test_sin_segunda_fuente_lo_revisa_una_persona(self):
        cuerpo, _, _ = publicar(con_avance(leido(), 38), NO)
        self.assertEqual(cuerpo["estado"], "a_revisar")
        self.assertLess(cuerpo["confianza"], 0.7)

    def test_varios_cambios_chicos_tambien_llegan_al_umbral(self):
        """6, 15 y 18 días: cada salto es de menos de 10, pero contra la primera versión ya son 12."""
        l = con_avance(leido(), 38)
        for pct, estado in ((35, "vigente"), (34, "a_revisar")):
            cuerpo, _, _ = publicar(l)
            l = como_vigente(con_avance(l, pct), cuerpo)
            siguiente, _, _ = publicar(l)
            self.assertEqual(siguiente["estado"], estado, pct)
        self.assertEqual(siguiente["contenido"]["referencia"]["version"], 9)

    def test_lo_que_aprueba_una_persona_es_la_nueva_referencia(self):
        l = leido()
        cuerpo, _, _ = publicar(l)
        l = con_avance(como_vigente(l, cuerpo, aprobada_por_persona=True), 31)
        self.assertEqual(referencia(l["vigentes"][-1])["dias"], {"min": 8, "max": 25})
        self.assertEqual(publicar(l)[0]["estado"], "vigente")

    def test_repetir_no_crea_versiones_y_lo_rechazado_no_vuelve(self):
        l = leido()
        cuerpo, _, _ = publicar(l)
        self.assertIsNone(publicar(como_vigente(l, cuerpo))[0])
        esperando = version(8, "pronostico", cuerpo["contenido"])
        self.assertEqual(publicar(l | {"por_revisar": [esperando]})[1]["id"], 8)
        self.assertIn("ya rechazó", publicar(l | {"rechazado": esperando})[2])

    def test_un_pronostico_nuevo_saca_al_que_esperaba(self):
        l = leido()
        viejo = version(8, "pronostico", publicar(con_avance(l, 30))[0]["contenido"])
        self.assertEqual(publicar(l | {"por_revisar": [viejo]})[0]["reemplaza_a"], [8])

    def test_una_medicion_vieja_o_un_documento_que_no_calza_piden_revision(self):
        l = con_avance(leido(), 38)
        self.assertEqual(publicar(l, hoy=date(2026, 12, 11))[0]["estado"], "vigente")
        self.assertIn("hace más de 31 días", publicar(l, hoy=date(2026, 12, 12))[0]["motivo"])
        l["alertas"] = [{"clave": "alerta/anexo_sin_contrato/4", "detalle": "Anexo suelto"}, {"clave": "alerta/misma_huella/x", "detalle": "Copia"}]
        self.assertEqual(publicar(l)[0]["motivo"], "Anexo suelto")

    def test_falta_un_documento_o_hay_dos(self):
        v = leido()["vigentes"]
        for lista, frase in ((v[1:], "Falta el documento de tipo contrato"), ([*v, v[1]], "Hay 2 documentos vigentes de tipo gantt")):
            with self.assertRaisesRegex(SinPronostico, frase):
                separar(lista)

    def test_la_evidencia_no_lleva_el_resultado(self):
        refs = [e.ref for e in evidencia(leido()["vigentes"])]
        self.assertEqual(refs, ["planificacion/muros/avance_pct", "contratos/plazo/fecha_termino", "contratos/plazo/precio_uf", "contratos/condiciones/multa", "contratos/condiciones/tope_multa"])


class Entrar(unittest.TestCase):
    def doc(self, tipo="anexo", contenido=None, **mas):
        return Documento(**{"tipo": tipo, "nombre": "anexo-1.pdf", "contenido": contenido or {"datos": {"aumento_plazo_dias": 5}}, "confianza": 0.9, "fuente": "Mandante", "fecha": "2026-12-01", **mas})

    def test_un_anexo_queda_unido_a_su_contrato(self):
        self.assertEqual(preparar(self.doc(), leido())["anexo_de"], 1)
        with self.assertRaises(ValueError):
            preparar(self.doc(anexo_de="otro.pdf"), leido())

    def test_un_contrato_puede_reemplazar_al_anterior_y_a_sus_anexos(self):
        l = leido()
        l["vigentes"].append(version(5, "anexo", {}, "anexo-1.pdf"))
        nuevo = self.doc("contrato", l["vigentes"][0]["contenido"], nombre="refundido.pdf", reemplaza=["contrato", "anexo-1.pdf"])
        self.assertEqual((preparar(nuevo, l)["reemplaza_a"], preparar(nuevo, l)["sobre"]), ([1, 5], None))
        with self.assertRaisesRegex(ValueError, "no está vigente"):
            preparar(nuevo.model_copy(update={"reemplaza": ["nada.pdf"]}), l)

    def test_lo_que_no_se_puede_usar_no_entra(self):
        for tipo, contenido in (("gantt", {"datos": {"fecha_avance": "2026-12-01", "partidas": []}}), ("presupuesto", {"datos": {"partidas": [{"id": "x"}]}}), ("anexo", {"datos": {"aumento_plazo_dias": -1}}),
                                ("contrato", {"datos": 1}), ("respaldo", {"respaldos": {}}), ("configuracion", {"datos": {}}), ("flujo_caja", {"datos": {}})):
            with self.subTest(tipo), self.assertRaisesRegex(ValueError, "no se puede usar"):
                preparar(self.doc(tipo, contenido), leido())

    def test_leido_con_poca_confianza_espera_a_una_persona(self):
        self.assertEqual(preparar(self.doc(confianza=0.6), leido())["estado"], "a_revisar")

    def test_en_una_lista_un_documento_puede_nombrar_a_otro_que_viene_antes(self):
        l = leido()
        ficha = lambda tipo, nombre, contenido, **mas: self.doc(tipo, contenido, nombre=nombre, **mas).model_dump(mode="json")
        contrato, suelto = ficha("contrato", "nuevo.pdf", l["vigentes"][0]["contenido"], reemplaza=["contrato"]), ficha("anexo", "a.pdf", None)
        c, a = preparar_lista([contrato, suelto], l)
        self.assertEqual((c["reemplaza_a"], a["anexo_de"]), ([1], -1))  # -1: el primero de la lista
        self.assertEqual([v["id"] for v in l["vigentes"]], [1, 2, 3, 4])  # revisar no cambia lo leído
        with self.assertRaisesRegex(ValueError, "Documento 2: .*incompleta.*Documento 3: .*dos veces"):
            preparar_lista([suelto, {"tipo": "gantt"}, suelto], l)

    def test_solo_la_primera_configuracion_entra_directo(self):
        conf = self.doc("configuracion", leido()["vigentes"][3]["contenido"])
        vacio = {"vigentes": [], "por_revisar": [], "configurada": False}
        self.assertEqual(preparar(conf, vacio)["estado"], "vigente")
        self.assertEqual((preparar(conf, leido())["estado"], preparar(conf, leido())["reemplaza_a"]), ("a_revisar", [4]))
        dos = [conf.model_copy(update={"nombre": n}).model_dump(mode="json") for n in ("a", "b")]
        self.assertEqual([c["estado"] for c in preparar_lista(dos, vacio)], ["vigente", "a_revisar"])

    def test_un_pronostico_no_entra_como_documento(self):
        with self.assertRaises(ValueError):
            self.doc("pronostico")


if __name__ == "__main__":
    unittest.main()
