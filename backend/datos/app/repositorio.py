"""Puerto de datos. Hoy lee casos inventados en JSON; para Postgres se cambia solo esta clase.

ejemplos/<empresa>/<obra>/<tema>.json = {"actualizado", "datos", "respaldos": {ref: {valor, documento}}}
"""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
NOMBRE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")


class NoExiste(LookupError):
    """La obra no existe para esa empresa. No se dice si existe para otra."""


class CasosJson:
    def __init__(self, carpeta):
        self._carpeta = Path(carpeta)

    def _obra(self, tenant, obra):
        if not all(NOMBRE.fullmatch(x) for x in (tenant, obra)) or not (self._carpeta / tenant / obra).is_dir():
            raise NoExiste("No existe esa obra")
        return self._carpeta / tenant / obra

    def exigir(self, tenant, obra):
        self._obra(tenant, obra)

    def _leer(self, tenant, obra, tema):
        archivo = self._obra(tenant, obra) / f"{tema}.json"
        if not NOMBRE.fullmatch(tema) or not archivo.is_file():
            return {"actualizado": None, "datos": None, "respaldos": {}}
        return json.loads(archivo.read_text(encoding="utf-8"), object_hook=self._traer)

    @staticmethod
    def _traer(d):
        """{"proyecto_del_edificio": "constructora"} trae la obra de la demo, sin copiar sus cifras aquí."""
        if set(d) != {"proyecto_del_edificio"}:
            return d
        obras = json.loads((RAIZ / "datos" / "edificio-api.json").read_text(encoding="utf-8"))
        return next(o for o in obras if o["rol"] == d["proyecto_del_edificio"])

    def ficha(self, tenant, obra):
        """Nombre y tipo de obra. Sin ficha, el nombre es su id y el tipo no se sabe."""
        archivo = self._obra(tenant, obra) / "obra.json"
        f = json.loads(archivo.read_text(encoding="utf-8")) if archivo.is_file() else {}
        return {"obra_id": obra, "nombre": f.get("nombre", obra), "tipo": f.get("tipo")}

    def obras(self, tenant):
        carpeta = self._carpeta / tenant
        if not NOMBRE.fullmatch(tenant) or not carpeta.is_dir():
            return []
        return [self.ficha(tenant, o.name) for o in sorted(carpeta.iterdir()) if o.is_dir() and NOMBRE.fullmatch(o.name)]

    def tema(self, tenant, obra, tema):
        t = self._leer(tenant, obra, tema)
        return t["actualizado"], t["datos"]

    def respaldo(self, tenant, obra, ref):
        """Segunda fuente de un dato, distinta de la que leyó el agente. None si no hay. `ref` parte con el tema."""
        return self._leer(tenant, obra, ref.split("/")[0])["respaldos"].get(ref)
