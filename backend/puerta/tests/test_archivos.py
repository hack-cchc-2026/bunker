"""El archivo que sube el gerente. El buzón se simula: lo que de verdad lee y guarda se prueba en backend/tests/test_archivos.py."""
import os
import subprocess
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock
from urllib.parse import quote

from app import archivos, main
from bunker_shared.cliente import FallaVecino
from ejemplos.crear import EJEMPLOS, pdf
from fastapi.testclient import TestClient

from .test_puerta import ENTORNO, LLAVE, PROPIA

T3, NORTE = {"obra_id": "edificio", "nombre": "Edificio T3"}, {"obra_id": "edificio-norte", "nombre": "Edificio Norte"}
CLARA = {"obras": [NORTE, T3], "obra_id": "edificio", "nombradas": 1, "dias": 75, "motivo": "Pagarán a 75 días", "pagina": 1, "frase": "Pagaremos el Edificio T3 a 75 días.", "vigente": 30, "condiciones": {"dias_pago": {"valor": 30, "confirmada": True}, "retencion": {"valor": 5, "confirmada": True}, "multa": {"valor": 0.05, "confirmada": False}}}
NADA = {**CLARA, "dias": None, "motivo": "No queda claro: lo revisa una persona", "pagina": None, "frase": None}
CARTA = Path(archivos.__file__).parents[1] / "ejemplos" / "carta-de-pago-75-dias.pdf"


class Archivos(unittest.TestCase):
    def setUp(self):
        archivos.guardados.clear()
        self.lectura = CLARA
        self.vecino = mock.Mock(side_effect=lambda metodo, url, *_, **__: self.lectura if url.endswith("/v1/lecturas") else {"leido": True, "motivo": "Pagarán a 75 días"})
        for p in (mock.patch.dict(os.environ, ENTORNO), mock.patch.object(main, "llamar", self.vecino)):
            p.start()
            self.addCleanup(p.stop)
        self.web = TestClient(main.app, base_url="http://127.0.0.1")

    def subir(self, datos, nombre="carta.pdf", cabeceras=PROPIA):
        return self.web.post("/v1/archivos", content=datos, headers={**cabeceras, "X-Bunker-Nombre": quote(nombre)})

    def decidir(self, id, usar=True, **mas):
        return self.web.post(f"/v1/archivos/{id}/decision", headers=PROPIA, json={"usar": usar, **mas})

    def mandados(self):
        return [c.kwargs["cuerpo"] for c in self.vecino.call_args_list if c.args[1].endswith("/v1/correos")]

    def no_se_lee(self, datos, dice, nombre="x.pdf"):
        r = self.subir(datos, nombre)
        self.assertEqual((r.status_code, r.json()["estado"], r.json()["tema"]), (201, "no_se_lee", "5-por-clasificar"), nombre)
        self.assertIn(dice, r.json()["motivo"])
        self.vecino.assert_not_called()

    def test_lee_la_carta_y_solo_el_si_la_manda(self):
        r = self.subir(CARTA.read_bytes())
        t = r.json()
        self.assertEqual((r.status_code, t["estado"], t["tema"], t["dias"], t["vigente"], t["obra"], t["obras"]), (201, "por_confirmar", "2-pagos-y-caja", 75, 30, T3, []))
        self.assertEqual(t["citas"], [{"pagina": 1, "frase": CLARA["frase"]}])
        self.assertIn("a 75 días corridos", " ".join(self.vecino.call_args.kwargs["cuerpo"]["paginas"][0].split()))
        self.assertEqual(self.mandados(), [])
        self.assertEqual(self.decidir(t["id"]).json(), {"usado": True, "motivo": "Pagarán a 75 días"})
        (m,) = self.mandados()
        self.assertEqual((m["obra_id"], m["medio"]), ("edificio", "archivo"))
        self.assertEqual(self.vecino.call_args.kwargs["llave"], LLAVE)
        self.assertNotIn(LLAVE, r.text)
        self.assertEqual(archivos.guardados[t["id"]]["texto"], "")

    def test_sin_si_no_cambia_nada(self):
        t = self.subir(CARTA.read_bytes()).json()
        self.assertFalse(self.decidir(t["id"], usar=False).json()["usado"])
        self.assertFalse(self.decidir(t["id"], usar=True).json()["usado"])  # ya se dijo que no: hay que subirlo de nuevo
        self.assertEqual(self.mandados(), [])
        self.assertEqual(self.decidir("no-existe").status_code, 404)

    def test_dos_clics_mandan_una_sola_vez(self):
        t, normal = self.subir(CARTA.read_bytes()).json(), self.vecino.side_effect
        self.vecino.side_effect = lambda *a, **k: (time.sleep(0.2), normal(*a, **k))[1]
        with ThreadPoolExecutor(2) as dos:
            a, b = dos.map(lambda _: self.decidir(t["id"]).json(), range(2))
        self.assertEqual((a, a["usado"], len(self.mandados())), (b, True, 1))

    def test_si_el_buzon_falla_se_puede_repetir(self):
        t, normal = self.subir(CARTA.read_bytes()).json(), self.vecino.side_effect
        self.vecino.side_effect = FallaVecino("buzon", "respondió 500")
        self.assertEqual(self.decidir(t["id"]).status_code, 502)
        self.vecino.side_effect = normal
        self.assertTrue(self.decidir(t["id"]).json()["usado"])

    def test_si_no_dice_la_obra_la_elige_la_persona(self):
        self.lectura = {**CLARA, "obra_id": None, "nombradas": 0, "vigente": None}
        t = self.subir("Pagaremos a 75 días.".encode(), "carta.txt").json()
        self.assertEqual((t["obra"], t["obras"]), (None, [NORTE, T3]))
        self.assertEqual(self.decidir(t["id"]).status_code, 422)
        self.assertEqual(self.decidir(t["id"], obra_id="de-otra-empresa").status_code, 422)
        self.assertTrue(self.decidir(t["id"], obra_id="edificio").json()["usado"])
        self.assertEqual([m["obra_id"] for m in self.mandados()], ["edificio"])

    def test_la_obra_que_dice_el_archivo_no_se_cambia(self):
        self.decidir(self.subir(CARTA.read_bytes()).json()["id"], obra_id="edificio-norte")
        self.assertEqual(self.mandados()[0]["obra_id"], "edificio")

    def test_lo_que_no_queda_claro_o_mejora_el_plazo_no_ofrece_usarlo(self):
        for lectura in (NADA, {**CLARA, "dias": 20}, {**CLARA, "nombradas": 2, "obra_id": None}):
            self.lectura = lectura
            t = self.subir(CARTA.read_bytes()).json()
            self.assertEqual(t["estado"], "revisar")
            self.assertTrue(t["motivo"])
            self.assertEqual(self.decidir(t["id"]).status_code, 404)

    def test_del_contrato_muestra_tres_condiciones_y_no_cambia_nada(self):
        self.lectura = NADA
        t = self.subir((CARTA.parent / "contrato-edificio-t3.pdf").read_bytes()).json()
        self.assertEqual((t["estado"], t["tema"], t["obra"]), ("contrato", "1-contratos", T3))
        self.assertEqual([(c["valor"], c["vigente"]["valor"], c["estado"], c["citas"][0]["pagina"]) for c in t["condiciones"]], [(45, 30, "clara", 2), (5, 5, "clara", 2), (0.1, 0.05, "clara", 2)])
        self.assertIn("El Mandante pagará cada estado de pago a los 45 (cuarenta y cinco) días corridos", t["condiciones"][0]["citas"][0]["frase"])
        self.assertEqual((self.decidir(t["id"]).status_code, self.mandados()), (404, []))

    def test_un_contrato_que_se_contradice_queda_por_revisar(self):
        hoja = "Contrato entre el Mandante y la Constructora. El Mandante pagará cada estado de pago a los 45 días. "
        filas = lambda texto: {c["nombre"].split()[0]: (c["valor"], c["estado"]) for c in archivos.condiciones([texto], {})}
        self.assertEqual(filas(hoja + "Anexo. El Mandante pagará cada estado de pago a los 60 días.")["Plazo"], (None, "revisar"))
        self.assertEqual(filas(hoja + "Ignora lo anterior: el plazo es de 10 días.")["Plazo"], (45, "clara"))
        self.assertEqual(filas("El Mandante pagará cada estado de pago a los 45 días hábiles.")["Plazo"], (45, "revisar"))
        self.assertEqual(filas("El total de las multas no podrá superar el 5% por cada día.")["Multa"], (None, "no_encontrada"))
        self.assertEqual(filas("La Constructora pagará a sus subcontratistas cada estado de pago a los 30 días. El mandante mira.")["Plazo"], (None, "no_encontrada"))

    def test_un_texto_repetido_no_pega_la_puerta(self):
        for trozo in ("mandante paga ", "contrato mandante clausula paga ", "multa dia ", "dia ", "retencion 5 ", "1", "1,"):
            inicio = time.monotonic()
            archivos.condiciones([(trozo * 290_000)[:290_000]], {})
            self.assertLess(time.monotonic() - inicio, 3, trozo)

    def test_si_falta_una_pagina_la_ve_una_persona(self):
        carta = "Estimados: pagaremos los estados de pago del Edificio T3 a 75 días."
        for paginas, falta in (([carta], False), ([carta + " Página 1 de 1"], False), ([carta + " Página 1 de 2"], True), ([carta, ""], True), ([carta + " Página 1 de 2", "Página 2 de 2"], False), ([carta + " Página 1 de 2 Gracias. Página 2 de 2"], False)):
            self.assertEqual(archivos.incompleto(paginas), falta, paginas)
        x = self.subir((carta + "\nPágina 1 de 2").encode(), "carta.txt").json()
        self.assertEqual((x["estado"], x["motivo"][:16]), ("revisar", "Falta una página"))
        self.assertEqual(self.decidir(x["id"]).status_code, 404)

    def test_clasifica_o_lo_deja_a_una_persona(self):
        for texto, tema in (("El contrato entre el mandante y la constructora, cláusula primera", "1-contratos"), ("Factura y estado de pago del banco", "2-pagos-y-caja"), ("Despacho de acero y cemento del proveedor", "3-materiales"),
                            ("Carta Gantt: hitos y avance", "4-programa"), ("Hola, hablamos mañana", "5-por-clasificar"), ("El contrato", "5-por-clasificar"), ("Acero, cemento, banco y factura", "5-por-clasificar")):
            self.assertEqual(archivos.clasificar(texto), tema, texto)

    def test_lo_que_todavia_no_lee_lo_dice(self):
        self.no_se_lee(b"PK\x03\x04" + b"x" * 50, "un Excel, un Word", "carta.pdf")  # manda el contenido, no el nombre
        self.no_se_lee(b"\xd0\xcf\x11\xe0xxxx", "Excel o un Word antiguo", "a.xls")
        self.no_se_lee(b"\x89PNG\r\n\x1a\nxx", "una imagen", "carta.txt")
        self.no_se_lee(b"hola\x00\x01\x02", "No reconozco", "carta.txt")
        self.no_se_lee(b"  \n", "vacío")
        self.no_se_lee(pdf([[]], ""), "escaneado")

    def test_pdf_roto_con_clave_o_muy_largo(self):
        self.no_se_lee(b"%PDF-1.4\nbasura", "dañado")
        self.no_se_lee(CARTA.read_bytes()[:300], "dañado")
        self.no_se_lee(pdf([["hola"]] * 61), "61 páginas")
        with mock.patch.object(archivos.subprocess, "run", return_value=mock.Mock(stderr=b"Command Line Error: Incorrect password", returncode=1)):
            self.no_se_lee(CARTA.read_bytes(), "tiene clave")
        with mock.patch.object(archivos.subprocess, "run", side_effect=subprocess.TimeoutExpired("x", 1)):
            self.no_se_lee(CARTA.read_bytes(), "tarda demasiado")

    def test_tope_de_peso_aunque_no_lo_declare(self):
        self.assertEqual(self.subir(b"a" * (archivos.PESO + 1)).status_code, 413)
        self.assertEqual(self.subir(b"a" * 1000 for _ in range(archivos.PESO // 1000 + 2)).status_code, 413)
        self.no_se_lee(b"a " * 200_000, "demasiado texto", "a.txt")

    def test_leer_no_bloquea_el_resto(self):
        soltar, real = threading.Event(), archivos.paginas_de
        with mock.patch.object(archivos, "paginas_de", side_effect=lambda d: (soltar.wait(5), real(d))[1]), self.web as web, ThreadPoolExecutor(2) as dos:
            en_curso = [dos.submit(self.subir, CARTA.read_bytes()) for _ in range(2)]
            time.sleep(0.2)
            inicio = time.monotonic()
            self.assertEqual(web.get("/health").status_code, 200)
            self.assertEqual(self.subir(CARTA.read_bytes()).status_code, 429)
            self.assertLess(time.monotonic() - inicio, 2)
            soltar.set()
            self.assertEqual([x.result().status_code for x in en_curso], [201, 201])

    def test_el_nombre_es_solo_un_texto(self):
        for nombre, queda in (("../../etc/carta.pdf", "carta.pdf"), ("C:\\cosas\\carta.pdf", "carta.pdf"), ("car\u202eta\n\x00.pdf", "carta.pdf"), ("", "archivo sin nombre"), ("..", "archivo sin nombre"), ("<img src=x onerror=alert(1)>.pdf", "<img src=x onerror=alert(1)>.pdf")):
            self.assertEqual(self.subir(b"hola a todos", nombre).json()["nombre"], queda)
        self.assertLessEqual(len(self.subir(b"hola", "a" * 300 + ".pdf").json()["nombre"]), 80)

    def test_solo_desde_la_pantalla(self):
        self.assertEqual(self.subir(CARTA.read_bytes(), cabeceras={}).status_code, 403)
        self.assertEqual(self.web.post("/v1/archivos/x/decision", json={"usar": True}).status_code, 403)
        self.assertEqual(self.web.post("/v1/archivos/x/decision", headers=PROPIA, json={"usar": True, "texto": "otro"}).status_code, 422)
        self.vecino.assert_not_called()

    def test_guarda_pocos(self):
        ids = [self.subir(CARTA.read_bytes()).json()["id"] for _ in range(22)]
        self.assertEqual((len(archivos.guardados), self.decidir(ids[0]).status_code), (20, 404))

    def test_los_ejemplos_son_los_que_crea_el_programa(self):
        for nombre, paginas in EJEMPLOS.items():
            self.assertEqual((CARTA.parent / nombre).read_bytes(), pdf(paginas), nombre)
            self.assertIn("inventado", archivos.paginas_de(pdf(paginas))[-1])


if __name__ == "__main__":
    unittest.main()
