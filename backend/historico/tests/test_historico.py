import unittest

from app.dominio import al_dia, cambios, eventos_de_alertas, exposicion, inconsistencias, traza


def v(id, tipo="gantt", nombre="g", estado="vigente", h=None, version=1, obra="o", **mas):
    return {"id": id, "tipo": tipo, "nombre": nombre, "estado": estado, "hash_contenido": h or f"h{id}", "version": version, "obra_id": obra, "reemplaza_a": [], "anexo_de": None, "original": None, "contenido": {}, "danado": None, "ultimo_cambio": "publicada", "creada": "x", "confianza": 0.9, **mas}


def pronostico(id, obra, uf, contrato="c1", estado="vigente", **mas):
    d = lambda i, h: {"id": i, "version": 1, "hash_contenido": h, "fuente": "f", "fecha": "2026-12-01"}
    return v(id, "pronostico", "pronostico", estado, obra=obra, contenido={
        "documentos": {"contrato/c.pdf": d(1, contrato), "gantt/g": d(2, "hg"), "anexo/a-1.pdf": d(3, "ha")}, "comprobacion": {"resultado": "confirmada"}, "externos": [{"id": "materiales_vs_uf", "fuente": "CChC", "fecha": "2026", "url": "u"}],
        "calculo": {"costo_uf": {"total": {"min": 0, "max": uf}}, "traza": [{"numero": "desvio_dias", "valor": [1, 2], "como": "x", "usa": [{"ref": "planificacion/muros/avance_pct", "valor": 32}, {"ref": "anexo/a-1.pdf/aumento_plazo_dias", "valor": 5}, {"ref": "economia/materiales_vs_uf/uf_pct", "valor": 4}]}]}}, **mas)


class Historico(unittest.TestCase):
    def test_que_quien_cuando_y_de_que_version_a_cual(self):
        e = lambda n, id, que, quien: {"n": n, "version_id": id, "que": que, "quien": quien, "cuando": f"t{n}", "motivo": ""}
        r = cambios([v(1, estado="reemplazado"), v(2, version=2, reemplaza_a=[1])], [e(1, 1, "publicada", "supervisor"), e(2, 2, "por_revisar", "supervisor"), e(3, 2, "aprobada", "Jefe de obra"), e(4, 1, "reemplazada", "Jefe de obra")])
        self.assertEqual([(x["que"], x["quien"], x["cuando"], x["de_version"], x["a_version"]) for x in r],
                         [("publicada", "supervisor", "t1", None, "gantt g v1"), ("por_revisar", "supervisor", "t2", "gantt g v1", "gantt g v2"), ("aprobada", "Jefe de obra", "t3", "gantt g v1", "gantt g v2"), ("reemplazada", "Jefe de obra", "t4", "gantt g v1", None)])

    def test_reporta_lo_que_no_calza(self):
        r = inconsistencias([v(1), v(2, nombre="otra"), v(3, "contrato", "c1", "reemplazado"), v(4, "contrato", "c2"), v(5, "anexo", "a1", anexo_de=3), v(6, "presupuesto", "p", h="igual"), v(7, "respaldo", "copia", h="igual")])
        self.assertEqual(list(r), ["alerta/dos_vigentes/gantt", "alerta/anexo_sin_contrato/5", "alerta/misma_huella/igual"])

    def test_una_obra_ordenada_no_tiene_alertas(self):
        self.assertEqual(inconsistencias([v(1, estado="reemplazado", h="a"), v(2, version=2), v(3, "contrato", "c"), v(4, "anexo", "a1", anexo_de=3), v(5, "anexo", "a2", anexo_de=3), v(6, "respaldo", "r1"), v(7, "respaldo", "r2")]), {})

    def test_una_alerta_se_abre_y_se_cierra(self):
        self.assertEqual([(e["clave"], e["que"]) for e in eventos_de_alertas({"alerta/b": "x"}, [{"clave": "alerta/a", "que": "alerta", "detalle": "y"}, {"clave": "alerta/c", "que": "alerta", "detalle": "z"}, {"clave": "alerta/c", "que": "resuelta", "detalle": "z"}], "t")],
                         [("alerta/b", "alerta"), ("alerta/a", "resuelta")])

    def test_si_el_pronostico_esta_al_dia(self):
        p = lambda **k: v(9, "pronostico", "pronostico", calculado_con=[1, 2], **k)
        docs = [v(1), v(2, "flujo_caja", "f")]
        self.assertTrue(al_dia([]))
        self.assertFalse(al_dia(docs))
        self.assertTrue(al_dia([*docs, p()]))
        self.assertTrue(al_dia([*docs, p(estado="reemplazado", ultimo_cambio="rechazada")]))
        self.assertFalse(al_dia([*docs, p(estado="reemplazado", ultimo_cambio="reemplazada")]))
        self.assertTrue(al_dia([v(1), v(2, "flujo_caja", "f", "reemplazado"), v(3, "flujo_caja", "f"), p()]))  # la caja no entra en este cálculo
        self.assertFalse(al_dia([*docs, v(4, "respaldo", "r"), p()]))

    def test_cada_numero_llega_a_su_documento(self):
        usa = traza([v(1), v(2, estado="reemplazado"), v(3), pronostico(9, "o", 5)], 9)["numeros"][0]["usa"]
        self.assertEqual([u["origen"].get("documento") or u["origen"]["fuente"] for u in usa], ["gantt/g", "anexo/a-1.pdf", "CChC"])
        self.assertEqual((usa[0]["origen"]["hash_contenido"], usa[0]["origen"]["estado_hoy"]), ("hg", "reemplazado"))
        with self.assertRaises(LookupError):
            traza([v(1)], 1)


class Exposicion(unittest.TestCase):
    def test_suma_plata_por_empresa_y_no_porcentajes(self):
        r = exposicion([pronostico(1, "a", 100, "c1"), pronostico(2, "b", 50, "c2")])
        self.assertEqual((r["total_uf"], [o["obra_id"] for o in r["obras"]]), (150, ["a", "b"]))

    def test_no_cuenta_dos_veces_la_misma_obra_ni_el_mismo_contrato(self):
        r = exposicion([pronostico(1, "a", 100, "c1"), pronostico(2, "a", 80, "c1", estado="reemplazado"), pronostico(3, "a", 100, "c1"), pronostico(4, "copia-de-a", 70, "c1"), pronostico(5, "b", 999, "c2", estado="a_revisar"), pronostico(6, "d", None, "c3")])
        self.assertEqual((r["total_uf"], r["mismo_contrato_no_sumado"], r["con_version_por_revisar"], r["sin_cifra"]), (100, ["copia-de-a"], ["b"], ["d"]))


if __name__ == "__main__":
    unittest.main()
