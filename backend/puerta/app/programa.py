"""La revisión diaria del correo: la persona elige la hora y el agente la hace solo, aunque nadie tenga la pantalla abierta.

En la demo el buzón no está conectado a una casilla: lo que encuentra al revisar es el correo inventado. La hora vive en memoria."""
import logging
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from bunker_shared.contratos import Base
from pydantic import Field

CHILE = ZoneInfo("America/Santiago")


class Programa(Base):
    activo: bool
    hora: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class Diario:
    def __init__(self, revisar):
        self._revisar, self._candado, self._trabajo = revisar, threading.Lock(), threading.Lock()
        self._activo, self._hora, self._hecha, self._ultima, self._fallo = True, "18:00", None, None, False

    def ver(self):
        with self._candado:
            return {"activo": self._activo, "hora": self._hora, "ultima": self._ultima, "fallo": self._fallo, "revisando": self._trabajo.locked()}

    def guardar(self, p):
        with self._candado:
            if p.hora != self._hora:
                self._hecha = None  # si cambia la hora, hoy todavía puede tocar
            self._activo, self._hora = p.activo, p.hora
        return self.ver()

    def ahora(self):
        """Revisa una vez. Si ya hay una revisión en curso, no la repite."""
        if not self._trabajo.acquire(blocking=False):
            return
        fallo = False
        try:
            self._revisar()
        except Exception:  # que falle una revisión no detiene las de los próximos días
            logging.exception("No se pudo revisar el correo")
            fallo = True
        finally:
            with self._candado:
                self._ultima, self._fallo = datetime.now(CHILE).isoformat(timespec="seconds"), fallo
            self._trabajo.release()

    def toca(self, cuando):
        with self._candado:
            if not self._activo or cuando.strftime("%H:%M") != self._hora or self._hecha == cuando.date():
                return False
            self._hecha = cuando.date()
            return True

    def partir(self):
        def vigilar():
            while True:
                if self.toca(datetime.now(CHILE)):
                    self.ahora()
                time.sleep(2)
        threading.Thread(target=vigilar, daemon=True, name="correo-diario").start()
