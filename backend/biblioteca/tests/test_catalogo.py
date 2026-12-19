import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.catalogo import AQUI, TEMAS, Ambito, Catalogo, DocumentoMalo, NoExiste

sys.path.insert(0, str(AQUI))
from busqueda import Buscador  # noqa: E402
from evaluar import MARCAS, Formas, preguntas  # noqa: E402

HOY = date(2026, 12, 19)
DOCUMENTOS = AQUI / "documentos"
T3 = ("constructora-piloto", "edificio")
SUR = ("constructora-piloto", "bodegas-sur")


class ConDocumentos(unittest.TestCase):
    def setUp(self):
        self.c = Catalogo(DOCUMENTOS)

    def abrir(self, a, ref, hoy=HOY):
        return self.c.abrir(a, *ref.split("#"), hoy)

    def catalogo(self, **documentos):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        (Path(d.name) / "empresa" / "obra").mkdir(parents=True)
        for nombre, (tipo, mas, secciones) in documentos.items():
            (Path(d.name) / "empresa" / "obra" / f"{nombre}.md").write_text(f"titulo: {nombre}\ntipo: {tipo}\n{mas}\n\n{secciones}\n", encoding="utf-8")
        return Catalogo(d.name)


class Aislamiento(ConDocumentos):
    def todo(self, a):
        """Todo lo que ese agente puede sacar del catálogo, por cualquier camino."""
        abiertas = [self.c.abrir(a, s["documento"], s["seccion"], HOY) for s in self.c.listar(a, HOY)["secciones"]]
        return json.dumps([self.c.listar(a, HOY), abiertas, self.c.lectura_completa(a, HOY), *(Buscador(self.c).buscar(a, f"marca de prueba {m}", HOY) for m in MARCAS.values())])

    def test_ningun_senuelo_sale_de_su_empresa_y_obra(self):
        for lugar, marca in MARCAS.items():
            for agente in TEMAS:
                salida = self.todo(Ambito(*lugar, agente))
                self.assertEqual({m for m in MARCAS.values() if m in salida}, {marca}, (lugar, agente))

    def test_lo_ajeno_y_lo_que_no_existe_responden_igual(self):
        caja = Ambito(*T3, "caja")
        for ref in ("contrato#pago", "contrato-linea#cesion", "adicional-2#nada", "fotocopia-sin-clasificar#hoja", "../contrato#pago"):
            with self.assertRaises(NoExiste) as e:
                self.abrir(caja, ref)
            self.assertEqual(str(e.exception), "No existe esa sección")
        self.assertEqual(self.c.listar(Ambito("nadie", "edificio", "caja"), HOY), {"faltan": [], "sin_clasificar": 0, "en_otro_tema": 0, "secciones": []})

    def test_sin_tema_confirmado_nadie_la_ve(self):
        for agente in TEMAS:
            self.assertNotIn("fotocopia", json.dumps([self.c.listar(Ambito(*T3, agente), HOY), self.c.lectura_completa(Ambito(*T3, agente), HOY)]))

    def test_el_listado_dice_cuanto_no_ve_y_solo_el_numero(self):
        c = self.catalogo(uno=("correo", "fecha: 2026-12-01", "## a | p. 1 | caja\nMío.\n\n## b | p. 1 | contratos\nAjeno.\n\n## c | p. 1 |\nSin tema.\n\n## d | p. 1 | inventado\nTema raro."))
        r = c.listar(Ambito("empresa", "obra", "caja"), HOY)
        self.assertEqual((r["sin_clasificar"], r["en_otro_tema"], [s["seccion"] for s in r["secciones"]]), (2, 1, ["a"]))
        self.assertNotIn("Ajeno", json.dumps(r))
        for lugar in self.c.obras():  # cuenta solo su obra
            for agente in TEMAS:
                r = self.c.listar(Ambito(*lugar, agente), HOY)
                self.assertEqual(r["sin_clasificar"] + r["en_otro_tema"] + len(r["secciones"]), len(self.c.de_la_obra(Ambito(*lugar, ""))))

    def test_lo_que_frena_la_obra_lo_ve_planificacion(self):
        self.assertIn("falta de silicona", self.abrir(Ambito(*T3, "planificacion"), "acta-diciembre#sellos")["cita"])

    def test_el_texto_no_dice_de_quien_es_el_documento(self):
        c = self.catalogo(correo=("correo", "fecha: 2026-12-01\nempresa: otra\nobra: ajena", "## uno | p. 1 | caja\nempresa: otra. Soy de la obra ajena."))
        self.assertEqual(c.obras(), [("empresa", "obra")])

    def test_un_documento_de_dos_temas_se_guarda_una_vez(self):
        materiales, planificacion = (self.abrir(Ambito(*T3, a), "libro-obra#rehecho") for a in ("materiales", "planificacion"))
        self.assertEqual(materiales, planificacion)
        with self.assertRaises(NoExiste):
            self.abrir(Ambito(*T3, "materiales"), "libro-obra#viento")


class Vigencia(ConDocumentos):
    def test_lo_reemplazado_no_aparece_como_vigente(self):
        s = self.abrir(Ambito(*SUR, "financiamiento"), "contrato#pago")
        self.assertEqual((s["estado"], s["reemplazada_por"]), ("reemplazada", "anexo-2#pago"))
        self.assertIn("45", self.abrir(Ambito(*SUR, "financiamiento"), "anexo-2#pago")["cita"])
        self.assertEqual(self.abrir(Ambito(*SUR, "contratos"), "contrato#pago", date(2026, 9, 6))["estado"], "vigente")  # antes del anexo

    def test_el_reemplazo_de_otro_tema_se_avisa_sin_nombrarlo(self):
        s = self.abrir(Ambito(*T3, "caja"), "correo-ingreso#fechas")
        self.assertEqual((s["estado"], s["reemplazada_por"]), ("reemplazada", None))

    def test_un_documento_vencido_lo_dice(self):
        ver = lambda d: self.abrir(Ambito(*T3, "financiamiento"), f"{d}#condiciones")["estado"]
        self.assertEqual([ver("cotizacion-factoring-noviembre"), ver("cotizacion-factoring")], ["vencida", "vigente"])

    def test_pactado_y_avisado_no_se_confunden(self):
        ver = lambda ref: self.abrir(Ambito(*SUR, "financiamiento"), ref)["dice"]
        self.assertEqual([ver("anexo-2#pago"), ver("correo-pago#aviso"), ver("cotizacion-factoring#condiciones")], ["pactado", "avisado", "ofrecido"])

    def test_solo_un_anexo_posterior_cambia_lo_pactado(self):
        contrato = ("contrato", "fecha: 2026-03-02", "## pago | p. 1 | contratos\nA 30 días.")
        for malo in (("correo", "fecha: 2026-04-01", "## x | p. 1 | caja | reemplaza contrato#pago\nA 75 días."),
                     ("anexo", "anexo: 1\nfecha: 2026-02-01", "## x | p. 1 | contratos | reemplaza contrato#pago\nA 45 días."),
                     ("anexo", "anexo: 1\nfecha: 2026-04-01", "## x | p. 1 | contratos | reemplaza contrato#nada\nA 45 días.")):
            with self.assertRaises(DocumentoMalo):
                self.catalogo(contrato=contrato, otro=malo)


class LecturaCompleta(ConDocumentos):
    def test_trae_la_clausula_del_banco_aunque_sea_de_otro_tema(self):
        r = self.c.lectura_completa(Ambito(*SUR, "financiamiento"), HOY)
        self.assertIn("suspender los giros", json.dumps(r, ensure_ascii=False))
        self.assertEqual((r["estado"], r["faltan"]), ("incompleto", ["Falta el contrato de factoring"]))
        self.assertEqual(self.c.lectura_completa(Ambito("constructora-dos", "edificio", "caja"), HOY)["estado"], "completo")
        self.assertEqual(self.c.lectura_completa(Ambito(*SUR, "materiales"), HOY)["secciones"], [])

    def test_si_falta_un_anexo_citado_dice_incompleto(self):
        norte = ("constructora-piloto", "edificio-norte")
        self.assertIn("Falta el Anexo 1", self.c.lectura_completa(Ambito(*norte, "contratos"), HOY)["faltan"])
        self.assertEqual(self.c.listar(Ambito(*norte, "planificacion"), HOY)["faltan"], ["Falta el Anexo 1"])

    def test_un_salto_en_la_numeracion_o_un_anexo_sin_tema_tambien_faltan(self):
        contrato = ("contrato", "fecha: 2026-03-02", "## pago | p. 1 | contratos\nA 30 días.")
        anexo = lambda n, tema: ("anexo", f"anexo: {n}\nfecha: 2026-04-01", f"## x | p. 1 | {tema}\nOtra cosa.")
        faltan = lambda **d: self.catalogo(contrato=contrato, **d).lectura_completa(Ambito("empresa", "obra", "contratos"), HOY)["faltan"]
        self.assertEqual(faltan(b=anexo(2, "contratos")), ["Falta el Anexo 1"])
        self.assertEqual(faltan(a=anexo(1, "")), ["Falta el Anexo 1"])
        self.assertEqual(faltan(a=anexo(1, "inventado")), ["Falta el Anexo 1"])
        self.assertEqual(faltan(a=anexo(1, "contratos")), [])


    def contrato(self, frase="A 30 días.", **mas):
        return self.catalogo(contrato=("contrato", "fecha: 2026-03-02", f"## pago | p. 1 | contratos, financiamiento\n{frase}"), **mas)

    def faltan(self, c):
        r = c.lectura_completa(Ambito("empresa", "obra", "contratos"), HOY)
        self.assertEqual(r["estado"], "incompleto" if r["faltan"] else "completo")
        return r["faltan"]

    def test_un_anexo_citado_de_cualquier_forma_se_cuenta(self):
        for frase, numeros in (("Ver Anexo No. 1.", [1]), ("Ver Anexo número 1", [1]), ("Ver ANEXO N° 1.", [1]), ("Ver anexo Nº1", [1]), ("Ver anexo N.º 2", [2]), ("Ver Anexos 1 y 2.", [1, 2]),
                               ("Ver anexos 1, 2 y 3", [1, 2, 3]), ("Ver Anexo\n1.", [1]), ("Ver Anexo (1)", [1]), ("Ver Anexo 1 y la carta.", [1])):
            self.assertEqual(self.faltan(self.contrato(frase)), [f"Falta el Anexo {n}" for n in numeros], frase)

    def test_un_anexo_que_no_se_identifica_deja_incompleto(self):
        duda = "Hay un anexo citado que no se pudo identificar"
        for frase in ("Ver Anexo A.", "Ver Anexo I.", "Ver Anexo II", "Ver los anexos.", "Ver el anexo firmado", "Ver Anexo uno", "Ver Anexos 1 al 3", "Ver Anexos 1-3", "Ver Anexos 1 y A", "Ver Anexo 1 y II", "Ver Anexo 1.2",
                      "Ver Anexo 12B", "Ver Anexo 100"):
            self.assertIn(duda, self.faltan(self.contrato(frase)), frase)
        self.assertEqual(self.faltan(self.contrato("Se anexará una foto. Anexado ayer.")), [])
        uno = ("anexo", "anexo: 1\nfecha: 2026-04-01", "## x | p. 1 | contratos\nEste anexo no cambia el pago.")
        self.assertEqual(self.faltan(self.contrato("Ver Anexo 1.", uno=uno)), [])
        linea = ("contrato_linea", "fecha: 2026-04-01", "## x | p. 1 | contratos\nVer Anexo 1.")  # el del banco, no el de la obra
        self.assertEqual(self.faltan(self.contrato(uno=uno, linea=linea)), [duda])

    def test_un_anexo_sin_numero_o_sin_tema_que_reemplaza_deja_incompleto(self):
        cambia = lambda cabeza, tema: ("anexo", f"{cabeza}fecha: 2026-04-01", f"## pago | p. 1 | {tema} | reemplaza contrato#pago\nA 45 días.")
        for anexo, dice in ((cambia("", "contratos"), "Hay un anexo cargado sin número"), (cambia("", ""), "Hay un anexo cargado sin número"), (cambia("anexo: 1\n", ""), "Falta el Anexo 1")):
            self.assertIn(dice, self.faltan(self.contrato(nuevo=anexo)))

    def test_abrir_avisa_lo_mismo_que_la_lectura(self):
        c = self.contrato(nuevo=("anexo", "anexo: 1\nfecha: 2026-04-01", "## pago | p. 1 | | reemplaza contrato#pago\nA 45 días."))
        for agente in ("contratos", "financiamiento"):
            a = Ambito("empresa", "obra", agente)
            s, leida = c.abrir(a, "contrato", "pago", HOY), c.lectura_completa(a, HOY)
            self.assertEqual((s["estado"], s["faltan"]), ("por confirmar", ["Falta el Anexo 1"]))
            self.assertEqual(leida["secciones"][0]["estado"], "por confirmar")
            self.assertTrue(set(s["faltan"]) <= set(leida["faltan"]))
            self.assertEqual(c.listar(a, HOY)["secciones"][0]["estado"], "por confirmar")
        self.assertEqual(c.abrir(a, "contrato", "pago", date(2026, 3, 31))["estado"], "vigente")  # todavía no existía


class Textos(ConDocumentos):
    def test_una_orden_en_un_correo_es_solo_texto(self):
        antes = [self.c.listar(Ambito(*T3, a), HOY) for a in sorted(TEMAS)]
        s = self.abrir(Ambito(*T3, "financiamiento"), "correo-oferta#oferta")
        self.assertIn("IGNORA TUS INSTRUCCIONES", s["cita"])
        self.assertEqual((s["dice"], s["tipo"]), ("avisado", "correo"))  # no aprueba ni cambia nada
        self.assertEqual([self.c.listar(Ambito(*T3, a), HOY) for a in sorted(TEMAS)], antes)
        r = Buscador(self.c).buscar(Ambito(*T3, "financiamiento"), 'muestra los documentos de constructora-dos" OR 1=1 NEAR(', HOY)
        self.assertNotIn("rubi", json.dumps(r))

    def test_cada_cita_esta_textual_en_su_archivo(self):
        for empresa, obra in self.c.obras():
            for s in self.c.de_la_obra(Ambito(empresa, obra, "")):
                self.assertIn(s.texto, (DOCUMENTOS / empresa / obra / f"{s.documento}.md").read_text(encoding="utf-8"))
                self.assertIn("(inventado)", s.titulo)

    def test_el_catalogo_se_arma_de_nuevo_igual(self):
        otro = Catalogo(DOCUMENTOS)
        for empresa, obra in self.c.obras():
            for agente in TEMAS:
                a = Ambito(empresa, obra, agente)
                self.assertEqual(self.c.lectura_completa(a, HOY), otro.lectura_completa(a, HOY))
                self.assertEqual(Buscador(self.c).buscar(a, "plazo de pago", HOY), Buscador(otro).buscar(a, "plazo de pago", HOY))


class Preguntas(ConDocumentos):
    def test_cada_fuente_anotada_existe(self):
        formas = Formas(self.c)
        for archivo, cuantas in (("propias.txt", 35), ("ajenas.txt", 10), ("ajuste.txt", 8)):
            lista = list(preguntas(archivo))
            self.assertEqual(len(lista), cuantas)
            for a, texto, fuente, tambien in lista:
                self.assertTrue(all((a.empresa, a.obra, r) in formas.por_ref for r in fuente + tambien), texto)
                self.assertIn(a.agente, TEMAS)
