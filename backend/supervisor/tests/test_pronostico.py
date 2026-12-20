import copy
import importlib.util
import json
import unittest
from datetime import date
from pathlib import Path

from app.documentos import Documento, preparar, preparar_lista
from app.dominio import contrastar
from app.pronostico import SIN_MOTIVOS, SinPronostico, armar, calcular, evidencia, separar
from bunker_shared.contratos import Veredicto
from tests.test_estimar_desvio import caso

SI, NO = (Veredicto(hallazgo_id="p", resultado=r, detalle=d) for r, d in (("confirmada", "Calza"), ("sin_contraste", "Sin segunda fuente para: x")))


def version(id, tipo, contenido, nombre=None, **mas):
    return {"id": id, "tipo": tipo, "nombre": nombre or tipo, "version": 1, "hash_contenido": "h", "fuente": tipo, "fecha": "2026-11-10", "contenido": contenido, "danado": None, "confianza": 0.9, **mas}


def leido(**k):
    c = caso(**k)
    conf = c["configuracion"] | {"umbral_dias": 10, "umbral_uf": 10_000}
    gantt = copy.deepcopy(c["gantt"])
    [p.pop("avance_programado_pct", None) for p in gantt["partidas"]]
    return {"vigentes": [version(1, "contrato", c["contrato"]), version(2, "gantt", {"datos": gantt}), version(3, "presupuesto", {"datos": c["presupuesto"]}), version(4, "configuracion", {"datos": conf})],
            "por_revisar": [], "ya_rigen": ["configuracion", "contrato"], "rechazado": None, "alertas": []}


def publicar(l, veredicto=SI, **mas):
    return armar(l, calcular(l["vigentes"], []), [], veredicto, **mas)


def con_avance(l, pct, id=None):
    """Como llega de verdad: la Gantt es otra versión, con otro id."""
    l = copy.deepcopy(l)
    g = l["vigentes"][1]
    g["id"], g["contenido"]["datos"]["partidas"][0]["avance_pct"] = id or 1000 + pct, pct
    return l


def como_vigente(l, cuerpo, id=9):
    """Como si una persona lo hubiera aprobado."""
    return l | {"por_revisar": [], "vigentes": [v for v in l["vigentes"] if v["tipo"] != "pronostico"] + [version(id, "pronostico", cuerpo["contenido"], version=id)]}


def aprobado(pct=38):
    """Una obra con su primera versión ya aprobada. Con 38 % son 2 a 6 días."""
    l = con_avance(leido(), pct)
    return como_vigente(l, publicar(l)[0])


class QueMirar(unittest.TestCase):
    """Todo pronóstico espera a una persona. Esto prueba qué le dice que mire."""

    def dice(self, l, frase, veredicto=SI, **mas):
        cuerpo, _, _ = publicar(l, veredicto, **mas)
        self.assertEqual((cuerpo["estado"], cuerpo["motivo"]), ("a_revisar", ". ".join(cuerpo["contenido"]["motivos"])))
        self.assertIn(frase, cuerpo["motivo"])
        return cuerpo

    def test_un_cambio_chico_tambien_espera_y_dice_que_es_chico(self):
        self.assertEqual(self.dice(con_avance(aprobado(), 37), "")["contenido"]["motivos"], ["Cambio chico, dentro del umbral"])

    def test_la_primera_version(self):
        self.dice(con_avance(leido(), 38), "Es la primera versión: fija el programa, el contrato y los umbrales (10 días y 10000 UF)")

    def test_sobre_el_umbral_en_dias_o_en_plata(self):
        self.dice(con_avance(aprobado(), 32), "Cambia 19 días contra la versión 9, la última que aprobó una persona, y el umbral es 10")
        l = leido()
        l["vigentes"][3]["contenido"]["datos"]["umbral_uf"] = 100
        l = con_avance(l, 38)
        self.dice(con_avance(como_vigente(l, publicar(l)[0]), 37), "UF contra la versión 9")

    def test_muchos_pasos_chicos_sin_aprobar_tambien_llegan_al_umbral(self):
        l = aprobado()
        for i, (pct, frase) in enumerate(((37, "Cambio chico"), (36, "Cambio chico"), (35, "Cambio chico"), (34, "Cambia 12 días contra la versión 9"))):
            l = con_avance(l, pct)
            l["por_revisar"] = [version(20 + i, "pronostico", self.dice(l, frase)["contenido"])]

    def test_sin_cifra_antes_o_despues(self):
        for antes, despues in ((None, "Alguien"), ("Alguien", None)):
            with self.subTest(antes=antes):
                l = con_avance(leido(), 38)
                l["vigentes"][0]["contenido"]["datos"]["condiciones"]["multa"]["confirmada_por"] = antes
                l = con_avance(como_vigente(l, publicar(l)[0]), 37)
                l["vigentes"][0]["contenido"]["datos"]["condiciones"]["multa"]["confirmada_por"] = despues
                self.dice(l, "Falta la cifra en UF")

    def test_el_avance_programado_sale_de_las_fechas(self):
        l = con_avance(aprobado(), 37)
        antes = calcular(l["vigentes"], [])["desvio_dias"]
        l["vigentes"][1]["contenido"]["datos"]["partidas"][0]["avance_programado_pct"] = 37
        self.assertEqual(self.dice(l, "Muros (37 % declarado y 40,0 % por fechas)")["contenido"]["calculo"]["desvio_dias"], antes)

    def test_sin_otro_documento_que_coincida(self):
        self.assertLess(self.dice(con_avance(aprobado(), 37), "Sin segunda fuente para: x", NO)["confianza"], 0.7)

    def test_la_fecha_del_avance(self):
        l = con_avance(aprobado(), 37)
        self.dice(l, "Cambio chico", hoy=date(2026, 12, 11))
        self.dice(l, "hace más de 31 días", hoy=date(2026, 12, 12))
        self.dice(l, "fecha futura", hoy=date(2026, 11, 9))
        atras = copy.deepcopy(l)
        atras["vigentes"][1]["contenido"]["datos"]["fecha_avance"] = "2026-11-09"
        self.dice(atras, "anterior a la de la versión aprobada (2026-11-10)")
        informe = version(5, "respaldo", {"respaldos": {"planificacion/muros/avance_pct": 37}}, fecha="2026-11-03")
        self.dice(l | {"vigentes": [*l["vigentes"], informe]}, "El avance se midió el 2026-11-10 y el informe que lo respalda es del 2026-11-03")

    def test_dudas_alertas_y_danos(self):
        l = con_avance(aprobado(), 37)
        self.dice(l | {"alertas": [{"clave": "alerta/misma_huella/x", "detalle": "Copia"}]}, "Copia")
        self.dice(con_avance(l, 9), "el ritmo todavía dice poco")
        l["vigentes"][-1] |= {"contenido": None, "danado": "cambió después de registrarlo"}
        self.dice(l, "No se pudo comparar con la última versión aprobada")

    def test_un_termino_real_necesita_quien_lo_diga(self):
        l = leido()
        l["vigentes"][1]["contenido"]["datos"]["partidas"][0] |= {"avance_pct": 100, "termino_real": "2026-11-05"}
        self.assertIn("planificacion/muros/termino_real", [e.ref for e in evidencia(l["vigentes"])])

    def test_repetir_no_crea_versiones_y_lo_rechazado_no_vuelve(self):
        l = aprobado()
        self.assertIsNone(publicar(l)[0])
        l = con_avance(l, 32)
        esperando = version(8, "pronostico", publicar(l)[0]["contenido"])
        self.assertEqual(publicar(l | {"por_revisar": [esperando]})[1]["id"], 8)
        self.assertIn("ya rechazó", publicar(l | {"rechazado": esperando})[2])
        self.assertEqual(publicar(con_avance(l, 31) | {"por_revisar": [esperando]})[0]["reemplaza_a"], [8])  # uno nuevo saca al que esperaba

    def test_falta_un_documento_o_hay_dos(self):
        v = leido()["vigentes"]
        for lista, frase in ((v[1:], "Falta el documento de tipo contrato"), ([*v, v[1]], "Hay 2 documentos vigentes de tipo gantt")):
            with self.assertRaisesRegex(SinPronostico, frase):
                separar(lista)

    def test_la_evidencia_no_lleva_el_resultado(self):
        refs = [e.ref for e in evidencia(leido()["vigentes"])]
        self.assertEqual(refs, ["planificacion/muros/avance_pct", "contratos/plazo/fecha_termino", "contratos/plazo/precio_uf", "contratos/condiciones/multa", "contratos/condiciones/tope_multa"])


BACKEND = Path(__file__).resolve().parents[2]
ficha = importlib.util.spec_from_file_location("campos", BACKEND / "tests" / "campos.py")
campos = importlib.util.module_from_spec(ficha)
ficha.loader.exec_module(campos)


class TodosLosCampos(unittest.TestCase):
    """Cambia un campo a la vez, junto con una medición que sola es un cambio chico. Todo lo demás tiene que nombrarse en los motivos."""

    def setUp(self):
        l = json.loads((BACKEND / "datos" / "ejemplos" / "constructora-versiones" / "edificio-mirador" / "llegadas.json").read_text(encoding="utf-8"))["llegadas"]
        self.antes = [version(i, d["tipo"], copy.deepcopy(d["contenido"]), d["nombre"], fuente=d["fuente"], fecha=d["fecha"], confianza=d["confianza"]) for i, d in enumerate([*l["inicio"], *l["anexo_firmado"]], 1)]
        self.medir(self.antes, "2026-11-20", obra_gruesa=100, instalaciones=48, ventanas=30)
        self.aprobada = version(90, "pronostico", self.publicar(self.antes)["contenido"])
        self.nueva = copy.deepcopy(self.antes)
        self.medir(self.nueva, "2026-11-21", obra_gruesa=100, instalaciones=49, ventanas=31)
        for v in self.nueva:
            v["id"] += 100

    def medir(self, docs, fecha, **avances):
        gantt, informe = next(v for v in docs if v["tipo"] == "gantt"), next(v for v in docs if v["nombre"] == "informe-inspeccion.pdf")
        gantt["contenido"]["datos"]["fecha_avance"] = informe["fecha"] = fecha
        for p in gantt["contenido"]["datos"]["partidas"]:
            p |= {"avance_pct": avances.get(p["id"], 0)} | ({"termino_real": "2026-11-19"} if p["id"] == "obra_gruesa" else {})
        informe["contenido"]["respaldos"] = {f"planificacion/{k}/avance_pct": v for k, v in avances.items()} | {"planificacion/obra_gruesa/termino_real": "2026-11-19"}

    def publicar(self, docs, aprobada=()):
        l = {"vigentes": [*docs, *aprobada], "por_revisar": [], "rechazado": None, "alertas": []}

        def buscar(ref):
            return next(({"valor": v["contenido"]["respaldos"][ref], "documento": v["fuente"]} for v in docs if v["tipo"] == "respaldo" and ref in v["contenido"].get("respaldos", {})), None)
        return armar(l, calcular(l["vigentes"], []), [], contrastar("p", evidencia(l["vigentes"]), buscar), hoy=date(2026, 11, 21))[0]

    def motivos(self, docs):
        """None si con ese cambio ya no se puede calcular: tampoco hay pronóstico."""
        try:
            cuerpo = self.publicar(docs, [self.aprobada])
        except (SinPronostico, KeyError, TypeError, AttributeError, ValueError):
            return None
        self.assertEqual(cuerpo["estado"], "a_revisar")
        return cuerpo["contenido"]["motivos"]

    def test_cada_campo_que_no_es_el_avance_se_nombra(self):
        self.assertEqual(self.motivos(self.nueva), [SIN_MOTIVOS])
        callados, probados = set(), 0
        for i, v in enumerate(self.nueva):
            for donde, cambiar in campos.cambios_de({k: v[k] for k in ("contenido", "fuente", "confianza")}):
                if donde != ("desconocido",):  # fuera del contenido no hay campos libres: la ficha los rechaza
                    docs = copy.deepcopy(self.nueva)
                    campos.aplicar(docs[i], donde, cambiar)
                    probados += 1
                    if self.motivos(docs) == [SIN_MOTIVOS]:
                        callados.add((v["tipo"], donde[-1]))
        self.assertGreater(probados, 250)
        # Un avance a menos de 2 % del que dice el otro documento se toma como redondeo. La fuente del informe cambia en cada medición
        self.assertLessEqual(callados, {("gantt", "avance_pct"), ("respaldo", "fuente"), *(("respaldo", f"planificacion/{p}/avance_pct") for p in ("obra_gruesa", "instalaciones", "ventanas"))})

    def test_quitar_o_agregar_un_documento(self):
        for i, v in enumerate(self.nueva):
            with self.subTest("sin " + v["nombre"]):
                self.assertNotEqual(self.motivos(self.nueva[:i] + self.nueva[i + 1:]), [SIN_MOTIVOS])
        extra = version(300, "respaldo", {"respaldos": {"caja/x": 1}}, "otro.pdf")
        self.assertIn("respaldo/otro.pdf (es nuevo)", self.motivos([*self.nueva, extra])[0])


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
        with self.assertRaisesRegex(ValueError, "no está vigente"):  # un respaldo no puede sacar al contrato
            preparar(self.doc("respaldo", {"respaldos": {"a": 1}}, reemplaza=["contrato"]), l)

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
        l["ya_rigen"] = []
        contrato, suelto = ficha("contrato", "nuevo.pdf", l["vigentes"][0]["contenido"], reemplaza=["contrato"]), ficha("anexo", "a.pdf", None)
        c, a = preparar_lista([contrato, suelto], l)
        self.assertEqual((c["reemplaza_a"], a["anexo_de"]), ([1], -1))  # -1: el primero de la lista
        self.assertEqual([v["id"] for v in l["vigentes"]], [1, 2, 3, 4])  # revisar no cambia lo leído
        with self.assertRaisesRegex(ValueError, "Documento 2: .*incompleta.*Documento 3: .*dos veces"):
            preparar_lista([suelto, {"tipo": "gantt"}, suelto], l)

    def test_la_configuracion_y_el_contrato_solo_entran_directo_la_primera_vez(self):
        l, vacio = leido(), {"vigentes": [], "por_revisar": [], "ya_rigen": []}
        for tipo, i in (("configuracion", 3), ("contrato", 0)):
            with self.subTest(tipo):
                d = self.doc(tipo, l["vigentes"][i]["contenido"])
                self.assertEqual((preparar(d, vacio)["estado"], preparar(d, l)["estado"]), ("vigente", "a_revisar"))
                dos = [d.model_copy(update={"nombre": n}).model_dump(mode="json") for n in ("a", "b")]
                self.assertEqual([c["estado"] for c in preparar_lista(dos, vacio)], ["vigente", "a_revisar"])

    def test_si_el_anterior_espera_el_siguiente_tambien(self):
        l = leido()
        l["por_revisar"] = [version(7, "anexo", {}, "anexo-1.pdf")]
        c = preparar(self.doc(), l)
        self.assertEqual((c["estado"], c["reemplaza_a"]), ("a_revisar", [7]))
        self.assertEqual(preparar(self.doc(nombre="anexo-2.pdf"), l)["estado"], "vigente")

    def test_un_respaldo_solo_trae_lo_que_respalda(self):
        with self.assertRaisesRegex(ValueError, "solo los datos que respalda"):
            preparar(self.doc("respaldo", {"respaldos": {"a": 1}, "datos": 1}), leido())

    def test_un_pronostico_no_entra_como_documento(self):
        with self.assertRaises(ValueError):
            self.doc("pronostico")


if __name__ == "__main__":
    unittest.main()
