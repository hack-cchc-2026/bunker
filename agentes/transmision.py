"""Herramienta local para el agente. El anfitrión fija las fuentes y el rol."""
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "motor"))
from cadena import consultar, ROLES

PRIORIDAD = {
    "inmobiliaria": ("Escrituras y pagos de obra", "Revisar desembolsos y fechas de escritura"),
    "constructora": ("Descalce de cobros y subcontratos", "Comparar anticipo y financiamiento puente"),
    "contratista": ("Cobranza y remuneraciones", "Confirmar abonos antes del pago de remuneraciones"),
}


class Transmision:
    """Una instancia por cadena y rol. Solo se conserva la última lectura válida en memoria."""
    def __init__(self, leer, rol):
        if rol not in ROLES:
            raise ValueError("Rol inválido")
        self._leer, self._rol, self._ultima = leer, rol, None

    def revisar(self, cambios=None, limitados=()):
        datos = deepcopy(self._leer())
        if not datos["version"]:
            raise ValueError("Falta la versión de origen")
        anterior = self._ultima
        if anterior:
            if datos["corte"] < anterior["corte"]:
                raise ValueError("Corte antiguo")
            if datos["version"] == anterior["version"] and datos != anterior:
                raise ValueError("El origen cambió sin actualizar su versión")
        resultado = consultar(lambda: datos, self._rol, cambios, limitados)
        vista = resultado["proyeccion"]
        titulo, accion = PRIORIDAD[self._rol]
        resultado["panel"] = dict(titulo=titulo, revision=accion,
            abonos_clp=sum(x["monto_clp"] for x in vista["pagos"] if x["monto_clp"] > 0),
            desembolsos_clp=-sum(x["monto_clp"] for x in vista["pagos"] if x["monto_clp"] < 0),
            alerta=bool(vista["brecha_clp"] or vista["por_pagar_vencido_clp"]
                        or vista["por_cobrar_vencido_clp"] or any(p["atraso_dias"] for p in vista["pagos"])))
        resultado["version_anterior"] = anterior["version"] if anterior else None
        self._ultima = datos
        return resultado


if __name__ == "__main__":
    import argparse
    import json
    from ejemplo_cadena import ejemplo

    parser = argparse.ArgumentParser(description="Consulta local por rol. Sin archivo usa el caso sintético.")
    parser.add_argument("rol", choices=ROLES)
    parser.add_argument("--archivo", type=Path)
    parser.add_argument("--fechas", type=json.loads, default={})
    parser.add_argument("--limitar", nargs="*", choices=ROLES[:2], default=[])
    args = parser.parse_args()
    lector = (lambda: json.loads(args.archivo.read_text())) if args.archivo else ejemplo
    print(json.dumps(Transmision(lector, args.rol).revisar(args.fechas, args.limitar), ensure_ascii=False))
