"""Lo que se ve en pantalla/agentes.html: cada evento sale de algo que pasó de verdad."""
import json
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import httpx  # noqa: E402
from bunker_shared.cliente import FallaVecino  # noqa: E402
from levantar import OBRA, Backend  # noqa: E402
from test_respaldo import modelo_falso  # noqa: E402

CINCO = ["caja", "contratos", "financiamiento", "materiales", "planificacion"]


class Eventos(unittest.TestCase):
    def ver(self, b):
        r = httpx.get(b.urls["puerta"] + "/v1/eventos", headers={"X-Bunker-Pantalla": "1"}, trust_env=False, timeout=20)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def nuevos(self, b, hacer):
        """Los eventos que dejó esto, y nada más."""
        hasta = max((e["numero"] for e in self.ver(b)["eventos"]), default=0)
        hacer()
        return [e for e in self.ver(b)["eventos"] if e["numero"] > hasta]

    def pares(self, eventos):
        return [(e["quien"], e["que"]) for e in eventos]

    def test_si_alba_abre_un_documento_queda_anotado_y_si_no_no(self):
        with Backend(demo=True) as b:
            b.correo("Pagaremos a 75 días.")
            es = self.nuevos(b, lambda: b.decir("¿Dónde dice el contrato que son 30 días?"))
            self.assertEqual(next(e["datos"] for e in es if e["que"] == "entendio"), {"como": "reglas", "tema": "respaldo", "ia_en_documentos": False})
            self.assertEqual({p for p in self.pares(es) if p[0] in ("biblioteca", "buzon")}, {("biblioteca", "consulto"), ("buzon", "correos")})
            self.assertEqual(es[-1]["datos"]["tarjeta"], "respaldo")
            self.assertNotIn("Mandante", json.dumps(es, ensure_ascii=False))  # ni la cita ni la pregunta quedan en el registro
            self.assertNotIn("Dónde dice", json.dumps(es, ensure_ascii=False))
            es = self.nuevos(b, lambda: b.decir("¿Hago factoring o pongo caja propia?"))
            self.assertNotIn("biblioteca", {e["quien"] for e in es})
            b.apagar("biblioteca")
            es = self.nuevos(b, lambda: b.decir("¿Dónde dice el contrato que son 30 días?"))
            self.assertEqual(next(e["estado"] for e in es if e["quien"] == "biblioteca"), "falla")

    def test_si_el_modelo_ayudo_a_buscar_en_los_documentos_se_dice(self):
        with modelo_falso(lambda *_: {"carpetas": ["contratos"], "seccion": None, "frase": None, "tema": None}), Backend(demo=True) as b:
            b.correo("Pagaremos a 75 días.")
            es = self.nuevos(b, lambda: b.decir("¿Qué dice el contrato sobre el seguro?"))
            self.assertTrue(next(e["datos"] for e in es if e["que"] == "entendio")["ia_en_documentos"])
            es = self.nuevos(b, lambda: b.decir("¿Hago factoring o pongo caja propia?"))
            self.assertEqual(next(e["datos"] for e in es if e["que"] == "entendio"), {"como": "reglas", "tema": "financiamiento", "ia_en_documentos": False})

    def test_correo_pregunta_y_aprobacion(self):
        with Backend(demo=True) as b:
            self.assertEqual(self.ver(b), {"eventos": [], "sin_respuesta": []})
            texto = "Pagaremos a 75 días."
            es = self.nuevos(b, lambda: b.correo(texto))
            pares = self.pares(es)
            self.assertEqual(pares[:3], [("buzon", "recibio"), ("buzon", "leyo"), ("orquestador", "reparte")])
            self.assertEqual(sorted(p[0] for p in pares[3:8]), CINCO)
            self.assertEqual(pares[8:], [("supervisor", "contrasto"), ("orquestador", "proyecto"), ("notificaciones", "guardo"), ("orquestador", "fin"), ("buzon", "fin")])
            self.assertEqual(len({e["vuelta"] for e in es}), 1)  # una sola historia, aunque pasó por dos servicios
            self.assertEqual({e["obra"] for e in es[1:]}, {OBRA})
            self.assertTrue(all(e["ms"] >= 0 for e in es[3:]))
            titulos = {a["titulo"] for a in b.avisos()}
            for e in es[3:8]:
                self.assertIn(e["resumen"], titulos)  # el hallazgo real, no un texto de adorno
            contraste = es[8]["datos"]
            self.assertEqual(sum(contraste["total"].values()), sum(e["datos"]["cuantos"] for e in es[3:8]))
            self.assertTrue(es[9]["resumen"].startswith("Sumando el material y los días de atraso, en el peor mes faltarían $350,4 millones."), es[9]["resumen"])
            self.assertEqual(es[10]["datos"]["cuantos"], len(b.avisos()))

            es = self.nuevos(b, b.conversacion)  # Alba habla primero
            self.assertEqual((es[-1]["quien"], es[-1]["que"]), ("alba", "fin"))
            self.assertIn("$314,9 millones", es[-1]["resumen"])
            self.assertEqual(self.nuevos(b, b.conversacion), [])  # mirar de nuevo no es trabajo

            pregunta = "¿Hago factoring o pongo caja propia?"
            es = self.nuevos(b, lambda: b.decir(pregunta))
            self.assertEqual({e["quien"] for e in es} & set(CINCO), {"financiamiento"})
            self.assertEqual(len({e["vuelta"] for e in es}), 1)
            self.assertEqual(next(e["datos"] for e in es if e["que"] == "entendio"), {"como": "reglas", "tema": "financiamiento", "ia_en_documentos": False})
            self.assertIn("línea del banco y factoring", next(e["resumen"] for e in es if e["quien"] == "financiamiento"))

            b.decir("apruébalo")
            es = self.nuevos(b, lambda: b.decir("sí"))
            self.assertIn(("notificaciones", "decidio"), self.pares(es))
            self.assertEqual(es[-1]["datos"]["borradores"], 3)
            self.assertEqual({e["quien"] for e in self.nuevos(b, lambda: b.decir("¿Qué dice la Cámara?"))}, {"alba"})
            todo = json.dumps(self.ver(b), ensure_ascii=False)
            for secreto in (texto, pregunta, "apruébalo", b.llave(), *b._servicio.values(), *b._hacia_datos.values()):
                self.assertNotIn(secreto, todo)

    def test_un_agente_caido_se_ve_y_los_demas_siguen(self):
        with Backend() as b:
            b.apagar("materiales")
            es = self.nuevos(b, b.revisar)
            estados = {e["quien"]: e["estado"] for e in es if e["que"] == "reviso"}
            self.assertEqual(estados, {n: "falla" if n == "materiales" else "ok" for n in CINCO})
            b.apagar("financiamiento")
            es = self.nuevos(b, lambda: b.decir("¿Hago factoring o pongo caja propia?"))
            self.assertEqual({e["estado"] for e in es if e["quien"] == "financiamiento"}, {"falla"})  # Alba lo intentó dos veces
            b.apagar("orquestador")  # el registro que queda se sigue viendo, y dice cuál falta
            self.assertEqual(self.ver(b)["sin_respuesta"], ["orquestador"])

    def test_una_empresa_no_ve_los_eventos_de_otra(self):
        with Backend() as b:
            b.revisar("constructora-dos")
            b.decir("¿Cómo van mis obras?", "constructora-dos")
            self.assertEqual(self.ver(b)["eventos"], [])
            for servicio in ("buzon", "orquestador", "asistente"):
                for cabeceras in ({}, {"X-Bunker-Llave": b._servicio[servicio]}):
                    self.assertIn(httpx.get(b.urls[servicio] + "/v1/eventos", headers=cabeceras, trust_env=False).status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
