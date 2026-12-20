import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import levantar as app


class Revision(unittest.TestCase):
    def test_configuracion(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(app.intervalo_revision(), 0)
            self.assertEqual(app.intervalo_revision(demo=True), 60)
            with patch.dict(os.environ, BUNKER_EMPRESA=app.ESTATAL):
                self.assertEqual(app.intervalo_revision(demo=True), 300)
            os.environ["BUNKER_REVISION_SEGUNDOS"] = "0"
            self.assertEqual(app.intervalo_revision(demo=True), 0)
            for valor in ("-1", "59", "86401", "dos"):
                os.environ["BUNKER_REVISION_SEGUNDOS"] = valor
                with self.assertRaises(ValueError):
                    app.intervalo_revision()
            os.environ["BUNKER_REVISION_SEGUNDOS"] = "300"
            self.assertEqual(app.intervalo_revision(), 300)

    def test_sin_reloj(self):
        backend = Mock()
        with patch.object(app.time, "sleep", side_effect=[None, KeyboardInterrupt]):
            app.quedar(backend)
        backend.revisar.assert_not_called()
        backend.conversacion.assert_not_called()

    def test_dos_ciclos_con_falla_y_recuperacion(self):
        backend = Mock()
        ok = dict(sin_revisar={}, sin_conectar=[], escalados=[], avisos=[])
        backend.revisar.side_effect = [app.FallaVecino("datos", "sin respuesta")] + [ok] * 5
        with patch.object(app.time, "sleep", side_effect=[None, None, KeyboardInterrupt]) as dormir, patch("builtins.print"):
            app.quedar(backend, 300)
        self.assertEqual(backend.conversacion.call_count, 2)
        self.assertEqual(dormir.call_args_list, [call(300)] * 3)
        self.assertEqual(backend.revisar.call_args_list,
                         [call(obra=o, disparador="diario") for o in app.OBRAS_PANTALLA] * 2)

    @patch.dict(os.environ, BUNKER_REVISION_SEGUNDOS="60")
    @patch("levantar.signal.signal")
    @patch("levantar.Backend")
    @patch("levantar.quedar")
    def test_reloj_real_sin_adelantar_cinco_horas(self, quedar, clase, signal):
        b = clase.return_value.__enter__.return_value
        b.revisar.side_effect = app.FallaVecino("datos", "sin respuesta")
        app.con_pantalla()
        b.escalar.assert_not_called()
        self.assertEqual(b.revisar.call_count, 3)
        quedar.assert_called_once_with(b, 60, app.OBRAS_PANTALLA)
