"""Las reglas que entienden «Describe tu obra», sin navegador. Necesita Node."""
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MODULO = RAIZ / "pantalla/obra3d-pedido.js"
PALABRAS = "un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte".split()
LARGO = 160
SIN_PLAZO = "Sin plazo de pago, uso 75 días."


def tipo(nombre, n=6):
    return f"No tengo un modelo de {nombre}. Te muestro un edificio de {n} pisos; la plata y los plazos son de un edificio."


def civil(nombre):
    return f"No simulo {nombre}. El problema del pago tardío lo puedes ver en un edificio de 10 pisos."


def cerca(que):
    return f"Te muestro {que}, lo más parecido que tengo calculado."


NO_HAY = "No tengo un modelo de eso. Te muestro un edificio de 10 pisos. Prueba con «edificio de 10 pisos, me pagan a 90 días» o «24 casas a 60 días»."
CORTO = "Con ese pago no alcanzo a mostrarte el atraso; te muestro 60."
FRASES = [  # frase, obra, plazo, todo lo que avisa
    ("edificio de 10 pisos, me pagan a 90 días", "edificio-10", 90, ""),
    ("EDIFICIO DE 10 PISOS ME PAGAN A 90 DIAS", "edificio-10", 90, ""),
    ("edificio de nueve pisos, me pagan a tres meses", "edificio-10", 90, cerca("10 pisos")),
    ("simula un edificio de 10 pisos si me pagan a 90 días", "edificio-10", 90, ""),  # así llegan desde Alba
    ("¿Me muestras cómo quedaría un edificio de departamentos de 12 pisos?", "edificio-12", 75, SIN_PLAZO),
    ("¿Y si son dieciocho casas a 60 días?", "casas-18", 60, ""),
    ("me pagan a 90 días un edificio de 8 pisos", "edificio-8", 90, ""),
    ("edificio de 10, 60 días", "edificio-10", 60, ""),
    ("edificio de 14 pisos, 60 dias", "edificio-12", 60, "Te muestro 12 pisos, lo más parecido que tengo calculado."),
    ("torre de veinte pisos a 60 días", "edificio-20", 60, ""),
    ("20 pisos y 2 subterráneos", "edificio-20", 75, SIN_PLAZO),
    ("2 subterráneos y 20 pisos", "edificio-20", 75, SIN_PLAZO),
    ("cerca de 10 pisos a 60 días", "edificio-10", 60, ""),
    ("edificio de 12 plantas a 90 días", "edificio-12", 90, ""),
    ("120 departamentos", "edificio-10", 75, f"No dijiste cuántos pisos: te muestro 10. {SIN_PLAZO}"),
    ("oficinas a 90 días", "edificio-10", 90, "No dijiste cuántos pisos: te muestro 10."),
    ("edificio con 120 departamentos y 20 pisos, a 75 días", "edificio-20", 75, ""),
    ("dos torres de doce pisos a setenta y cinco días", "edificio-12", 75, "Te muestro un solo edificio."),
    ("condominio de 5 torres de 4 pisos, a 60 días", "edificio-4", 60, "Te muestro un solo edificio."),
    ("edificio de 30 pisos a 90 días", "edificio-24", 90, cerca("24 pisos")),
    ("edificio de 1.000 pisos a 90 días", "edificio-24", 90, cerca("24 pisos")),
    ("edificio de 1 piso a 60 días", "edificio-4", 60, cerca("4 pisos")),
    ("vivienda social de 4 pisos a 60 días", "edificio-4", 60, ""),
    ("veinticuatro casas", "casas", 75, SIN_PLAZO),
    ("conjunto de 20 casas de 2 pisos, pagan a dos meses", "casas-18", 60, cerca("18 casas")),
    ("condominio de treinta y seis viviendas a 60 dias", "casas-36", 60, ""),
    ("una casa a 60 días", "casas-6", 60, cerca("6 casas")),
    ("villa", "casas", 75, f"No dijiste cuántas casas: te muestro 24. {SIN_PLAZO}"),
    ("loteo de 100 casas a 90 días", "casas-60", 90, cerca("60 casas")),
    ("diez cabañas a 60 días", "casas-12", 60, cerca("12 casas")),
    ("viviendas sociales a 60 días", "casas", 60, "No dijiste cuántas casas: te muestro 24."),
    ("casas de 120 metros cuadrados a 60 días", "casas", 60, "No dijiste cuántas casas: te muestro 24."),
    ("edificio de 4 pisos y 20 casas, a 60 días", "edificio-4", 60, "Te muestro solo el edificio."),
    ("un hospital", "hospital", 75, SIN_PLAZO),
    ("hospital de 5 pisos a 60 días", "hospital", 60, "Te muestro uno de 3 pisos, lo más parecido que tengo calculado."),
    ("una clínica de ocho pisos a 60 días", "hospital", 60, "Te muestro uno de 3 pisos, lo más parecido que tengo calculado."),
    ("edificio para un hotel de 20 pisos, a 90 días", "edificio-20", 90, tipo("hotel", 20)),
    ("colegio a 90 días", "colegio", 90, ""),
    ("una escuela de dos pisos a 60 días", "colegio", 60, ""),
    ("un jardín infantil a 60 días", "colegio", 60, "No tengo un modelo de jardín infantil. Te muestro un colegio particular."),
    ("edificio para un hospital a 60 días", "hospital", 60, ""),
    ("un consultorio a 60 días", "hospital", 60, "No tengo un modelo de consultorio. Te muestro un hospital privado."),
    ("un mall a 90 días", "seis-pisos", 90, tipo("mall")),
    ("un puente de 200 metros a 90 días", "puente", 90, "Te muestro uno de 80 metros, lo más parecido que tengo calculado."),
    ("Simula un puente, me pagan a 90 días", "puente", 90, ""),
    ("puente de 80 m a 60 días", "puente", 60, ""),
    ("un puente", "puente", 75, SIN_PLAZO),
    ("una pasarela a 60 días", "puente", 60, "No tengo un modelo de pasarela. Te muestro un puente de acceso a un loteo."),
    ("edificio de 8 pisos frente a un puente, a 60 días", "edificio-8", 60, ""),
    ("una represa a 60 días", "edificio-10", 60, civil("represas")),
    ("túnel a 60 días", "edificio-10", 60, civil("túneles")),
    ("un camino rural a 60 días", "edificio-10", 60, civil("caminos")),
    ("galpón industrial a 60 días", "galpon", 60, ""),
    ("galpón de 2.400 m² a 90 días", "galpon", 90, ""),
    ("galpón de 5.000 metros cuadrados a 90 días", "galpon", 90, "Te muestro uno de 2.400 m², lo más parecido que tengo calculado."),
    ("una bodega a 75 días", "galpon", 75, "No tengo un modelo de bodega. Te muestro un galpón industrial."),
    ("planta de tratamiento a 60 días", "edificio-10", 60, civil("plantas")),
    ("edificio de 8 pisos frente a un colegio, a 70 días", "edificio-8", 75, "Te muestro pago a 75 días, lo más parecido a 70."),
    ("obra de 14 meses, edificio de 6 pisos, pagan a 60 días", "seis-pisos", 60, ""),
    ("edificio de seis pisos que dura 14 meses", "seis-pisos", 75, SIN_PLAZO),
    ("edificio de 12 pisos, me pagan a dos meses y medio", "edificio-12", 75, ""),
    ("edificio de 10 pisos a 120 días", "edificio-10", 90, "Te muestro pago a 90 días, lo más parecido a 120."),
    ("edificio de 10 pisos, pago a 30 días", "edificio-10", 60, CORTO),
    ("edificio de 10 pisos a 45 días", "edificio-10", 60, CORTO),
    ("edificio de 10 pisos a 46 días", "edificio-10", 60, "Te muestro pago a 60 días, lo más parecido a 46."),
    ("Simula un puente, pago a 90", "puente", 90, ""),
    ("edificio de 10 pisos, pago a 90", "edificio-10", 90, ""),
    ("edificio de 8 pisos al contado", "edificio-8", 60, CORTO),
    *((x, "edificio-10", 75, NO_HAY) for x in ("hola", "", "   ", "constructor", "<b>hola</b>", "¿?", "x" * 500)),
    ("me pagan a 90 días", "edificio-10", 90, NO_HAY),
    ("una mansión, 60 días", "casas", 60, "No dijiste cuántas casas: te muestro 24."),
]


@unittest.skipUnless(shutil.which("node"), "Falta Node")
class Pedido(unittest.TestCase):
    def entender(self, frases):
        with tempfile.TemporaryDirectory() as carpeta:
            modulo = Path(carpeta) / "pedido.mjs"
            shutil.copy(MODULO, modulo)
            guion = f"import {{entender, GRILLA, DE_GRILLA, OTRAS, REGLA, USO, NOMBRES, OBRA_DE, EJEMPLOS}} from {json.dumps(modulo.as_uri())}; const f = JSON.parse(process.argv[1]); console.log(JSON.stringify({{r: f.map(entender), GRILLA, DE_GRILLA, OTRAS, tablas: [REGLA, USO, NOMBRES, OBRA_DE, EJEMPLOS]}}))"
            return json.loads(subprocess.run(["node", "--input-type=module", "-e", guion, "--", json.dumps(frases)], capture_output=True, text=True, check=True).stdout)

    def test_toda_frase_abre_una_obra_y_dice_que_aproximo(self):
        for (frase, obra, dias, avisa), r in zip(FRASES, self.entender([x[0] for x in FRASES])["r"]):
            with self.subTest(frase=frase[:80]):
                self.assertEqual((r["proyecto"], r["dias"], " ".join(r["avisos"])), (obra, str(dias), avisa))

    def test_abre_el_ejemplo_propio_solo_si_lo_piden(self):
        """Las mismas frases que se prueban en Alba: backend/asistente/tests/test_simular.py."""
        frases = json.loads((RAIZ / "pruebas/frases-obras.json").read_text(encoding="utf-8"))
        for x, r in zip(frases, self.entender([x["frase"] for x in frases])["r"], strict=True):
            with self.subTest(frase=x["frase"]):
                avisa = " ".join(r["avisos"])
                self.assertEqual(r["proyecto"], x["obra"] or "edificio-10")
                self.assertEqual(("No simulo es" in avisa and "Te muestro un ejemplo inventado: un " in avisa, NO_HAY in avisa), (x["que"] == "ese", x["que"] == "nada"))
                self.assertEqual("Es lo más parecido que tengo." in avisa, x.get("clase", False))
                self.assertEqual("Es un ejemplo inventado: un " in avisa, x.get("libre", False))
                self.assertEqual(f"Dejé fuera {x.get('fuera')}." in avisa, "fuera" in x)

    def test_una_frase_larga_no_congela_la_pagina(self):
        """Las mismas repeticiones que se prueban en Alba. Cada frase, en menos de 0,2 segundos."""
        frases = json.loads((RAIZ / "pruebas/frases-largas.json").read_text(encoding="utf-8"))
        frases = [inicio + (parte * 80)[:LARGO - len(inicio) - len(fin)] + fin for parte in frases for inicio in ("", "simula ") for fin in ("", " xx un puente")]
        with tempfile.TemporaryDirectory() as carpeta:
            modulo = Path(carpeta) / "pedido.mjs"
            shutil.copy(MODULO, modulo)
            guion = f"import {{entender}} from {json.dumps(modulo.as_uri())}; entender('un puente'); const lentas = []; for (const f of JSON.parse(process.argv[1])) {{ const i = performance.now(); entender(f); if (performance.now() - i > 200) lentas.push(f); }} console.log(JSON.stringify(lentas))"
            r = subprocess.run(["node", "--input-type=module", "-e", guion, "--", json.dumps(frases)], capture_output=True, text=True, check=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), [])

    def test_alba_y_el_3d_usan_la_misma_regla(self):
        spec = importlib.util.spec_from_file_location("propias", RAIZ / "backend/asistente/app/propias.py")
        propias = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(propias)
        self.assertEqual(self.entender([])["tablas"], [propias.REGLA, propias.USO, propias.NOMBRES, propias.OBRA_DE, propias.EJEMPLOS])

    def test_numeros_en_palabras_hasta_veinte(self):
        for frase in ("edificio de {} pisos a 60 días", "{} casas a 60 días"):
            palabras, cifras = (self.entender([frase.format(n) for n in v])["r"] for v in (PALABRAS, range(1, 21)))
            self.assertEqual(palabras, cifras)
            self.assertGreater(len({x["proyecto"] for x in cifras}), 2)

    def test_cada_obra_de_la_grilla_tiene_su_archivo(self):
        g = self.entender([])
        for tipo in g["GRILLA"].values():
            for n, clave in tipo["obras"].items():
                for dias in ("60", "75", "90"):
                    if clave in g["DE_GRILLA"]:
                        d = json.loads((RAIZ / f"pantalla/obra3d-datos-grilla-{clave}.json").read_text(encoding="utf-8"))[dias]
                        self.assertEqual(d["obra"], g["DE_GRILLA"][clave])
                    else:
                        resto = ("" if dias == "75" else f"-{dias}") if clave == "t3" else f"-{clave}-{dias}"
                        d = json.loads((RAIZ / f"pantalla/obra3d-datos{resto}.json").read_text(encoding="utf-8"))
                    self.assertEqual((d["pago"]["avisado_dias"], max(t["pisos"][1] for t in d["tareas"])), (int(dias), int(n)))


    def test_las_obras_con_partidas_propias_dicen_el_mismo_nombre_y_tamano_que_sus_datos(self):
        otras = self.entender([])["OTRAS"]
        for clave, x in otras.items():
            d = json.loads((RAIZ / f"pantalla/obra3d-datos-grilla-{clave}.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(d), ["60", "75", "90"])
            for y in d.values():
                self.assertEqual((y["obra"], y["tipo"], x["tamano"] in dict(y["ficha"]["datos"])["Tamaño"]), (x["nombre"], clave, True))


if __name__ == "__main__":
    unittest.main()
