import tempfile
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from app import main
from app.memoria import Memoria


class Votos(unittest.TestCase):
    def setUp(self):
        self.ruta = self.enterContext(tempfile.TemporaryDirectory()) + "/chat.sqlite"
        self.enterContext(patch.object(main, "memoria", Memoria(self.ruta)))
        self.addCleanup(lambda: main.memoria._con.close())

    def test_aislamiento_reinicio_cambio_y_retiro(self):
        hilo = "empresa/uno"
        m = main.memoria
        gerente = m.anotar(hilo, "gerente", "pregunta")
        respuesta = m.anotar(hilo, "asistente", "respuesta")
        def votar(voto, cuenta="empresa/uno", obra=None, mensaje=respuesta):
            v = main.Valoracion(mensaje_id=mensaje["id"], obra_id=obra, voto=voto)
            return main.valorar(v, "empresa", cuenta)
        for intento in [dict(cuenta="empresa/dos"), dict(obra="otra"), dict(mensaje=gerente)]:
            with self.assertRaises(HTTPException):
                votar("si", **intento)
        votar("no")
        m._con.close()
        main.memoria = Memoria(self.ruta)
        self.assertEqual(main.memoria.mensajes(hilo)[-1]["voto"], "no")
        main.valorar(main.Valoracion(mensaje_id=respuesta["id"], voto="no", comentario=" Faltó el monto "), "empresa", hilo)
        self.assertEqual(main.memoria.mensajes(hilo)[-1]["comentario"], "Faltó el monto")
        votar("si")
        votar(None)
        self.assertNotIn("voto", main.memoria.mensajes(hilo)[-1])
