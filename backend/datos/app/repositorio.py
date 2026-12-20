"""Puerto de datos. Hoy lee casos inventados en JSON; para Postgres se cambia solo esta clase.

ejemplos/<empresa>/<obra>/<tema>.json = {"actualizado", "datos", "respaldos": {ref: {valor, documento}}}
"""
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[3]
CON_PAGO = ("caja", "financiamiento")
NOMBRE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")


class NoExiste(LookupError):
    """La obra no existe para esa empresa. No se dice si existe para otra."""


class SinPago(ValueError):
    """La obra no tiene un plan de caja donde anotar el aviso."""


class Mejora(ValueError):
    """El aviso dice que pagarán antes. Una mejora sin confirmar daría una calma falsa: no se guarda."""


class CasosJson:
    def __init__(self, carpeta, guardados=None):
        self._carpeta, self._guardados = Path(carpeta), guardados and Path(guardados)
        # (empresa, obra) -> último aviso de pago. Vive en memoria, o en `guardados` si se da esa ruta: los ejemplos no se tocan
        self._avisos = {tuple(k.split("/")): v for k, v in json.loads(self._guardados.read_text(encoding="utf-8")).items()} if guardados and self._guardados.exists() else {}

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
        t = json.loads(archivo.read_text(encoding="utf-8"), object_hook=self._traer)
        aviso = self._avisos.get((tenant, obra))
        if aviso and tema in CON_PAGO and "pago" in t["datos"]:
            t["actualizado"] = aviso["actualizado"]
            t["datos"]["pago"] |= {"dias_avisados": aviso["dias_avisados"], "fecha_aviso": aviso["fecha_aviso"]}
            t["respaldos"][f"{tema}/pago/dias_avisados"] = {"valor": aviso["dias_avisados"], "documento": aviso["documento"]}
        return t

    def avisar_pago(self, tenant, obra, dias_avisados, fecha_aviso, documento):
        """Reemplaza el aviso anterior en los temas que lo usan. Lo pactado no cambia: eso lo dice el contrato."""
        pago = (self.tema(tenant, obra, "caja")[1] or {}).get("pago")
        if pago is None:
            raise SinPago("La obra no tiene un pago que actualizar")
        if dias_avisados < pago["dias_avisados"]:
            raise Mejora("Una persona debe confirmar que pagarán antes")
        self._avisos[tenant, obra] = {"dias_avisados": dias_avisados, "fecha_aviso": fecha_aviso.isoformat(), "documento": documento,
                                      "actualizado": datetime.now(ZoneInfo("America/Santiago")).isoformat(timespec="seconds")}
        if self._guardados:
            nuevo = self._guardados.with_suffix(".nuevo")
            nuevo.write_text(json.dumps({"/".join(k): v for k, v in self._avisos.items()}, ensure_ascii=False), encoding="utf-8")
            nuevo.replace(self._guardados)  # aparece entero o no aparece

    def plazo_vigente(self, tenant, obra):
        """{dias_avisados, fecha_aviso, actualizado}. `actualizado` es None si no ha llegado ningún aviso nuevo. None si la obra no tiene un pago."""
        pago = (self.tema(tenant, obra, "caja")[1] or {}).get("pago")
        return pago and {**{k: pago[k] for k in ("dias_avisados", "fecha_aviso")}, "actualizado": self._avisos.get((tenant, obra), {}).get("actualizado")}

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

    def versionada(self, tenant, obra):
        """Sus documentos viven en el registro de versiones y no en estos archivos."""
        archivo = self._obra(tenant, obra) / "obra.json"
        return archivo.is_file() and json.loads(archivo.read_text(encoding="utf-8")).get("versionada") is True

    def rut(self, tenant):
        archivo = self._carpeta / tenant / "empresa.json"
        return json.loads(archivo.read_text(encoding="utf-8"))["rut"] if NOMBRE.fullmatch(tenant) and archivo.is_file() else None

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
