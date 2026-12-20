"""El hilo de la conversación: qué preguntar a los demás servicios y qué contestar. Aprobar o rechazar siempre pide un «sí» aparte."""
import re
import time

from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import en_palabras

from . import adverso, escenarios, revision, conocimiento, borradores, dominio, entender, mercado, modelo, respaldo, simular, tpm, vigencia

AYUDA = "¿En qué te ayudo?"
CREAR = "Puedes crearla en «Crear obra». Sube los planos y la carta Gantt, y Bunker la levanta en 3D con sus fechas. Por ahora no reviso la caja de las obras que creas ahí."
PUEDO = "Soy Alba. Te digo cómo van tus obras, cuánto aguanta la caja, qué salida conviene si no te pagan y qué dicen tus contratos y correos. Prueba con «¿qué hay pendiente?»."


class Asistente:
    """`vecinos` trae avisos(), semaforo(), financiamiento(obra, cambios) y decidir(...). Va con la llave de la empresa: no puede más que ella."""

    def __init__(self, memoria, tenant, vecinos, informe):
        self.m, self.tenant, self.v, self.informe = memoria, tenant, vigencia.Testigo(vecinos), informe
        self.e = memoria.estado(tenant)
        self.revisiones = {}
        self.pregunta = ""
        self.fija, self.otras, self.cosa = None, [], None  # solo de este mensaje
        self.dijo, self.paso = None, {"como": "reglas", "tema": "seguimiento"}  # para el registro: lo que dijo y cómo entendió

    def _decir(self, texto, tarjeta=None):
        escenario = self.e.get("proyeccion") if (tarjeta or {}).get("datos", {}) and self.paso.get("tema") == "adverso" else None
        datos = (tarjeta or {}).get("datos") or {}
        if (suya := datos.get("obra_id") if isinstance(datos, dict) else None) in self.revisiones:
            self.revisiones = {suya: self.revisiones[suya]}  # si la respuesta es de una obra, no se le mezclan las demás
        cierre = ""
        nota = revision.contexto(self.revisiones, escenario)
        if self.revisiones and self.pregunta and not self.e["pendiente"] and self.paso.get("tema") not in ("decision","simulacion","respaldo","saludo","borradores"):
            analisis, fuentes = conocimiento.analizar(self.m, self.pregunta, self.revisiones, escenario)
            if analisis:
                if texto.endswith(AYUDA):
                    texto = "No pude proyectar ese cambio concreto. Esta es la revisión vigente."
                if c := re.search(r"\s*(¿[^¿?]*\?)$", texto):  # la pregunta que espera respuesta queda al final
                    texto, cierre = texto[:c.start()], " " + c[1]
                texto = (texto + "\n\n" + analisis).strip()
                for r in self.revisiones.values():
                    r["fuentes_financieras"] = fuentes
        texto = vigencia.agregar(self.v, texto, tarjeta)
        m = self.m.anotar(self.tenant, "asistente", texto + (" " + nota if nota else "") + cierre, tarjeta,
                          revisiones=self.revisiones, escenario=escenario)
        if self.e["pendiente"]:
            self.e["pendiente"]["mensaje"] = m["id"]  # el «sí» vale solo para esta pregunta
        self.m.guardar(self.tenant, self.e)
        self.dijo = m
        return m

    def ponerse_al_dia(self):
        """Habla primero, solo si hay algo nuevo y grave. Si no puede revisar, lo dice una vez."""
        try:
            avisos = self._avisos()
        except FallaVecino:
            if not self.e.get("sin_conexion"):
                self.e["sin_conexion"] = True
                aviso = "No pude ver los avisos de tus obras. No significa que esté todo bien: vuelvo a intentarlo."
                if self.e["pendiente"]:
                    self.e["pendiente"] = None
                    aviso += " Dejé la confirmación anterior sin efecto."
                self._decir(aviso)
            return
        self.e["sin_conexion"] = False
        finanzas = {}
        contadas = set(self.e["contadas"])
        firmas = [dominio.firma(a) for a in dominio.abiertos(avisos)]
        reintentos = self.e.get("finanzas_pendientes", {})
        self.e["finanzas_pendientes"] = reintentos = {k:v for k,v in reintentos.items() if k in firmas}
        nuevos = dominio.novedades(avisos, contadas)
        recuperando = False
        incompleto = False
        # El chat consulta cada pocos segundos. No saturar un servicio caído ni
        # desplazar una decisión humana por la recuperación de una alerta anterior.
        if not nuevos and not self.e["pendiente"]:
            for firma, desde in reintentos.items():
                if time.time() >= desde:
                    contadas.discard(firma)
                    nuevos = dominio.novedades(avisos, contadas)
                    recuperando = True
                    break
        if nuevos and nuevos[0]["clave"].startswith(("caja/", "financiamiento/")):
            obra = nuevos[0]["obra_id"]
            firma = dominio.firma(nuevos[0])
            try:
                finanzas[obra] = self.v.financiamiento(obra, {})
                reintentos.pop(firma, None)
            except FallaVecino:
                reintentos[firma] = time.time() + 30
                incompleto = True
        s = dominio.saludo(avisos, contadas, finanzas)
        self.e["contadas"] = firmas
        if recuperando and (incompleto or not s or s[1]["tipo"] != "financiamiento"):
            self.m.guardar(self.tenant, self.e)
            return
        if s is None:
            self.m.guardar(self.tenant, self.e)
            return
        texto, tarjeta, a = s
        # Un solo mensaje por ciclo. Conservar las otras alertas y sus propuestas.
        tarjeta["novedades"] = [dominio.tarjeta_aviso(n)["datos"] for n in nuevos]
        if tarjeta["tipo"] == "financiamiento" and (falta := -tarjeta["datos"]["opciones"][0]["caja_minima_clp"]) > 0:
            aguanta = dominio.aguanta(tarjeta["datos"]).replace(", y el pago", " y el pago")
            pendientes = dominio.abiertos(avisos)
            otras = dominio.te_tocan(pendientes) if any(dominio.puede_decidir(x) and x is not a for x in pendientes) else []
            texto = " ".join([f"Te van a faltar {en_palabras(falta)} en {a['obra']}.", aguanta, *otras, "¿Vemos las salidas?"])
        if incompleto:
            texto = "Falta verificar las alternativas de financiamiento. Volveré a intentarlo. " + texto
        elif recuperando:
            texto = "Ya pude comparar las alternativas. " + texto
        if self.e["pendiente"]:
            texto = "Llegó una alerta nueva. Dejé la confirmación anterior sin efecto. " + texto
        self.e |= {"ultimo": [a["obra_id"], a["clave"]], "cambios": {}, "pendiente": None, "ofrece": "financiamiento" if tarjeta["tipo"] == "financiamiento" else "explicar", "fuente": None}
        self._decir(texto, tarjeta)

    def _avisos(self):
        return dominio.con_nombre(self.v.avisos(), self.v.semaforo())

    def responder(self, texto, visto=None):
        """`visto`: el último mensaje de Alba que tenía delante quien escribió. Sin eso, un «sí» podría confirmar lo que se preguntó en otra pestaña."""
        self.pregunta = texto
        self.m.anotar(self.tenant, "gerente", texto)
        modelo.usado.set(False)
        try:
            return self._decir(*self._contestar(texto, visto))
        except FallaVecino as f:
            self.e["pendiente"] = None
            return self._decir(f"No pude revisarlo ahora ({f.servicio} no respondió). No te doy una cifra sin comprobarla. Prueba de nuevo en un momento.")

    def _contestar(self, texto, visto=None):
        if r := simular.contestar(self, texto, visto):
            self.e.pop("proyeccion", None)
            return r
        if adverso.en_peligro(texto):  # antes que cualquier otra cosa, aunque hubiera una confirmación esperando
            self.e.pop("proyeccion", None)
            self.paso, self.e["pendiente"] = {"como": "reglas", "tema": "adverso"}, None
            r = adverso.contestar(self, texto)
            self.e["previa"], self.e["ajeno"] = ["adverso", texto], self.e["ultimo"]
            return r
        ofrece, self.e["ofrece"] = self.e.get("ofrece"), None
        esperaba = bool(self.e["pendiente"])
        if self.e["pendiente"] and visto is not None and visto != self.e["pendiente"].get("mensaje"):
            self.e["pendiente"] = None
            if entender.es_si(texto) or entender.es_casi_si(texto):
                return "Esa pregunta ya no está vigente: la conversación siguió en otra parte. No registré nada.", None
        if self.e["pendiente"]:
            if (r := self._seguir_decision(texto)) is not None:
                self.paso["tema"] = "decision"
                return r
        elif ofrece and entender.acepta(texto):
            return self._financiamiento(ofrece[1], sigue=True) if isinstance(ofrece, list) else self._tema(ofrece, texto, sigue=True)
        elif ofrece == "financiamiento" and (entender.es_si(texto) or entender.es_casi_si(texto) or entender.pide_aprobar(texto)) and (r := self._primero_las_salidas(self.e["ultimo"][0])):
            return r
        elif entender.es_si(texto) and not entender.es_orden(texto):
            return "No hay nada esperando tu confirmación.", None
        if self._solo_nombra(texto):
            self.paso["tema"], self.e["previa"], self.e["ajeno"], self.e["cambios"] = "obra", ["obra", texto], None, {}
            respuesta, tarjeta = self._tema("obra", texto)
            return (f"No registré nada de lo anterior. {respuesta}" if esperaba else respuesta), tarjeta
        if self.fija and self.revisiones:
            oid = self.fija["obra_id"]
            corte = self.revisiones.get(oid, {})
            tema = entender.normal(texto)
            if tema == "plazo de pago":
                self.e.pop("proyeccion", None)
                plazo = self.v.plazo(oid)
                if plazo and plazo.get("dias_avisados") is not None:
                    return f"El plazo de pago informado para {self.fija['nombre']} es de {plazo['dias_avisados']} días.", None
                return "No pude verificar el plazo del aviso de pago vigente.", None
            if tema in ("peor saldo", "saldo minimo", "peor mes") and corte.get("meta"):
                self.e.pop("proyeccion", None)
                return f"Usé el flujo vigente de {self.fija['nombre']} y los riesgos de la última revisión.", None
            if corte.get("relacionados"):
                self.e.pop("proyeccion", None)
                return " ".join(f"{h['titulo']}. {h['accion_recomendada']}." for h in corte["relacionados"]), None
        if r := escenarios.contestar(self, texto):
            return r
        if r := adverso.contestar(self, texto):
            self.paso, self.e["previa"], self.e["ajeno"] = {"como": "reglas", "tema": "adverso"}, ["adverso", texto], self.e["ultimo"]  # «apruébalo» después de esto no es el aviso de antes
            return r
        r = respaldo.contestar(self, texto)
        busco = modelo.usado.get()  # si el modelo ayudó a buscar en los documentos, aunque no haya encontrado nada
        if r:
            self.paso = {"como": entender.como(texto, "respaldo") if busco else "reglas", "tema": "respaldo", "ia_en_documentos": busco}
            return r
        tema = entender.por_reglas(texto)
        if tema is None and (suyas := entender.obras_de(texto, self.v.semaforo())[0]):
            tema = entender.por_reglas(entender.sin_obra(texto, suyas[0]["nombre"]))
        tema = tema or entender.tema_de(texto)
        self.paso = {"como": entender.como(texto, tema), "tema": tema, "ia_en_documentos": busco}
        if tema not in ("sin_dato", "esperar", "saludo", "capacidades", "crear_obra", "borradores") and entender.obras_dichas(texto):
            semaforo = self.v.semaforo()
            if desconocida := entender.obras_de(texto, semaforo)[1]:
                self.e["ajeno"] = self.e["ultimo"]  # «apruébalo» después de esto no es el aviso de antes
                return self._no_esta(desconocida, semaforo), None
        if tema in ("aprobar", "rechazar", "esperar", "saludo", "capacidades", "crear_obra", "borradores"):
            return self._tema(tema, texto)
        if tema in ("obra", "detalle", "macro") and entender.supone(entender.normal(texto)):
            if r := self._caso_raro(texto):
                return r
            return f"Ese cambio todavía no lo sé calcular. {entender.NO_APLICO.split('. ')[1]}", None
        if tema is None and (nueva := self._misma_pregunta(texto)):
            self.paso |= {"como": "reglas", "tema": "seguimiento"}
            return nueva
        if (tema is None or tema == "financiamiento" and entender.supuestos(entender.normal(texto))[1] == entender.NO_APLICO) and (r := self._caso_raro(texto)):
            return r
        if tema in (None, "obra", "explicar") or (tema == "financiamiento" and not re.search("factoring|banco", entender.normal(texto))):
            if cosas := entender.cosas_de(texto, self.v.avisos()):
                self.paso |= {"como": "reglas" if tema is None else self.paso["como"], "tema": "cosa"}
                tema, self.cosa = "cosa", cosas[0]
        respuesta, tarjeta = self._tema(tema, texto)
        self.e["previa"] = [tema, texto]
        self.e["ajeno"] = self.e["ultimo"] if tema in ("macro", "sin_dato", "tpm", "tpm_ventas") else None  # después de otro tema, «apruébalo» no tiene a qué referirse
        fuera = entender.temas_fuera(texto, tema) + [o["nombre"] for o in self.otras]
        return (f"Voy de a una cosa; me falta contestarte sobre {dominio.lista(fuera)}. {respuesta}" if fuera else respuesta), tarjeta

    def _caso_raro(self, texto):
        if r := adverso.raro(self, texto):
            self.e["previa"], self.e["ajeno"] = ["adverso", texto], self.e["ultimo"]
        return r

    def _solo_nombra(self, texto):
        """«Volvamos al Edificio T3»: la obra de la que quiere hablar, si no dice nada más."""
        if len(texto.split()) > 10 or entender.por_reglas(texto) not in (None, "obra"):
            return None  # ya se sabe qué pregunta: no hace falta leer la bandeja
        suyas = entender.obras_de(texto, self.v.semaforo())[0]
        return suyas[0] if len(suyas) == 1 and entender.solo_nombra(texto, suyas[0]["nombre"]) else None

    def _misma_pregunta(self, texto):
        """«¿Y en el Edificio Norte?»: lo último que preguntó, ahora para esa obra."""
        if not entender.normal(texto).startswith("y ") or len(texto.split()) > 6:
            return None
        self.fija = next(iter(entender.obras_de(texto, self.v.semaforo())[0]), None)
        tema, antes = self.e.get("previa") or ["obra", texto]
        if tema == "adverso" and self.fija and (r := adverso.contestar(self, antes)):
            return r
        return self.fija and self._tema(*([tema, antes] if tema in ("obra", "detalle", "financiamiento", "tpm") else ["obra", texto]))

    def _obra(self, texto, semaforo):
        """(la obra de la que habla, o None; el nombre que dijo si no es suya). Si nombró varias, anota las que deja fuera."""
        if self.fija:
            return self.fija, None
        suyas, desconocida = entender.obras_de(texto, semaforo)
        if not suyas and self.e["ultimo"] and entender.senala(texto):
            suyas = [o for o in semaforo if o["obra_id"] == self.e["ultimo"][0]]
        self.otras = suyas[1:]
        return (suyas[0] if suyas else None), desconocida

    def _tema(self, tema, texto, sigue=False):
        if tema in ("financiamiento", "macro", "tpm", "tpm_ventas", "sin_dato", "obra", "detalle", "cosa"):
            self.e["fuente"] = [tema, texto]  # por si después pregunta de dónde salió
        if tema in ("aprobar", "rechazar"):
            return self._pedir_decision(tema, texto)
        if tema == "borradores":
            return self._mostrar_borradores(texto)
        if tema == "esperar":
            return "Listo, lo dejo pendiente. No registré nada.", None
        if tema == "financiamiento":
            return self._financiamiento(texto, sigue)
        if tema == "macro":
            return dominio.macro(entender.normal(texto), self.informe)
        if tema == "tpm":
            return tpm.contestar(self, texto)
        if tema == "tpm_ventas":
            return tpm.ventas(self.v.tpm(), self.v.tpm_ventas())
        if tema == "sin_dato" and (r := mercado.contestar(entender.normal(texto))):
            return r, None
        if tema == "sin_dato":
            return f"No tengo {entender.lo_que_falta(texto)}.", None
        if tema in ("obra", "detalle", "cosa"):
            semaforo = self.v.semaforo()
            una, desconocida = self._obra(texto, semaforo)
            if desconocida:
                return self._no_esta(desconocida, semaforo), None
            avisos = dominio.con_nombre(self.v.avisos(), semaforo)
            if tema != "obra" and semaforo:
                que, clave = self.cosa or entender.detalle_de(texto)
                aqui = None if una or entender.por_todas(texto) else self._de_la_que_se_habla(semaforo)
                respuesta, tarjeta, primero = dominio.detalle(que, clave, avisos, una, aqui)
                self.v.miro(clave, una)
                if aqui and primero and primero["obra_id"] != aqui["obra_id"]:  # lo hay, pero en otra: se sigue hablando de esta
                    self.e["ultimo"] = [aqui["obra_id"], ""]
                    return respuesta, tarjeta
            else:
                aqui = None if una or entender.por_todas(texto) else self._de_la_que_se_habla(semaforo)
                if aqui and aqui is not semaforo[0]:  # la que está peor va aparte, con su nombre
                    self.e["ultimo"] = [aqui["obra_id"], ""]
                    return dominio.una_obra_y_la_peor(aqui, semaforo[0], avisos)
                respuesta, tarjeta, primero = dominio.una_obra(una, avisos) if una else dominio.obra(avisos, semaforo)
            if primero:
                self.e["ultimo"], self.e["ofrece"] = [primero["obra_id"], primero["clave"]], "explicar"
            elif una:
                self.e["ultimo"] = [una["obra_id"], ""]  # desde aquí se habla de esa obra
            return respuesta, tarjeta
        if tema == "respaldo":  # lo dijo el modelo, y antes no se encontró en los documentos
            return respaldo.mostrar(self, texto, abierta=True)
        if tema == "explicar":
            avisos, semaforo = self._avisos(), self.v.semaforo()
            una, _ = self._obra(texto, semaforo)
            if una and una["obra_id"] != (self.e["ultimo"] or [None])[0]:  # pide explicar otra obra
                return self._tema("obra", texto)
            a = self._ultimo(avisos)
            return dominio.explicar(a) if a else ("¿Qué quieres que te explique? Puedo partir por lo pendiente de tus obras.", None)
        if tema == "saludo":
            return AYUDA, None
        if tema == "crear_obra":
            return CREAR, {"tipo": "crear_obra", "datos": {}}
        if tema == "capacidades":
            return PUEDO, None
        return f"Eso no lo sé, y prefiero no inventarlo. {AYUDA}", None

    @staticmethod
    def _no_esta(nombre, semaforo):
        return f"No tengo {nombre} entre tus obras." + (f" Veo {dominio.lista([o['nombre'] for o in semaforo])}." if semaforo else "")

    def _ultimo(self, avisos):
        return next((a for a in avisos if [a["obra_id"], a["clave"]] == self.e["ultimo"]), None)

    def _de_la_que_se_habla(self, semaforo):
        return next((o for o in semaforo if self.e["ultimo"] and o["obra_id"] == self.e["ultimo"][0]), None)

    def _financiamiento(self, texto, sigue=False):
        self.e["fuente"] = ["financiamiento", texto]
        t = entender.normal(texto)
        nuevos, duda = entender.supuestos(t)
        entero = entender.pago_entero(t)
        if duda and not entero:
            return duda, None
        de_mas = nuevos.pop("dias_de_mas", None)
        encima = t.startswith(("y ", "pero ", "ahora "))  # «¿y si además…?» se suma a lo anterior; una pregunta nueva parte de los datos
        sigue = sigue or encima or ((nuevos or de_mas) and len(t.split()) <= 4)  # «a 60 días» contesta lo que Alba preguntó
        avisos, semaforo = self.v.avisos(), self.v.semaforo()
        obras = {o["obra_id"]: o["nombre"] for o in semaforo}  # la que está peor viene primero
        if not obras:
            return "Todavía no tengo una revisión de tus obras para calcularlo.", None
        nombrada, desconocida = self._obra(texto, semaforo)
        if desconocida:
            return self._no_esta(desconocida, semaforo), None
        # Sin nombrar obra se sigue en la que se venía hablando; si no hay, o pregunta por todas, va a la que está peor.
        actual = self._de_la_que_se_habla(semaforo) if sigue or not entender.por_todas(texto) else None
        o = (nombrada or actual or semaforo[0])["obra_id"]
        # Si la plata falta en otra, se dice aparte y con su nombre: una obra sana no tapa el problema.
        aparte = "" if nombrada or sigue else dominio.falta_en_otra(dominio.con_nombre(avisos, semaforo), o)
        mismos = encima and (nuevos or de_mas) and self.e.get("cambios_de", o) == o  # lo que se probó en una obra no pasa a otra
        cambios = {**(self.e["cambios"] if mismos else {}), **nuevos}
        try:
            if entero:
                respuesta, dias = dominio.pago_entero(self.v.financiamiento(o, {}), obras[o])
                self.e["ultimo"], self.e["cambios"], self.e["ofrece"] = [o, ""], {}, dias and ["financiamiento", f"¿y si me pagan a {dias} días?"]
                return respuesta, None
            base = self.v.financiamiento(o, {}) if cambios or de_mas else None
            if de_mas:
                if base["dias_avisados"] + de_mas > 365:
                    return "Puedo calcular con pagos de hasta 365 días. ¿A cuántos días en total te pagarían?", None
                cambios["dias_avisados"] = base["dias_avisados"] + de_mas
            f = self.v.financiamiento(o, cambios)
        except FallaVecino as e:
            if e.codigo in (409, 422):
                self.e |= {"ultimo": [o, ""], "cambios": {}}
                sin_datos = f"No tengo los datos completos de {obras[o]} para comparar las salidas. Me faltan la cotización de factoring y la línea del banco."
                return f"{sin_datos} {aparte}".strip(), None
            raise
        self.e["cambios"], self.e["cambios_de"] = cambios, o
        aviso = next((a for a in avisos if a["obra_id"] == o and a["clave"].startswith("financiamiento/")), None)
        self.e["ultimo"] = [o, aviso["clave"]] if aviso else [o, ""]
        if not cambios and entender.solo_la_caja(entender.sin_obra(texto, obras[o])):
            if len(f["opciones"]) > 1:
                self.e["ofrece"] = "financiamiento"
            return dominio.solo_la_caja(f, obras[o], aparte)
        texto, tarjeta = dominio.financiamiento(f, cambios, base, obras[o] if len(obras) > 1 else None)
        texto = f"{texto} {aparte}".strip()
        return (f"{texto} Sumé {de_mas} a los {base['dias_avisados']} días que avisaron." if de_mas else texto), tarjeta

    def _cual(self, texto):
        """(el aviso, o None; qué preguntar). El que nombró; si no nombró ninguno, el último que se mostró."""
        semaforo = self.v.semaforo()
        avisos = dominio.con_nombre(self.v.avisos(), semaforo)
        obras, desconocida = entender.obras_de(texto, semaforo)
        if desconocida:
            return None, self._no_esta(desconocida, semaforo)
        ultimo = self._ultimo(avisos) if self.e.get("ajeno") != self.e["ultimo"] else None
        calzan = entender.avisos_nombrados(texto, dominio.abiertos(avisos), obras)
        if ultimo and (calzan is None or ultimo in calzan or (not calzan and not obras and entender.senala_aviso(texto))):
            return ultimo, None
        mios = [a for a in calzan or [] if dominio.puede_decidir(a)] or calzan or []
        actual = None if obras or self.e.get("ajeno") == self.e["ultimo"] else self._de_la_que_se_habla(semaforo)
        if actual and mios:
            if not (aca := [a for a in mios if a["obra_id"] == actual["obra_id"]]):  # «aprueba el factoring» no salta a otra obra
                return None, f"¿Cuál? En {actual['nombre']} no hay eso por decidir. En {mios[0]['obra']} sí: {dominio.hablado(mios[0]['titulo'])} Si es esa, nómbrame la obra."
            mios = aca
        if len(mios) == 1:
            return mios[0], None
        aqui = [o["obra_id"] for o in obras] or ([self.e["ultimo"][0]] if calzan is None and self.e["ultimo"] and not self.e["ultimo"][1] else [])
        donde = next((f" en {o['nombre']}" for o in semaforo if o["obra_id"] in aqui), "")
        opciones = [dominio.hablado(a["titulo"]) for a in mios or avisos if dominio.puede_decidir(a) and (not aqui or a["obra_id"] in aqui)]
        return None, f"¿Cuál? Por decidir{donde}: {' '.join(opciones)} Nómbrame una." if opciones else f"¿Cuál? No veo decisiones que te toquen{donde}."

    def _pedir_decision(self, tema, texto):
        if not entender.es_orden(texto):
            return "No registré nada. Si quieres decidir un aviso tal como está, dime «apruébalo» o «recházalo».", None
        a, duda = self._cual(texto)
        if a is None:
            return duda, None
        if not dominio.puede_decidir(a):
            sin_nombrar = entender.avisos_nombrados(texto, [a], entender.obras_de(texto, self.v.semaforo())[0]) is None
            if tema == "aprobar" and sin_nombrar and a["clave"].startswith("caja/") and (r := self._primero_las_salidas(a["obra_id"])):
                return r
            return dominio.no_le_toca(a), dominio.tarjeta_aviso(a)
        decision = "aprobado" if tema == "aprobar" else "rechazado"
        if decision == "aprobado" and (freno := self._mirar_plazo(a)[0]):
            return freno, None
        self.e["pendiente"] = {"obra_id": a["obra_id"], "clave": a["clave"], "huella": a["huella"], "decision": decision, "motivo": "",
                               "aviso": {"obra": a["obra"], "texto": a["texto"]}}
        if decision == "rechazado":
            return f"Vas a rechazar: {a['titulo']}. ¿Por qué? Así se corrige la regla.", dominio.tarjeta_aviso(a)
        correo = dominio.correo_de(a)
        llegada = [a["obra_id"], a["datos_al"], correo]  # otro correo del mismo día trae otra hora: hay que confirmarlo de nuevo
        if llegada in self.e.get("confirmados", []):
            correo = None
        self.e["pendiente"] |= {"correo": correo, "llegada": llegada}
        return self._confirmar(a, correo)

    def _mirar_plazo(self, a):
        """(por qué no se puede aprobar, o None; los días avisados que valen ahora). Se mira al pedir y otra vez al confirmar."""
        if not dominio.depende_del_pago(a):
            return None, None
        try:
            plazo = self.v.plazo(a["obra_id"])
            avisos = self._avisos()
        except FallaVecino:
            return "No pude comprobar a cuántos días avisaron que pagarán, así que no registré nada. Prueba de nuevo en un momento.", None
        a = next((x for x in avisos if (x["obra_id"], x["clave"]) == (a["obra_id"], a["clave"])), None)  # como está ahora
        if a and (dias := dominio.plazo_viejo(a, avisos, plazo)):
            return f"Llegó otro plazo ({dias} días) y todavía no lo he calculado. No apruebo con el anterior.", None
        return None, plazo and plazo["dias_avisados"]

    def _primero_las_salidas(self, obra):
        """Quiso aprobar sin haber visto las salidas: se las muestra y no registra nada. None si no le toca decidirlas."""
        if not any(a["obra_id"] == obra and dominio.es_financiamiento(a) and dominio.puede_decidir(a) for a in self._avisos()):
            return None
        self.e["ultimo"] = [obra, ""]
        texto, tarjeta = self._financiamiento("", sigue=True)
        return (f"Primero mira qué aprobarías. {texto}" if tarjeta else texto), tarjeta

    def _confirmar(self, a, correo):
        """A qué se dice «sí», en cinco frases cortas como máximo si es una salida. El resto del aviso va en la tarjeta."""
        salida = re.fullmatch(r"Si no aceptan un calendario de pago, ([^,.]+).*?\. Cuesta \$([\d.]+) en .*?(?:Al final de esos meses (todavía se deben .*))?", a["texto"], re.S)
        if salida:
            que = f"{salida[1].capitalize()} en {a['obra']}: {en_palabras(int(salida[2].replace('.', '')))}, solo si no aceptan un calendario de pago"
            que += f"; al final {dominio.hablado(salida[3]).rstrip('.')}" if salida[3] else ""
        else:
            que = f"Vas a aprobar esto en {a['obra']}. {dominio.hablado(a['texto']).rstrip('.')}"
        if self.e["cambios"] and self.e.get("cambios_de") == a["obra_id"] and a["clave"].startswith(("caja/", "financiamiento/")):
            que += f"; lo que probamos {dominio._minuscula(dominio._supuesto(self.e['cambios']))} no cambia el aviso"
        frases = [que + "."]
        if salida and "factoring" in salida[1]:
            frases += self._riesgos(a["obra_id"], salida[1])
        if correo:
            frases.append(f"Si dices sí, también confirmas el correo del {correo[-10:]}, que nadie ha confirmado.")
        borradores = " y te dejo los borradores" if dominio.es_financiamiento(a) else ""
        if ofrece := dominio.oferta(a):
            return " ".join([*frases, f"{ofrece}. Lo registro a tu nombre{borradores}, sin pagar nada: ¿confirmas?"]), dominio.tarjeta_aviso(a, confirmar="aprobado", motivo_rechazo="", correo=True)
        return " ".join([*frases, f"Lo registro a tu nombre{borradores}, sin enviar ni pagar nada: ¿confirmas?"]), dominio.tarjeta_aviso(a, confirmar="aprobado", motivo_rechazo="")

    def _riesgos(self, obra, salida):
        """Lo que puede salir mal con una salida que usa factoring, según el cálculo. Si no se pudo consultar, se avisa igual."""
        try:
            f = self.v.financiamiento(obra, {})
        except FallaVecino:
            f = {}
        frases = ["Si el cliente no paga, hay que devolver el adelanto."] if f.get("con_responsabilidad", True) else []
        if "línea" in salida and (not f or any("leer el contrato de la línea" in x for x in f.get("supuestos", []))):
            frases.append("No he visto el contrato de la línea: confirma con el banco que ceder facturas no la suspende.")
        return frases

    def _seguir_decision(self, texto):
        """None si el gerente cambió de tema: la decisión se suelta, no se toma."""
        p = self.e["pendiente"]
        pide_motivo = p["decision"] == "rechazado" and not p["motivo"]
        if entender.cancela(texto) if pide_motivo else entender.es_no(texto):
            self.e["pendiente"] = None
            return "Listo, no decidí nada. El aviso sigue pendiente.", None
        if pide_motivo:
            if entender.es_pregunta(texto) or entender.por_reglas(texto) == "respaldo" or self._cambia_de_obra(texto, p) or entender.pide_aprobar(texto) or (entender.tema_de(texto) == "aprobar" and entender.es_orden(texto)):  # cambió de idea o preguntó otra cosa: no es un motivo
                self.e["pendiente"] = None
                return None
            if entender.es_si(texto):
                return "Necesito el motivo para rechazarlo. ¿Por qué?", None
            p["motivo"] = texto.strip()[:400]
            a = next((x for x in self._avisos() if (x["obra_id"], x["clave"]) == (p["obra_id"], p["clave"])), None)
            if a and a["huella"] == p["huella"]:
                return dominio.pedir_confirmacion(a, "rechazado", p["motivo"])
            self.e["pendiente"] = None
            return "El aviso cambió mientras hablábamos. Revisémoslo de nuevo.", None
        if entender.es_si(texto) and "?" in texto or entender.es_casi_si(texto) and not entender.es_si(texto):
            return "Todavía no registré nada. Para confirmarlo, dime «sí, confirmo».", None
        self.e["pendiente"] = None
        if not entender.es_si(texto):
            if entender.por_reglas(texto) or entender.normal(texto).startswith("y ") or self._solo_nombra(texto):
                return None
            return "No te entendí, así que no registré nada. Si quieres decidirlo, dime «apruébalo» o «recházalo».", None
        if entender.contradice(texto, p["decision"]):
            return f"Te pregunté si {'aprobabas' if p['decision'] == 'aprobado' else 'rechazabas'} y me dijiste lo contrario, así que no registré nada. Dime «apruébalo» o «recházalo».", None
        freno, dias = self._mirar_plazo(p) if p["decision"] == "aprobado" else (None, None)
        if freno:
            return freno, None
        try:
            correo = p.get("correo")
            motivo = f"Confirma el dato del {correo}{f': pago a {dias} días' if dias else ''}" if correo else p["motivo"]  # así queda en el registro
            salida = self.v.decidir({**{k: v for k, v in p.items() if k not in ("mensaje", "aviso", "correo", "llegada")}, "motivo": motivo})
        except FallaVecino as e:
            if e.codigo in (403, 404, 409):
                return "No quedó registrado: el aviso cambió, ya se decidió o no te toca. Revisémoslo de nuevo.", None
            return "No pude confirmar si quedó registrado. Mira el aviso antes de repetirlo.", None
        if correo:
            self.e["confirmados"] = [*self.e.get("confirmados", []), p["llegada"]]
        salida = (salida or {}).get("correo")
        frase, dato = dominio.contar_correo(salida)
        nada = f"{frase} No pagué nada." if frase else "No envié ni pagué nada."
        if not dominio.es_financiamiento(p):
            return f"Quedó {p['decision']} y registrado. {nada}", dominio.con_correo(None, dato)
        guardados = {k: v for k, v in self.e.get("borradores", {}).items() if k != p["obra_id"]}  # lo último aprobado queda al final
        if p["decision"] == "rechazado":
            self.e["borradores"] = guardados
            return "Quedó rechazado y registrado. No envié ni pagué nada.", None
        self.e["borradores"] = {**guardados, p["obra_id"]: {**p["aviso"], "datos": None}}
        falla = self._preparar_borradores(p["obra_id"])
        if falla:
            return f"Quedó aprobado y registrado. {falla} {nada}", dominio.con_correo(None, dato)
        return dominio.borradores_listos(self.e["borradores"][p["obra_id"]], recien=True, correo=salida)

    def _cambia_de_obra(self, texto, p):
        """«y Edificio Norte», sin signos, mientras se espera el motivo de un rechazo."""
        suyas, otra = entender.obras_de(texto, self.v.semaforo())
        if (o := self._solo_nombra(texto)) and o["obra_id"] != p["obra_id"]:
            return True
        return entender.normal(texto).startswith("y ") and len(texto.split()) <= 6 and bool(otra or any(o["obra_id"] != p["obra_id"] for o in suyas))

    def _preparar_borradores(self, obra):
        """Pide el cálculo de nuevo, sin los supuestos que probó el gerente. Devuelve por qué no se pudo, o None."""
        b = self.e["borradores"][obra]
        try:
            f = self.v.financiamiento(obra, {})
            if not borradores.corresponde(b, f):
                return "No preparé los borradores, porque el cálculo cambió después de ese aviso. Pregúntame de nuevo cómo financiarte."
            b["datos"], b["dias"] = borradores.preparar(b["obra"], f), f["dias_avisados"]
        except (FallaVecino, LookupError, TypeError, ValueError):
            return "No pude preparar los borradores, porque el cálculo no respondió bien. Dime «muéstrame los borradores» y lo intento de nuevo."

    def _mostrar_borradores(self, texto):
        """Los mismos que ya preparó, si siguen al día. No decide nada."""
        hechos = self.e.get("borradores", {})
        una, desconocida = self._obra(texto, self.v.semaforo()) if hechos else (None, None)
        if una and una["obra_id"] not in hechos:
            desconocida = una["nombre"]
        if desconocida or not hechos:
            return f"No tengo borradores{f' de {desconocida}' if desconocida else ''}. Los preparo cuando apruebas cómo financiar una obra.", None
        if not una and (actual := self._de_la_que_se_habla(self.v.semaforo())) and actual["obra_id"] not in hechos:
            otras = dominio.lista([b["obra"] for b in hechos.values()])
            return f"No tengo borradores de {actual['nombre']}. Sí de {otras}: nómbrame la obra y te los muestro.", None
        obra = una["obra_id"] if una else self.e["ultimo"][0] if self.e["ultimo"] and self.e["ultimo"][0] in hechos else list(hechos)[-1]
        b = hechos[obra]
        if b["datos"] is None:
            falla = self._preparar_borradores(obra)
            return (falla, None) if falla else dominio.borradores_listos(b)
        try:
            f = self.v.financiamiento(obra, {})
            viejo = f"llegó otro plazo ({f['dias_avisados']} días)" if f["dias_avisados"] != b.get("dias") else None if borradores.corresponde(b, f) else "cambió el cálculo"
        except (FallaVecino, LookupError, TypeError, ValueError):
            respuesta, tarjeta = dominio.borradores_listos(b)
            return f"Ojo: no pude comprobar si siguen al día. {respuesta}", tarjeta
        if viejo:
            self.e["ultimo"], self.e["ofrece"] = [obra, ""], "financiamiento"
            return f"Ojo: {viejo}. Estos borradores quedaron viejos, así que no los uses. ¿Vemos de nuevo las salidas de {b['obra']}?", None
        return dominio.borradores_listos(b)
