import unittest

from app.dominio import juntar, revisar_obra
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import EfectoCaja, Evidencia, Hallazgo, Salida, Veredicto


def hallazgo(agente, id="1", severidad="baja", impacto=None, costo=0, dias=0, partida="p", deriva=()):
    return Hallazgo(id=f"{agente}/{id}", causa=agente, partida=partida, deriva_por=list(deriva), fecha="2026-12-19", titulo="t", severidad=severidad, impacto_clp=impacto,
                    evidencia=[Evidencia(tipo="fila", ref="r", valor=1, fecha="2026-12-18")], accion_recomendada="a", decide="Jefe de obra", confianza=1,
                    efecto_caja=EfectoCaja(costo_clp=costo, dias_atraso_min=dias, dias_atraso_max=dias))


class Falsos:
    """Vecinos de prueba: salidas[agente] es una lista de hallazgos, un estado o una falla."""
    tenant, obra, tipo_obra = "t", "o", None

    def __init__(self, salidas, veredictos=None, caja=True):
        self.salidas, self.veredictos, self.caja, self.avisos = salidas, veredictos or {}, caja, {}

    def deriva_siempre(self):
        return {"contratos"}

    def conectados(self):
        return list(self.salidas)

    def sin_conectar(self):
        return []

    def correr(self, nombre, disparador):
        s = self.salidas[nombre]
        if isinstance(s, Exception):
            raise s
        if isinstance(s, str):
            return Salida(agente=nombre, run_id="r", estado=s, mensaje="m")
        return Salida(agente=nombre, run_id="r", estado="ok", hallazgos=s)

    def contrastar(self, h):
        v = self.veredictos.get(h.id, "confirmada")
        if isinstance(v, Exception):
            raise v
        return Veredicto(hallazgo_id=h.id, resultado=v, detalle="d")

    def proyectar(self, costo_clp=0, dias_atraso=0):
        if not self.caja:
            raise FallaVecino("agente caja", "no respondió a tiempo")
        saldo = 50 - costo_clp
        return {"cumple": saldo >= 0, "peor_saldo_clp": saldo, "cruza_en": None if saldo >= 0 else "2027-01-01"}

    def cerrar(self, vigentes, revisados, falto, datos_al):
        self.revisados, self.falto = revisados, falto
        return []

    def escalar(self, ahora):
        return []

    def avisar(self, a):
        self.avisos[a.clave] = a
        return {"estado": "creado"}


class Orquestador(unittest.TestCase):
    def decision(self, h, veredicto="confirmada"):
        return revisar_obra(Falsos({h.causa: [h]}, {h.id: veredicto}))["hallazgos"][0]["decision"]

    def test_que_hace_con_cada_hallazgo(self):
        self.assertEqual(self.decision(hallazgo("a")), "vigilar")
        self.assertEqual(self.decision(hallazgo("a", severidad="media")), "notificar")
        self.assertEqual(self.decision(hallazgo("a", severidad="critica")), "escalar")

    def test_siempre_a_una_persona(self):
        self.assertEqual(self.decision(hallazgo("a", impacto=1)), "escalar")
        self.assertEqual(self.decision(hallazgo("a"), "contradicha"), "escalar")
        self.assertEqual(self.decision(hallazgo("a"), FallaVecino("supervisor", "cayó")), "escalar")

    def test_tambien_si_lo_grave_viene_solo_en_el_efecto_o_en_el_tema(self):
        for h in (hallazgo("a", costo=50_000_000), hallazgo("a", dias=60), hallazgo("a", deriva=["seguridad"]), hallazgo("contratos", severidad="media")):
            self.assertEqual(self.decision(h), "escalar")

    def test_partidas_distintas(self):
        e = juntar([hallazgo("a", costo=10, dias=10, partida="x"), hallazgo("b", costo=20, dias=10, partida="y")])
        self.assertEqual(e["mejor"], {"costo_clp": 30, "dias_atraso": 10})
        self.assertEqual(e["peor"], {"costo_clp": 30, "dias_atraso": 20})

    def test_misma_partida_puede_ser_el_mismo_problema(self):
        e = juntar([hallazgo("a", costo=10, dias=10), hallazgo("b", costo=10, dias=10)])
        self.assertEqual((e["mejor"]["costo_clp"], e["peor"]["costo_clp"], e["peor"]["dias_atraso"]), (10, 20, 20))

    def test_los_atrasos_de_un_mismo_agente_corren_a_la_vez(self):
        e = juntar([hallazgo("a", id="1", dias=13, partida="x"), hallazgo("a", id="2", dias=10, partida="y")])
        self.assertEqual((e["mejor"]["dias_atraso"], e["peor"]["dias_atraso"]), (13, 13))

    def test_lo_que_no_se_sabe_se_dice(self):
        h = hallazgo("a")
        h.efecto_caja = EfectoCaja()
        self.assertEqual(juntar([h])["sin_cuantificar"], ["a/1"])
        v = Falsos({"a": [h], "b": [hallazgo("b", impacto=90, costo=90)]})
        revisar_obra(v)
        self.assertIn("No incluye 1 aviso", v.avisos["meta/caja"].texto)

    def test_avisa_cuando_lo_confirmado_rompe_la_meta(self):
        v = Falsos({"a": [hallazgo("a", impacto=40, costo=40)], "b": [hallazgo("b", impacto=20, costo=20)]})
        self.assertFalse(revisar_obra(v)["meta"]["cumple"])
        self.assertTrue(v.avisos["meta/caja"].requiere_decision)  # el agente de caja no avisó: es la única alerta
        v = Falsos({"a": [hallazgo("a", costo=60)], "caja": [hallazgo("caja")]})
        revisar_obra(v)
        self.assertFalse(v.avisos["meta/caja"].requiere_decision)  # informa: se decide en cada aviso
        self.assertEqual(v.avisos["meta/caja"].severidad, "critica")

    def test_lo_que_esta_en_duda_cuenta_y_se_dice(self):
        for duda in ("contradicha", "sin_contraste"):
            v = Falsos({"a": [hallazgo("a", impacto=90, costo=90)]}, {"a/1": duda})
            m = revisar_obra(v)["meta"]
            self.assertEqual((m["cumple"], m["peor_saldo_clp"], m["confirmado_clp"], m["en_duda"]), (False, -40, 50, ["a/1"]))
            self.assertIn("Solo con lo confirmado quedaría en $50", v.avisos["meta/caja"].texto)

    def test_sin_supervisor_la_caja_no_mejora_ni_se_cierra_el_aviso(self):
        v = Falsos({"a": [hallazgo("a", impacto=90, costo=90)]}, {"a/1": FallaVecino("supervisor", "cayó")})
        r = revisar_obra(v)
        self.assertEqual((r["meta"]["cumple"], set(r["sin_revisar"]), v.revisados), (False, {"supervisor"}, ["a"]))

    def test_un_respaldo_muy_largo_no_bota_los_avisos(self):
        class Largo(Falsos):
            def contrastar(self, h):
                return Veredicto(hallazgo_id=h.id, resultado="confirmada", detalle="x" * 5000)
        v = Largo({"a": [hallazgo("a")]})
        revisar_obra(v)
        self.assertEqual(len(v.avisos["a/1"].respaldo), 1000)

    def test_si_uno_falla_los_demas_siguen_y_se_dice_cual(self):
        v = Falsos({"a": FallaVecino("agente a", "no respondió a tiempo"), "b": [hallazgo("b", severidad="media")], "c": "sin_datos", "d": "sin_cambios"})
        r = revisar_obra(v)
        self.assertEqual(set(r["sin_revisar"]), {"a", "c", "d"})
        self.assertEqual(set(v.avisos), {"b/1", "meta/sin_revisar"})

    def test_sin_caja_lo_dice_y_no_da_la_meta_por_cumplida(self):
        v = Falsos({"a": []}, caja=False)
        self.assertIsNone(revisar_obra(v)["meta"])
        self.assertEqual(v.avisos["meta/sin_revisar"].severidad, "critica")

    def test_sin_cambios_no_se_da_por_revisado(self):
        self.assertIn("a", revisar_obra(Falsos({"a": "sin_cambios", "b": []}))["sin_revisar"])

    def test_dice_que_falto_para_que_el_semaforo_no_mienta(self):
        class SinEntrega(Falsos):
            def sin_conectar(self):
                return ["planificacion"]

            def avisar(self, a):
                raise FallaVecino("notificaciones", "no respondió a tiempo")
        v = SinEntrega({"a": "sin_datos", "b": [hallazgo("b")]})
        revisar_obra(v)
        self.assertEqual(v.falto, ["a", "entrega de avisos", "planificacion"])
        v = Falsos({"a": []})
        revisar_obra(v)
        self.assertEqual(v.falto, [])

    def test_cierra_solo_lo_que_se_alcanzo_a_revisar(self):
        v = Falsos({"a": FallaVecino("agente a", "cayó"), "b": []})
        revisar_obra(v)
        self.assertEqual(v.revisados, ["b"])
