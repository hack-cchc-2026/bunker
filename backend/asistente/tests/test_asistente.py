import json
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

from app import dominio, entender
from app.conversar import Asistente
from app.memoria import Memoria
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import pesos

INFORME = json.loads((Path(__file__).resolve().parents[3] / "datos/macro-cchc.json").read_text(encoding="utf-8"))
TPM = json.loads((Path(__file__).resolve().parents[3] / "datos/tpm.json").read_text(encoding="utf-8"))
TPM_VENTAS = json.loads((Path(__file__).resolve().parents[3] / "datos/tpm-ventas.json").read_text(encoding="utf-8"))


def aviso(clave="caja/falta", severidad="critica", para="Gerente de finanzas", subio=False, **mas):
    return {"obra_id": "edificio", "clave": clave, "severidad": severidad, "para": para, "titulo": "Faltará caja", "texto": "Acordar un calendario de pago",
            "motivo": "Es crítico", "respaldo": "Calza con un correo", "estado": "por_decidir", "escalado_a": "Gerente general" if subio else None,
            "decidir_antes_de": None, "datos_al": "2026-12-19T09:00:00-03:00", "huella": "a" * 64, **mas}


def comparacion(dias=75, tasa=0.8):
    caja = {"id": "caja_propia", "nombre": "Poner caja propia", "costo_clp": 0, "caja_minima_clp": -314_900_000, "alcanza": False}
    linea = {"id": "linea", "nombre": "Usar la línea del banco", "costo_clp": 9_000_000, "alcanza": False, "por_que_no": "Se necesitan $319.428.110 y el cupo es de $200.000.000"}
    mixta = {"id": "mixta", "nombre": "Combinar la línea del banco y factoring", "costo_clp": round(50_000_000 + 1_000_000 * tasa), "facturas": 3, "alcanza": True}
    alcanza = dias <= 56
    return {"obra_id": "edificio", "dias_avisados": dias, "dias_pactados": 30, "equilibrio_dias": 56, "horizonte_meses": 6, "tasa_linea_pct": tasa, "con_responsabilidad": True,
            "opciones": [{**caja, "caja_minima_clp": 1, "alcanza": True}] if alcanza else [caja, linea, mixta], "recomendada": "caja_propia" if alcanza else "mixta"}


class Vecinos:
    def __init__(self, *avisos):
        self.lista, self.decisiones, self.pedidos, self.caido = list(avisos), [], [], False
        self.vigente = {"dias_avisados": 75, "fecha_aviso": "2026-12-18", "actualizado": None}

    def plazo(self, obra):
        if self.vigente is FallaVecino:
            raise FallaVecino("el plazo de pago", "no respondió")
        return self.vigente

    def avisos(self):
        if self.caido:
            raise FallaVecino("la bandeja de avisos", "no respondió")
        return self.lista

    def semaforo(self):
        return [{"obra_id": "edificio", "nombre": "Edificio T3", "color": "rojo", "razon": "1 aviso crítico por decidir"},
                {"obra_id": "mall", "nombre": "Mall Poniente", "color": "verde", "razon": "Se revisó completa"}] if self.lista else []

    def financiamiento(self, obra, cambios):
        if self.caido:
            raise FallaVecino("el cálculo de la caja", "no respondió")
        self.pedidos.append(dict(cambios))
        return comparacion(cambios.get("dias_avisados", 75), cambios.get("tasa_linea_pct", 0.8))

    def tpm(self):
        return TPM

    def tpm_ventas(self):
        return TPM_VENTAS

    def decidir(self, p):
        self.decisiones.append(p)


class Conversar(unittest.TestCase):
    def setUp(self):
        self.m, self.v = Memoria(), Vecinos(aviso())

    def alba(self):
        return Asistente(self.m, "e", self.v, INFORME)  # una nueva por mensaje, como en el servicio

    def decir(self, texto):
        return self.alba().responder(texto)["texto"]

    def test_habla_primero_una_sola_vez(self):
        self.alba().ponerse_al_dia()
        self.alba().ponerse_al_dia()
        ms = self.m.mensajes("e")
        self.assertEqual([m["de"] for m in ms], ["asistente"])
        for x in ("56 días", "75", "$314,9 millones", "¿Vemos las salidas?"):
            self.assertIn(x, ms[0]["texto"])
        self.assertIn("mixta", [o["id"] for o in self.alba().responder("sí")["tarjeta"]["datos"]["opciones"]])

    def test_financiamiento_se_recupera_sin_repetir_ni_interrumpir(self):
        falla = FallaVecino("financiamiento", "no disponible")
        self.v.financiamiento = Mock(side_effect=[falla, falla, comparacion()])
        for hora in (0, 4, 31, 32, 62, 99):
            with patch("app.conversar.time.time", return_value=hora):
                self.alba().ponerse_al_dia()
        self.assertEqual(self.v.financiamiento.call_count, 3)
        aviso_inicial, calculo = self.m.mensajes("e")
        self.assertIn("Falta verificar", aviso_inicial["texto"])
        self.assertIn("Ya pude comparar", calculo["texto"])
        self.assertEqual(calculo["tarjeta"]["datos"]["recomendada"], "mixta")
        self.assertFalse(self.v.decisiones)

    def test_reintento_no_desplaza_confirmacion_pendiente(self):
        self.v.financiamiento = Mock(side_effect=[FallaVecino("financiamiento", "caído"), comparacion()])
        with patch("app.conversar.time.time", return_value=1):
            self.alba().ponerse_al_dia()
        estado = self.m.estado("e")
        estado["pendiente"] = {"mensaje": 1, "decision": "aprobado"}
        self.m.guardar("e", estado)
        self.alba().ponerse_al_dia()
        self.assertEqual(self.v.financiamiento.call_count, 1)
        self.assertEqual(self.m.estado("e")["pendiente"], estado["pendiente"])
        self.assertEqual(len(self.m.mensajes("e")), 1)
        self.assertFalse(self.v.decisiones)

    def test_no_recupera_una_alerta_que_ya_se_cerro(self):
        self.v.financiamiento = Mock(side_effect=FallaVecino("financiamiento", "caído"))
        with patch("app.conversar.time.time", return_value=1):
            self.alba().ponerse_al_dia()
        self.v.lista = []
        self.alba().ponerse_al_dia()
        self.assertFalse(self.m.estado("e")["finanzas_pendientes"])
        self.assertEqual(self.v.financiamiento.call_count, 1)

    def test_agrupa_dos_obras_sin_decidir_ni_repetir(self):
        self.v.lista = [aviso(subio=True)]
        self.decir("¿cómo van mis obras?")
        self.decir("apruébalo")
        self.assertTrue(self.m.estado("e")["pendiente"])
        self.v.lista.append(aviso("contratos/multa", obra_id="mall", titulo="Multa"))
        self.alba().ponerse_al_dia()
        m = self.m.mensajes("e")[-1]
        self.assertIn("sin efecto", m["texto"])
        self.assertIsNone(self.m.estado("e")["pendiente"])
        self.assertEqual([a["obra_id"] for a in m["tarjeta"]["novedades"]], ["edificio", "mall"])
        self.alba().ponerse_al_dia()
        self.assertEqual(m, self.m.mensajes("e")[-1])
        self.decir("sí")
        self.assertFalse(self.v.decisiones)

    def test_sin_novedad_no_recalcula_y_con_novedad_avisa_igual(self):
        self.alba().ponerse_al_dia()
        self.v.lista.append(aviso("meta/caja", estado="informado"))  # crítico, pero nadie lo decide: no es novedad
        self.v.pedidos.clear()
        self.alba().ponerse_al_dia()
        self.assertEqual((len(self.m.mensajes("e")), self.v.pedidos), (1, []))
        self.v.lista[0] = aviso(huella="b" * 64)  # llegó otro plazo: el aviso cambió
        self.alba().ponerse_al_dia()
        ms = self.m.mensajes("e")
        self.assertEqual((len(ms), self.v.pedidos), (2, [{}]))
        self.assertIn("$314,9 millones", ms[-1]["texto"])

    def test_dice_solo_lo_que_le_toca_al_gerente(self):
        otro = aviso("materiales/x", "critica")  # le toca a otro cargo
        for avisos, dice in (([aviso()], None), ([aviso(), otro], None), ([aviso(subio=True), otro], None),
                             ([aviso(subio=True), aviso("financiamiento/pago/salida", "media", "Gerente general"), otro], "Te tocan 2 decisiones: 1 crítica y 1 más."),
                             ([aviso(subio=True), aviso("materiales/x", subio=True)], "Te tocan 2 decisiones, todas críticas.")):
            self.m, self.v = Memoria(), Vecinos(*avisos)
            self.alba().ponerse_al_dia()
            texto = self.m.mensajes("e")[0]["texto"]
            self.assertIn(dice or "¿Vemos", texto)
            self.assertEqual("Te toca" in texto, dice is not None)
            self.assertNotIn("sin decidir", texto)

    def test_otro_plazo_dice_cuanto_faltaria_en_tres_frases(self):
        r = self.decir("¿Y si me pagan a 90 días?")
        for x in ("Con el pago a 90 días", "en el peor mes faltarían $314,9 millones", "supuestas", "devolver el adelanto"):
            self.assertIn(x, r)
        self.assertLessEqual(r.count(". "), 2)
        self.assertNotIn("faltarían", self.decir("¿Factoring con el banco al 2 %?"))

    def test_si_el_pago_llega_entero_el_segundo_mes_ofrece_probarlo(self):
        for frase in ("¿Y si el pago llega entero el segundo mes?", "¿Qué pasa si cada pago cae entero en el segundo mes?", "¿Y si me pagan todo el segundo mes?", "¿Y si el pago del Edificio T3 llega entero el segundo mes?", "¿y si el segundo mes me pagan todo junto?"):
            r = self.decir(frase)
            self.assertIn("La cuenta es por mes", r, frase)
            self.assertIn("¿Lo probamos con 90 días?", r, frase)
            self.v.pedidos.clear()
            self.assertIn("Con el pago a 90 días", self.decir("sí"), frase)
            self.assertIn({"dias_avisados": 90}, self.v.pedidos)
        self.assertIn("ya los toma enteros", dominio.pago_entero(comparacion(90), "Edificio T3")[0])

    def test_parte_por_la_respuesta_con_cualquier_recomendacion(self):
        f = comparacion()
        f["opciones"][1]["alcanza"] = True
        f["opciones"].append({"id": "factoring", "nombre": "Hacer factoring", "costo_clp": 8_000_000, "facturas": 1, "alcanza": True})
        for id, dice in (("linea", "Ni caja propia ni factoring: usa la línea del banco."), ("factoring", "La caja propia no alcanza: haz factoring, cediendo un estado de pago."), (None, "No alcanza ninguna de las salidas que comparé")):
            texto = dominio.financiamiento({**f, "recomendada": id})[0]
            self.assertTrue(texto.startswith(dice), texto)
            self.assertEqual("devolver el adelanto" in texto, id == "factoring")

    def test_no_aprueba_si_llego_otro_plazo_sin_calcular(self):
        nuevo = {"dias_avisados": 120, "fecha_aviso": "2026-12-19", "actualizado": "2026-12-19T10:00:00-03:00"}
        salida = aviso("financiamiento/pago/salida", "media", "Gerente general", titulo="¿Factoring o caja propia? Tu caja aguanta hasta 56 días y avisan 75")
        dice = "Llegó otro plazo (120 días) y todavía no lo he calculado. No apruebo con el anterior."
        for a in (aviso(subio=True), salida, aviso("meta/caja", subio=True)):
            for pasos in (("¿cómo van mis obras?", "apruébalo"), ("¿cómo van mis obras?", None, "apruébalo", "sí")):  # ya había llegado, o llega entre medio
                with self.subTest(clave=a["clave"], pasos=len(pasos)):
                    self.m, self.v = Memoria(), Vecinos(a)
                    for x in pasos[:-1]:
                        x and self.decir(x)
                    self.v.vigente = nuevo
                    self.assertEqual(self.decir(pasos[-1]), dice)
                    self.decir("sí")
                    self.assertEqual(self.v.decisiones, [])
        for a, vigente in (({**salida, "titulo": salida["titulo"].replace("75", "120")}, nuevo), ({**aviso(subio=True), "datos_al": nuevo["actualizado"]}, nuevo),
                           (salida, {**nuevo, "dias_avisados": 75}), (aviso("materiales/x", subio=True), FallaVecino)):  # ya se calculó, repiten el mismo plazo, o no depende del pago
            self.m, self.v = Memoria(), Vecinos(a)
            self.v.vigente = vigente
            for x in ("¿cómo van mis obras?", "apruébalo", "sí"):
                r = self.decir(x)
            self.assertIn("Quedó aprobado", r)
            self.assertEqual(len(self.v.decisiones), 1)

    def test_si_no_puede_comprobar_el_plazo_no_aprueba(self):
        self.v = Vecinos(aviso(subio=True))
        self.decir("¿cómo van mis obras?")
        self.decir("apruébalo")
        self.v.vigente = FallaVecino
        self.assertIn("No pude comprobar a cuántos días", self.decir("sí"))
        self.assertIn("No pude comprobar a cuántos días", self.decir("apruébalo"))
        self.assertEqual(self.v.decisiones, [])

    def test_avisa_si_queda_debiendo(self):
        f = {**comparacion(), "opciones": [{**o, "deuda_final_clp": 48_300_000} for o in comparacion()["opciones"]]}
        self.assertIn("devolver el adelanto; además, al cerrar esos 6 meses todavía le deberías $48,3 millones al banco", dominio.financiamiento(f)[0])

    def test_vuelve_a_hablar_si_sube_al_gerente(self):
        self.alba().ponerse_al_dia()
        self.v.lista = [aviso(subio=True)]
        self.alba().ponerse_al_dia()
        self.assertEqual(len(self.m.mensajes("e")), 2)

    def test_sin_nada_grave_no_molesta(self):
        self.v.lista = [aviso(severidad="media")]
        self.alba().ponerse_al_dia()
        self.assertEqual(self.m.mensajes("e"), [])

    def test_si_no_puede_revisar_lo_dice(self):
        self.v.caido = True
        self.alba().ponerse_al_dia()
        self.alba().ponerse_al_dia()
        self.assertEqual(len(self.m.mensajes("e")), 1)
        self.assertIn("No significa que esté todo bien", self.m.mensajes("e")[0]["texto"])
        r = self.decir("¿hago factoring?")
        self.assertIn("No pude revisarlo", r)
        self.assertNotIn("$", r)

    def test_factoring_y_otro_supuesto(self):
        r = self.decir("No me pagan, ¿hago factoring o pongo caja propia?")
        self.assertTrue(r.startswith("En Edificio T3, ni caja propia ni solo factoring: combina la línea del banco y factoring, cediendo 3 estados de pago."), r)
        for x in ("De lo que comparé", "$50,8 millones", "calendario de pago", "supuestas", "devolver el adelanto"):
            self.assertIn(x, r)
        self.assertNotIn("56", r)  # los días ya están en la barra
        self.assertNotIn("cupo", r)
        r = self.decir("¿Y si el banco me cobra 2 %?")
        for x in ("Antes costaba $50,8 millones", "supuestas", "devolver el adelanto"):
            self.assertIn(x, r)
        self.assertIn({"tasa_linea_pct": 2.0}, self.v.pedidos)
        self.assertIn("devolver el adelanto", self.decir("¿y si me pagan a noventa días?"))
        self.assertIn({"tasa_linea_pct": 2.0, "dias_avisados": 90}, self.v.pedidos)  # se suma a lo anterior
        self.v.pedidos.clear()
        self.decir("¿Me conviene hacer factoring?")
        self.assertEqual(self.v.pedidos, [{}])  # pregunta nueva: vuelve a los datos
        self.assertIn("tu caja aguanta", self.decir("¿Y si me pagan a 50 días?"))

    def test_decidir_pide_un_si_aparte(self):
        self.v.lista = [aviso(subio=True)]
        self.decir("¿cómo van mis obras?")
        self.assertIn("¿confirmas?", self.decir("apruébalo"))
        self.assertEqual(self.v.decisiones, [])
        self.assertIn("No envié ni pagué nada", self.decir("sí"))
        self.assertEqual([(d["decision"], d["huella"]) for d in self.v.decisiones], [("aprobado", "a" * 64)])
        self.assertEqual(set(self.v.decisiones[0]), {"obra_id", "clave", "huella", "decision", "motivo"})  # solo lo que acepta la bandeja
        self.decir("sí")
        self.assertEqual(len(self.v.decisiones), 1)

    def test_cambiar_de_tema_o_decir_no_suelta_la_decision(self):
        self.v.lista = [aviso(subio=True)]
        for otra in ("no", "mejor no", "¿qué dice la Cámara?", "sí, pero espera", "¿y si me pagan a 60 días?"):
            with self.subTest(otra):
                self.decir("¿cómo van mis obras?")
                self.decir("apruébalo")
                self.decir(otra)
                self.decir("sí")
                self.assertEqual(self.v.decisiones, [])

    def test_rechazar_pide_el_motivo(self):
        self.v.lista = [aviso(subio=True)]
        self.decir("¿qué hay pendiente?")
        self.assertIn("¿Por qué?", self.decir("recházalo"))
        self.assertIn("¿Confirmas?", self.decir("No calza con lo que hablé con el cliente"))
        self.decir("confirmo")
        self.assertEqual(self.v.decisiones[0]["decision"], "rechazado")
        self.assertIn("No calza", self.v.decisiones[0]["motivo"])

    def test_no_decide_lo_que_no_le_toca(self):
        self.decir("¿cómo van mis obras?")
        self.assertIn("le toca a otra persona: gerente de finanzas", self.decir("apruébalo"))
        self.decir("sí")
        self.assertEqual(self.v.decisiones, [])

    def test_si_el_aviso_cambio_no_se_decide(self):
        def cambio(p):
            raise FallaVecino("notificaciones", "respondió 409", 409)
        self.v.lista, self.v.decidir = [aviso(subio=True)], cambio
        self.decir("¿cómo van mis obras?")
        self.decir("apruébalo")
        self.assertIn("No quedó registrado", self.decir("sí"))

    def test_explica_y_cita_la_fuente(self):
        self.decir("¿cómo van mis obras?")
        r = self.decir("¿por qué?")
        self.assertIn("Calza con un correo", r)
        self.assertIn("19-12", r)
        r = self.alba().responder("¿Qué dice la Cámara de los materiales?")
        self.assertIn("5 %", r["texto"])
        self.assertEqual(list(r["tarjeta"]["datos"]["informes"]), ["mach70_act"])

    def test_saluda_aunque_se_escriba_mal(self):
        for frase in ("holaa", "Holaaa!!", "holi", "ola", "wena", "buenaaas", "aló", "¿qué tal?", "¿cómo estás?", "holaa Alba"):
            self.assertEqual(self.decir(frase), "¿En qué te ayudo?", frase)

    def test_lleva_a_crear_una_obra(self):
        for frase in ("quiero crear un proyecto", "hola quiero crear un proyecto", "¿cómo creo una obra?", "quiero agregar una obra nueva", "¿dónde subo mis planos?", "nuevo proyecto", "crear la obra Los Aromos"):
            r = self.alba().responder(frase)
            self.assertEqual((r["tarjeta"] or {}).get("tipo"), "crear_obra", frase)
        for frase in ("me quieren agregar obras adicionales", "¿cómo van mis obras?", "simula un edificio de 10 pisos"):
            self.assertNotEqual((self.alba().responder(frase)["tarjeta"] or {}).get("tipo"), "crear_obra", frase)

    def test_cuenta_lo_que_puede_hacer(self):
        for frase in ("¿quién eres?", "¿qué puedes hacer?", "hola, ¿qué sabes hacer?", "¿en qué me puedes ayudar?", "ayuda"):
            self.assertIn("cómo van tus obras", self.decir(frase), frase)

    def test_lo_que_no_sabe_lo_dice(self):
        self.assertIn("prefiero no inventarlo", self.decir("¿quién ganó el partido?"))

    def test_sin_revision_no_dice_que_esta_todo_bien(self):
        self.v.lista = []
        self.assertIn("no puedo decir que estén bien", self.decir("¿cómo van mis obras?"))

    def test_aprobar_despues_de_un_supuesto_aclara_que_se_aprueba(self):
        self.v.lista = [aviso(clave="financiamiento/opciones", severidad="media", para="Gerente general", texto="Combinar banco y factoring")]
        self.decir("¿factoring o caja propia?")
        self.assertNotIn("probamos", self.decir("apruébalo"))
        self.decir("no")
        self.decir("¿y si me pagan a 60 días?")
        r = self.decir("apruébalo")
        self.assertIn("Combinar banco y factoring", r)
        self.assertIn("lo que probamos con el pago a 60 días no cambia el aviso", r)

    def test_decir_lo_contrario_no_registra_nada(self):
        self.v.lista = [aviso(subio=True)]
        for pasos in (("apruébalo", "sí, rechazo"), ("recházalo", "el monto está malo", "sí, apruébalo"), ("recházalo", "mejor apruébalo", "no"), ("recházalo", "¿cuánto cuesta?", "sí")):
            with self.subTest(pasos):
                self.decir("¿cómo van mis obras?")
                for x in pasos:
                    self.decir(x)
                self.decir("sí")
                self.assertEqual(self.v.decisiones, [])

    def test_un_si_de_otra_pestana_no_confirma(self):
        self.v.lista = [aviso(subio=True)]
        self.decir("¿cómo van mis obras?")
        viejo = self.alba().responder("apruébalo")["id"]
        self.decir("recházalo")
        nuevo = self.alba().responder("el monto está malo")["id"]
        self.assertIn("No registré nada", self.alba().responder("Sí", viejo)["texto"])
        self.alba().responder("Sí", nuevo)  # ya se soltó: hay que pedirlo de nuevo
        self.assertEqual(self.v.decisiones, [])
        self.decir("¿cómo van mis obras?")
        nuevo = self.alba().responder("apruébalo")["id"]
        self.alba().responder("Sí", nuevo)
        self.assertEqual([d["decision"] for d in self.v.decisiones], ["aprobado"])

    def test_el_motivo_se_repite_antes_de_registrar(self):
        self.v.lista = [aviso(subio=True)]
        self.decir("¿cómo van mis obras?")
        self.decir("recházalo")
        self.assertIn("«no corresponde»", self.decir("no corresponde"))

    def test_un_motivo_que_nombra_aprobar_sigue_siendo_un_motivo(self):
        self.v.lista = [aviso(subio=True)]
        for motivo in ("falta que lo apruebe el directorio", "el directorio no lo aprobó todavía"):
            self.v.decisiones.clear()
            self.decir("¿cómo van mis obras?")
            self.decir("recházalo")
            self.assertIn("Vas a rechazar", self.decir(motivo))
            self.decir("sí")
            self.assertEqual([d["decision"] for d in self.v.decisiones], ["rechazado"])

    def test_no_todavia_no_abre_una_aprobacion(self):
        self.v.lista = [aviso(subio=True)]
        for frase in ("no lo voy a aprobar todavía", "¿qué pasa si lo apruebo?", "todavía no lo apruebes"):
            self.decir("¿cómo van mis obras?")
            self.assertNotIn("Vas a aprobar", self.decir(frase), frase)

    def test_un_atraso_se_suma_a_lo_avisado(self):
        for frase, dias in (("¿Y si se atrasan 30 días más?", 105), ("¿Y si me pagan 15 días después?", 90), ("¿Y si me corren el pago 30 días?", 105), ("¿Y si el pago se corre un mes?", 105), ("¿y si me lo postergan 30 días?", 105), ("¿y si se demoran un mes?", 105)):
            self.decir("¿factoring o caja propia?")
            self.v.pedidos.clear()
            self.assertIn("a los 75 días que avisaron", self.decir(frase), frase)
            self.assertIn({"dias_avisados": dias}, self.v.pedidos, frase)

    def test_cuenta_como_van_todas(self):
        r = self.alba().responder("¿cómo van mis obras?")
        self.assertEqual(r["tarjeta"]["tipo"], "semaforo")
        self.assertIn("Edificio T3 está en rojo", r["texto"])
        self.assertIn("Mall Poniente está en verde", r["texto"])

    def test_se_puede_preguntar_por_otra_obra(self):
        vistas = []
        self.v.financiamiento = lambda obra, cambios: vistas.append(obra) or comparacion()
        self.decir("¿factoring en el Mall Poniente?")
        self.decir("¿factoring en Edificio T3?")
        self.assertEqual(vistas, ["mall", "edificio"])

    def test_una_pregunta_nueva_sigue_en_la_obra_de_la_que_se_habla(self):
        vistas = []
        self.v.financiamiento = lambda obra, cambios: vistas.append(obra) or comparacion()
        for frase, obra in (("¿factoring en el Mall Poniente?", "mall"), ("¿y si me pagan a 60 días?", "mall"), ("¿cuánta plata me va a faltar?", "mall"), ("¿en qué obra me va a faltar plata?", "edificio"), ("sí", "edificio")):
            vistas.clear()
            self.decir(frase)
            self.assertEqual(set(vistas), {obra}, frase)

    def test_pide_solo_la_caja_y_contesta_corto(self):
        for frase in ("¿Cuánta plata me va a faltar?", "¿Cuántos días aguanta mi caja?", "¿Me va a faltar plata para los sueldos?", "¿Cuándo me van a pagar?", "¿Voy a quebrar?"):
            r = self.decir(frase)
            self.assertIn("$314,9 millones", r, frase)
            self.assertNotIn("cupo", r, frase)
        self.assertIn("$50,8 millones", self.decir("sí"))

    def test_una_obra_por_su_nombre(self):
        r = self.alba().responder("¿Cómo va el Mall Poniente?")
        self.assertEqual([o["obra_id"] for o in r["tarjeta"]["datos"]], ["mall"])
        self.assertNotIn("Edificio T3", r["texto"])
        for frase in ("¿Cómo va el Edificio Sur?", "¿Hago factoring en el Edificio Sur?"):
            self.assertIn("No tengo Edificio Sur entre tus obras", self.decir(frase))

    def test_preguntas_puntuales_usan_solo_sus_avisos(self):
        self.v.lista = [aviso(subio=True), aviso("planificacion/obra_gruesa/atraso", "media", "Administrador de obra", titulo="Obra gruesa: 7 días de atraso"),
                        aviso("contratos/ep-10/retencion", "media", "Administrador de contrato", titulo="Retuvieron $21.493.600 más")]
        self.assertIn("Te toca una decisión", self.decir("¿Qué decisiones tengo que tomar?"))
        for frase, dice in (("¿Vamos atrasados en alguna obra?", "7 días"), ("¿Cuánto me retuvieron de más?", "$21,5 millones"), ("¿Estamos perdiendo material?", "No tengo avisos")):
            r = self.decir(frase)
            self.assertIn(dice, r)
            self.assertNotIn("Faltará caja", r)

    def test_lo_que_no_tiene_lo_dice_sin_dar_otra_cifra(self):
        for frase in ("¿Cuánto se demoran en pagar las inmobiliarias, según la Cámara?", "¿Cuántas constructoras han quebrado?", "¿A cuánto va a estar el dólar en marzo?", "¿Qué banco me presta más barato?",
                      "¿Cuánto voy a ganar en la obra?", "¿Cuál es el precio del cemento?", "¿Cómo está la economía frente al gobierno anterior?"):
            r = self.alba().responder(frase)
            self.assertTrue(r["texto"].startswith("No tengo "), frase)
            self.assertNotRegex(r["texto"], r"\d")
            self.assertIsNone(r["tarjeta"])

    def test_la_camara_por_anio_y_sin_mezclar_lo_nuestro(self):
        r = self.decir("¿Cómo viene la inversión el 2027?")
        self.assertIn("de 4,8 % a 6,8 %", r)
        self.assertIn("punto medio", r)
        self.assertIn("Nuestra lectura:", r)
        self.assertIn("No tengo la cifra de 2029", self.decir("¿Y la inversión el 2029?"))

    def test_cada_empresa_su_conversacion(self):
        self.decir("hola")
        self.assertEqual(self.m.mensajes("otra"), [])


CEDER = [{"partida": "ep", "nombre": "Estado de pago", "mes": "2027-01-01", "monto_clp": 214_936_000, "adelanto_clp": 193_442_400, "presentacion": "2026-12-01", "presentada": False}]


class Borradores(unittest.TestCase):
    def setUp(self):
        self.m, self.f = Memoria(), {**comparacion(), "dias_pactados": 30}
        self.f["opciones"][2] |= {"deuda_clp": 125_000_000, "ceder": CEDER}
        texto = "Si no aceptan un calendario de pago, combinar la línea del banco y factoring. Cuesta $50.800.000 en 6 meses"
        self.v = Vecinos(aviso("financiamiento/pago/salida", "media", "Gerente general", texto=texto))
        self.v.financiamiento = lambda obra, cambios: self.v.pedidos.append(dict(cambios)) or self.f

    def decir(self, *frases):
        for x in frases:
            r = Asistente(self.m, "e", self.v, INFORME).responder(x)
        return r

    def aprobar(self):
        return self.decir("¿factoring o caja propia?", "apruébalo", "sí")

    def recomendar(self, id, **mas):
        o = next(o for o in self.f["opciones"] if o["id"] == id)
        o |= {"alcanza": True, **mas}
        self.f["recomendada"] = id
        self.v.lista[0]["texto"] = f"Si no aceptan un calendario de pago, {o['nombre'].lower()}. Cuesta {pesos(o['costo_clp'])}"

    def test_deja_los_tres_listos(self):
        r = self.aprobar()
        self.assertEqual(len(self.v.decisiones), 1)
        self.assertEqual(set(self.v.decisiones[0]), {"obra_id", "clave", "huella", "decision", "motivo"})
        self.assertIn("No envié nada", r["texto"])
        self.assertEqual(r["tarjeta"]["tipo"], "borradores")
        self.assertEqual([b["para"] for b in r["tarjeta"]["datos"]], ["Inmobiliaria", "Empresa de factoring", "Banco"])
        self.assertTrue(all(set(b) == {"para", "asunto", "texto"} and "Edificio T3" in b["asunto"] for b in r["tarjeta"]["datos"]))
        cliente, factoring, banco = (b["texto"] for b in r["tarjeta"]["datos"])
        for x in ("a 30 días", "a 75 días", "45 días después", "calendario de pago"):
            self.assertIn(x, cliente)
        for x in ("$214.936.000", "enero de 2027", "se presentará en diciembre de 2026", "todavía no existen", "reservar estas condiciones hasta diciembre", "$193.442.400", "tasa", "comisión", "adelantan", "con responsabilidad", "todavía no decidimos"):
            self.assertIn(x, factoring)
        for x in ("$125.000.000", "cupo", "tasa"):
            self.assertIn(x, banco)

    def test_a_la_inmobiliaria_no_le_cuenta_su_caja(self):
        texto = self.aprobar()["tarjeta"]["datos"][0]["texto"]
        self.assertNotRegex(texto.lower(), r"\$|\bcaja|banco|factoring|falta|urgen|56")

    def test_segun_la_salida(self):
        self.f["opciones"].append({"id": "factoring", "nombre": "Hacer factoring", "costo_clp": 60_000_000, "facturas": 1, "alcanza": True, "ceder": CEDER})
        for id, mas, para in (("linea", {"recibe_clp": 90_000_000}, ["Inmobiliaria", "Banco"]), ("mixta", {}, ["Inmobiliaria", "Empresa de factoring", "Banco"]),
                              ("factoring", {}, ["Inmobiliaria", "Empresa de factoring"])):
            with self.subTest(id):
                self.recomendar(id, **mas)
                self.assertEqual([b["para"] for b in self.aprobar()["tarjeta"]["datos"]], para)
        self.f["recomendada"], self.v.lista[0]["texto"] = None, "Ninguna salida alcanza por sí sola: revisar el caso con gerencia"
        self.assertEqual([b["para"] for b in self.aprobar()["tarjeta"]["datos"]], ["Inmobiliaria"])

    def test_sin_el_detalle_de_facturas_no_lo_inventa(self):
        del self.f["opciones"][2]["ceder"]
        texto = self.aprobar()["tarjeta"]["datos"][1]["texto"]
        self.assertIn("[monto y mes de presentación de cada uno]", texto)
        self.assertNotIn("$", texto)

    def test_una_factura_ya_presentada_se_distingue(self):
        ya = {**CEDER[0], "mes": "2026-12-01", "presentacion": "2026-11-01", "presentada": True}
        for ceder, si, no in (([ya], "se presentó en noviembre de 2026", "no existen"), ([ya, *CEDER], "Las que faltan por presentar todavía no existen", "Las facturas todavía no existen"),
                              ([CEDER[0], {**CEDER[0], "partida": "otra", "nombre": "Estado de pago del anexo"}], "Estado de pago del anexo, $214.936.000", "se presentó")):
            self.f["opciones"][2]["ceder"] = ceder
            texto = self.aprobar()["tarjeta"]["datos"][1]["texto"]
            self.assertIn(si, texto)
            self.assertNotIn(no, texto)

    def test_no_usa_el_supuesto_que_probo(self):
        self.decir("¿factoring o caja propia?", "¿y si me pagan a 60 días?", "apruébalo")
        self.v.pedidos.clear()
        self.decir("sí")
        self.assertEqual(self.v.pedidos, [{}])

    def test_si_el_calculo_falla_la_decision_se_informa_y_se_puede_reintentar(self):
        self.decir("¿factoring o caja propia?", "apruébalo")
        bueno = self.v.financiamiento

        def cae(*_):
            raise FallaVecino("el cálculo de la caja", "no respondió")
        self.v.financiamiento = cae
        r = self.decir("sí")
        self.assertIn("Quedó aprobado y registrado. No pude preparar los borradores", r["texto"])
        self.assertIsNone(r["tarjeta"])
        self.v.financiamiento = lambda *_: {"opciones": [{}, {}]}  # respuesta rara
        self.assertIn("No pude preparar", self.decir("muéstrame los borradores")["texto"])
        self.v.financiamiento = bueno
        self.assertEqual(len(self.decir("muéstrame los borradores")["tarjeta"]["datos"]), 3)
        self.assertEqual(len(self.v.decisiones), 1)

    def test_si_la_recomendacion_cambio_no_los_prepara(self):
        for cambio in (lambda: self.f["opciones"][2].update(costo_clp=70_000_000), lambda: self.f.update(recomendada=None), lambda: self.f.update(opciones=self.f["opciones"][:1], recomendada="caja_propia")):
            self.setUp()
            self.decir("¿factoring o caja propia?", "apruébalo")
            cambio()
            r = self.decir("sí")
            self.assertIn("Quedó aprobado y registrado. No preparé los borradores, porque el cálculo cambió", r["texto"])
            self.assertIsNone(r["tarjeta"])

    def test_rechazar_u_otro_aviso_no_deja_borradores(self):
        self.assertIsNone(self.decir("¿factoring o caja propia?", "recházalo", "el monto está malo", "sí")["tarjeta"])
        self.assertIn("No tengo borradores", self.decir("muéstrame los borradores")["texto"])
        self.v.lista = [aviso(subio=True)]
        self.assertNotIn("borrador", self.decir("¿cómo van mis obras?", "apruébalo")["texto"])
        r = self.decir("sí")
        self.assertEqual((r["texto"], r["tarjeta"]), ("Quedó aprobado y registrado. No envié ni pagué nada.", None))
        self.assertIn("No tengo borradores", self.decir("muéstrame los borradores")["texto"])

    def test_los_repite_sin_volver_a_decidir(self):
        hechos = self.aprobar()["tarjeta"]
        self.v.pedidos.clear()
        for frase in ("muéstrame los borradores", "¿dónde están los borradores del factoring?", "muéstrame los borradores del Edificio T3"):
            self.assertEqual(self.decir(frase)["tarjeta"], hechos)
        self.assertIn("No tengo borradores de Edificio Sur", self.decir("los borradores del Edificio Sur")["texto"])
        self.decir("sí")
        self.assertEqual(len(self.v.decisiones), 1)

    def test_si_llega_otro_plazo_avisa_que_quedaron_viejos(self):
        hechos = self.aprobar()["tarjeta"]
        nuevo = {**self.f, "dias_avisados": 120}
        antes, self.f = self.f, nuevo
        r = self.decir("muéstrame los borradores")
        self.assertTrue(r["texto"].startswith("Ojo: llegó otro plazo (120 días). Estos borradores quedaron viejos"), r["texto"])
        self.assertIsNone(r["tarjeta"])
        self.assertEqual(self.decir("sí")["tarjeta"]["tipo"], "financiamiento")
        self.assertIn("a 120 días", self.aprobar()["tarjeta"]["datos"][0]["texto"])  # al aprobar de nuevo, se hacen de nuevo
        self.assertEqual(self.decir("muéstrame los borradores")["tarjeta"]["tipo"], "borradores")
        self.f = antes
        self.aprobar()
        self.f = {**antes, "opciones": [*antes["opciones"][:2], {**antes["opciones"][2], "costo_clp": 70_000_000}]}
        self.assertIn("Ojo: cambió el cálculo. Estos borradores quedaron viejos", self.decir("muéstrame los borradores")["texto"])
        self.f = {}
        r = self.decir("muéstrame los borradores")
        self.assertEqual((r["texto"].startswith("Ojo: no pude comprobar si siguen al día."), r["tarjeta"]), (True, hechos))


class Entender(unittest.TestCase):
    def test_temas(self):
        for frase, tema in (("No me pagan, ¿hago factoring o pongo caja propia?", "financiamiento"), ("¿cuánto aguanta mi caja?", "financiamiento"), ("¿y a 90 días?", "financiamiento"),
                            ("¿Cómo van mis obras?", "obra"), ("¿Qué hay pendiente?", "obra"), ("¿Qué dice el informe de la Cámara?", "macro"), ("¿cómo está la economía?", "macro"),
                            ("¿por qué?", "explicar"), ("apruébalo", "aprobar"), ("no lo apruebes", "rechazar"), ("no lo aprueben", "rechazar"), ("hola", "saludo"), ("no tengo dudas, apruébalo hoy", "aprobar"), ("no lo rechazo", "esperar"), ("¿qué avisos ya se aprobaron?", "obra"), ("me atrasaron el pago, ¿qué hago?", "financiamiento"), ("la inmobiliaria está atrasada en el pago, ¿qué hago?", "financiamiento"), ("no lo apruebes, el dólar subió", "rechazar"),
                            ("¿quién ganó el partido?", None)):
            self.assertEqual(entender.tema_de(frase), tema, frase)

    def test_un_saludo_no_tapa_otra_pregunta(self):
        for frase, tema in (("¿qué tal si me pagan a 90 días?", "financiamiento"), ("holaa, ¿cómo van mis obras?", "obra"), ("¿cómo estás viendo la caja, me alcanza la plata?", "financiamiento"), ("¿qué puedes hacer si no me pagan?", "financiamiento")):
            self.assertEqual(entender.por_reglas(frase), tema, frase)

    def test_numeros(self):
        for frase, espera in (("si me pagan a 90 días", {"dias_avisados": 90}), ("a ciento veinte días", {"dias_avisados": 120}), ("en tres meses", {"dias_avisados": 90}),
                              ("a setenta y cinco días", {"dias_avisados": 75}), ("el banco me cobra 1,5 %", {"tasa_linea_pct": 1.5}), ("el factoring cobra dos por ciento", {"descuento_factoring_pct": 2}),
                              ("factoring al 2 % y banco al 1 %", {"descuento_factoring_pct": 2, "tasa_linea_pct": 1}),
                              ("2 % el factoring y 1 % el banco", {"descuento_factoring_pct": 2, "tasa_linea_pct": 1}), ("en un mes y medio", {"dias_avisados": 45}), ("en dos meses y medio", {"dias_avisados": 75}),
                              ("en 8 semanas", {"dias_avisados": 56}), ("en un año", {"dias_avisados": 365}), ("si se atrasan a 90 días", {"dias_avisados": 90}), ("el banco cobra 2 % al mes", {"tasa_linea_pct": 2}),
                              ("se atrasan 30 días más", {"dias_de_mas": 30}), ("me aplazan 45 días", {"dias_de_mas": 45}), ("90 días", {"dias_avisados": 90}), ("30 días se atrasan", {"dias_de_mas": 30}), ("un mes me corren el pago", {"dias_de_mas": 30}), ("medio mes me atrasan", {"dias_de_mas": 15}),
                              ("¿y si en vez de 75 son 90?", {"dias_avisados": 90}), ("me dicen que van a pagar en 120 días, ¿qué hago?", {"dias_avisados": 120}), ("¿cómo sacaste los 56 días?", {}), ("¿por qué aguanta 56 días?", {}),
                              ("la inmobiliaria me paga a 90 días", {"dias_avisados": 90}), ("el banco me cobra 2 % y me pagan a 60 días", {"dias_avisados": 60, "tasa_linea_pct": 2}), ("si la obra la pagan a 60 días", {"dias_avisados": 60}), ("90", {"dias_avisados": 90}), ("¿y si son 60 días?", {"dias_avisados": 60}), ("me patean un mes", {"dias_de_mas": 30}), ("¿y a 90?", {"dias_avisados": 90}), ("me pagan a los 90", {"dias_avisados": 90}),
                              ("¿cuánto aguanta mi caja en los próximos 6 meses?", {}), ("¿cuánto me cuesta el factoring en 6 meses?", {}), ("el banco cobra medio por ciento", {"tasa_linea_pct": 0.5}), ("hola", {})):
            self.assertEqual(entender.supuestos(entender.normal(frase)), (espera, None), frase)

    def test_si_duda_pregunta(self):
        for frase in ("¿y si cobran 2 %?", "el banco cobra 40 %", "me pagan a 900 días", "el banco cobra 12 % anual", "el banco cobra 12 % al año", "a 1060 días", "a 1.060 días", "entre 60 y 90 días", "a 60 o 90 días",
                      "llevo 20 días sin que me paguen, ¿qué hago?", "¿puedo pagar a mis contratistas a 60 días?", "el banco me sube 1 %", "me pagan con 20 días de atraso", "la inmobiliaria se atrasó 45 días", "un mes después de lo pactado", "me pagan 30 días antes", "me adelantan 15 días", "¿y si me pagan la mitad?",
                      "me pagan a 60 y no a 75 días", "me pagan el 15 de enero", "me pagan en marzo", "se demoran hasta 90 días", "si la obra se atrasa 30 días, ¿aguanta la caja?", "si tomo un crédito a 12 meses, ¿me conviene?", "¿y si el banco me presta a 180 días?",
                      "¿y si yo pago a 60 días?", "pago el acero a 60 días", "le pago a la ferretería a 45 días", "¿y si el factoring me paga en 5 días?", "¿y si me pagan la mitad a 30 días?",
                      "¿el banco me financia el 10 % de la obra?", "el banco me presta el 15 % del contrato", "la línea me cubre el 20 %", "el factoring me retiene el 10 %", "factoring con comisión del 1 %",
                      "el banco me cobra dos coma cinco por ciento", "el banco cobra dos y medio por ciento", "el banco cobra UF + 3 %", "¿me alcanza para 3 meses más?", "el factoring me adelanta solo el 15 %"):
            self.assertIsNotNone(entender.supuestos(entender.normal(frase))[1], frase)

    def test_el_si_es_estricto(self):
        self.assertTrue(all(entender.es_si(x) for x in ("sí", "Sí, confirmo", "confirmo")))
        self.assertFalse(any(entender.es_si(x) for x in ("sí, pero a 60 días", "si me pagan", "ok", "quizás")))


if __name__ == "__main__":
    unittest.main()
