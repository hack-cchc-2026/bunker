import copy
import unittest

from app.estimar_desvio import estimar_desvio


def partida(id, inicio, termino, avance, programado=None, espera=(), **mas):
    return {"id": id, "nombre": id.capitalize(), "inicio": inicio, "termino": termino, "avance_pct": avance, "critica": True, "depende_de": list(espera), **({} if programado is None else {"avance_programado_pct": programado}), **mas}


# Muros: 100 días, 1-10-2026 al 8-1-2027. Techo lo espera y toma 50 días: termina el 27-2-2027.
MUROS, TECHO = partida("muros", "2026-10-01", "2027-01-08", 32, 40), partida("techo", "2027-01-09", "2027-02-27", 0, 0, ["muros"])
ALZA = {"id": "materiales_vs_uf", "nombre": "Alza", "valor": 5.0, "uf_pct": 4.0, "unidad": "% anual", "fecha": "2026-08", "fuente": "CChC"}
TPM = {"id": "tpm", "nombre": "TPM", "valor": 4.75, "unidad": "% anual", "fecha": "2026-12-16", "fuente": "Banco Central", "por_que_no": "No es la tasa del banco"}


def condicion(valor, quien="Administrador de contrato"):
    return {"valor": valor, "confirmada_por": quien}


def caso(*partidas, medido="2026-11-10", termino="2027-02-27", precio=100_000, multa=condicion(0.05), tope=condicion(10), anexos=None, externos=(), costos=None, peso=1):
    partidas = partidas or (MUROS, TECHO)
    return dict(gantt={"fecha_avance": medido, "partidas": list(partidas)},
                presupuesto={"partidas": costos or [{"id": p["id"], "presupuesto_uf": 1000, "costo_real_uf": 400 if p["avance_pct"] else 0, "materiales_por_comprar_uf": 500} for p in partidas]},
                contrato={"plazo": {"fecha_termino": termino, "precio_uf": precio}, "datos": {"condiciones": {"multa": multa, "tope_multa": tope}}},
                anexos=anexos or {}, configuracion={"mes_extra_uf": 300, "peso_alza_materiales": peso}, externos=list(externos))


def correr(*a, **k):
    return estimar_desvio(**caso(*a, **k))


class Plazo(unittest.TestCase):
    def test_el_atraso_de_una_partida_critica_empuja_a_la_que_la_espera(self):
        r = correr()  # debería llevar 40 % y lleva 32 %: 8 días perdidos, 25 a este ritmo
        self.assertEqual(r["desvio_dias"], {"min": 8, "max": 25})
        self.assertEqual(r["termino_estimado"], {"min": "2027-03-07", "max": "2027-03-24"})
        self.assertEqual(r["ruta_critica"], ["muros", "techo"])

    def test_una_obra_al_dia_no_tiene_desvio(self):
        r = correr(MUROS | {"avance_pct": 40}, TECHO)
        self.assertEqual((r["desvio_dias"], r["costo_uf"]["total"], r["accion"]["tipo"]), ({"min": 0, "max": 0}, {"min": 0, "max": 0}, "seguir"))

    def test_una_partida_con_holgura_absorbe_su_atraso(self):
        # Cierre: 20 días, del 1 al 20 de noviembre, y nadie la espera. Se atrasa, pero la obra no.
        cierre = partida("cierre", "2026-11-01", "2026-11-20", 20, 45)
        r = correr(MUROS | {"avance_pct": 40}, TECHO, cierre)
        self.assertEqual(r["desvio_dias"]["max"], 0)
        self.assertNotIn("cierre", r["ruta_critica"])
        self.assertGreater(r["holgura_dias"]["cierre"], 0)

    def test_una_partida_no_critica_puede_volverse_critica(self):
        # Ventanas: 60 días desde el 1-10, con 40 de holgura. A este ritmo tomaría 60 × 66,7 ÷ 20 = 200 días: 141 de atraso.
        ventanas = partida("ventanas", "2026-10-01", "2026-11-29", 20, espera=())
        r = correr(MUROS | {"avance_pct": 40}, TECHO | {"depende_de": ["muros", "ventanas"]}, ventanas)
        self.assertEqual(r["desvio_dias"]["min"], 0)
        self.assertGreater(r["desvio_dias"]["max"], 0)
        self.assertEqual(r["ruta_critica"], ["ventanas", "techo"])

    def test_un_traslape_del_programa_no_es_atraso(self):
        self.assertEqual(correr(MUROS | {"avance_pct": 40}, TECHO | {"inicio": "2026-12-20"})["desvio_dias"], {"min": 0, "max": 0})

    def test_una_partida_empezada_tampoco_termina_si_falta_la_que_espera(self):
        techo = TECHO | {"inicio": "2026-11-01", "termino": "2027-01-20", "avance_pct": 15, "avance_programado_pct": 10}
        self.assertEqual(correr(MUROS, techo)["desvio_dias"], {"min": 0, "max": 13})  # muros terminaría el 2-2: el techo no puede cerrar el 20-1

    def test_avance_cero(self):
        r = correr(MUROS | {"avance_pct": 0}, TECHO)  # 40 días perdidos; a ritmo de 10 %, 300
        self.assertEqual((r["desvio_dias"], r["valor_ganado"]["spi"], r["confianza"]), ({"min": 40, "max": 300}, 0, 0.5))

    def test_obra_que_no_parte(self):
        r = correr(MUROS | {"avance_pct": 0, "avance_programado_pct": 0}, TECHO, medido="2026-09-01")
        self.assertEqual((r["valor_ganado"]["spi"], r["valor_ganado"]["cpi"], r["desvio_dias"]["max"]), (None, None, 0))

    def test_cerca_del_termino_el_spi_mejora_pero_los_dias_no(self):
        """Por eso los días no salen del SPI: muros va 30 días tarde y lleva 95 %."""
        r = correr(MUROS | {"avance_pct": 95, "avance_programado_pct": None}, medido="2027-02-07", termino="2027-01-08")
        self.assertEqual(r["valor_ganado"]["spi"], 0.95)
        self.assertGreaterEqual(r["desvio_dias"]["min"], 30)

    def test_obra_terminada(self):
        lista = MUROS | {"avance_pct": 100, "avance_programado_pct": None, "termino_real": "2027-01-18"}
        r = correr(lista, medido="2027-02-01", termino="2027-01-08")
        self.assertEqual((r["terminada"], r["desvio_dias"], r["dias_con_multa"], r["dudas"], r["ruta_critica"]), (True, {"min": 10, "max": 10}, {"min": 10, "max": 10}, [], []))
        self.assertIn("falta la fecha real", correr(MUROS | {"avance_pct": 100})["dudas"][0])

    def test_un_termino_real_imposible_se_rechaza(self):
        for caso, real, frase in (("después de medir", "2027-02-02", "después de la fecha de medición"), ("antes de empezar", "2026-09-30", "antes de empezar")):
            with self.subTest(caso), self.assertRaisesRegex(ValueError, f"Muros.*{frase}"):
                correr(MUROS | {"avance_pct": 100, "termino_real": real}, medido="2027-02-01")
        for real in ("2027-02-01", "2026-10-01"):
            correr(MUROS | {"avance_pct": 100, "termino_real": real}, medido="2027-02-01")

    def test_datos_que_no_sirven(self):
        for mal in ((MUROS | {"depende_de": ["techo"]}, TECHO), (MUROS, TECHO | {"depende_de": ["nada"]}), (MUROS, MUROS), (MUROS | {"avance_pct": 101}, TECHO), (MUROS | {"avance_pct": float("nan")}, TECHO),
                    (MUROS | {"termino": "2026-01-01"}, TECHO)):
            with self.subTest(mal), self.assertRaises(ValueError):
                correr(*mal)
        with self.assertRaises(ValueError):
            correr(costos=[{"id": "muros", "presupuesto_uf": 1, "costo_real_uf": 1}])


class Costo(unittest.TestCase):
    def test_multa_y_mes_extra(self):
        r = correr()["costo_uf"]  # 100.000 UF × 0,05 % = 50 UF al día; 300 UF al mes
        self.assertEqual(r, {"multa": {"min": 400, "max": 1250}, "mes_extra": {"min": 80, "max": 250}, "materiales": {"min": 0, "max": 0}, "total": {"min": 480, "max": 1500}})

    def test_el_tope_del_contrato(self):
        self.assertEqual(correr(tope=condicion(1))["costo_uf"]["multa"], {"min": 400, "max": 1000})

    def test_un_tope_sin_confirmar_no_se_usa_y_se_dice(self):
        r = correr(tope=condicion(1, None))
        self.assertEqual((r["costo_uf"]["multa"], r["confianza"]), ({"min": 400, "max": 1250}, 0.5))
        self.assertIn("tope", r["dudas"][0])
        self.assertIn("sin tope", next(t["como"] for t in r["traza"] if t["numero"] == "multa_uf"))
        self.assertEqual(correr(tope=None)["dudas"], [])  # el contrato no trae tope: no hay nada que confirmar

    def test_con_multa_nunca_dice_seguir(self):
        al_dia = (MUROS | {"avance_pct": 40}, TECHO)
        r = correr(*al_dia, termino="2027-02-17")  # la obra va al día, pero el programa termina 10 días después del contrato
        self.assertEqual((r["desvio_dias"]["max"], r["dias_con_multa"]["max"], r["accion"]["tipo"], r["accion"]["externa"]), (0, 10, "carta_aumento_plazo", True))
        self.assertNotIn("Seguir", r["accion"]["texto"])
        terminada = correr(MUROS | {"avance_pct": 100, "termino_real": "2027-01-18"}, medido="2027-02-01", termino="2027-01-08")
        self.assertEqual((terminada["accion"]["tipo"], terminada["accion"]["dias"]), ("carta_aumento_plazo", 10))
        self.assertEqual(correr(*al_dia)["accion"]["tipo"], "seguir")

    def test_un_aumento_de_plazo_baja_la_multa_y_no_el_atraso(self):
        r = correr(anexos={"anexo-1.pdf": {"aumento_plazo_dias": 20}})
        self.assertEqual((r["desvio_dias"], r["dias_con_multa"], r["fecha_comprometida"]), ({"min": 8, "max": 25}, {"min": 0, "max": 5}, "2027-03-19"))
        self.assertEqual((r["costo_uf"]["multa"], r["costo_uf"]["mes_extra"]), ({"min": 0, "max": 250}, {"min": 80, "max": 250}))

    def test_sin_multa_confirmada_no_se_inventa(self):
        r = correr(multa=condicion(0.05, None))
        self.assertEqual((r["costo_uf"]["total"], r["confianza"]), ({"min": None, "max": None}, 0.5))

    def test_valor_ganado(self):
        v = correr()["valor_ganado"]  # muros: 1.000 UF, 40 % programado, 32 % hecho, 400 gastados
        self.assertEqual((v["pv_uf"], v["ev_uf"], v["ac_uf"], v["spi"], v["cpi"]), (400, 320, 400, 0.8, 0.8))


class Externo(unittest.TestCase):
    def test_el_alza_ajusta_el_costo_y_no_los_dias(self):
        sin, con = correr(), correr(externos=[ALZA])
        self.assertEqual(sin["desvio_dias"], con["desvio_dias"])
        # 1.000 UF × (1,05 ÷ 1,04 − 1) × medio plazo: del 10-11 al 24-3 son 134 días
        self.assertEqual(con["costo_uf"]["materiales"]["max"], round(1000 * (1.05 / 1.04 - 1) * 134 / 2 / 365, 1))
        self.assertEqual((con["externos_aplicados"][0]["peso"], con["externos_aplicados"][0]["fuente"]), (1, "CChC"))

    def test_el_peso_es_explicito(self):
        self.assertEqual(correr(externos=[ALZA], peso=0)["costo_uf"]["materiales"], {"min": 0, "max": 0})

    def test_lo_que_no_se_relaciona_se_informa_y_no_se_aplica(self):
        r = correr(externos=[TPM])
        self.assertEqual((r["costo_uf"], r["desvio_dias"]), (correr()["costo_uf"], correr()["desvio_dias"]))
        self.assertEqual([(e["id"], e["por_que_no"]) for e in r["externos_informados"]], [("tpm", "No es la tasa del banco")])


class Forma(unittest.TestCase):
    def test_es_pura_y_repetible(self):
        entradas = caso(externos=[ALZA, TPM])
        copia = copy.deepcopy(entradas)
        self.assertEqual(estimar_desvio(**entradas), estimar_desvio(**entradas))
        self.assertEqual(entradas, copia)

    def test_cada_numero_dice_de_donde_sale(self):
        r = correr(externos=[ALZA], anexos={"anexo-1.pdf": {"aumento_plazo_dias": 3}})
        traza = {t["numero"]: t for t in r["traza"]}
        self.assertEqual(traza["desvio_dias"]["valor"], [8, 25])
        self.assertIn({"ref": "planificacion/muros/avance_pct", "valor": 32}, traza["desvio_dias"]["usa"])
        self.assertIn({"ref": "anexo/anexo-1.pdf/aumento_plazo_dias", "valor": 3}, traza["fecha_comprometida"]["usa"])
        self.assertIn({"ref": "economia/materiales_vs_uf", "valor": 5.0}, traza["materiales_uf"]["usa"])


if __name__ == "__main__":
    unittest.main()
