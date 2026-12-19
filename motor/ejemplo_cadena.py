"""Caso sintético en CLP. No corresponde al Edificio T3."""
import json
from cadena import ROLES, consultar


def ejemplo():
    datos = dict(corte="2027-01-01", fin="2027-01-31", version="ejemplo-1", actores={}, obligaciones=[])
    for rol, saldo, tipo, monto, dia in zip(ROLES, (100, 20, 10),
            ("escritura", "obra", "remuneraciones"), (100, -10, -60), (20, 5, 10)):
        comunes = dict(corte=datos["corte"], cuenta=rol, moneda="CLP")
        doc = dict(id=tipo, tipo=tipo, total_clp=abs(monto)*10**6, liquidado_clp=0,
                   sentido="ingreso" if monto > 0 else "egreso", fecha_prevista=f"2027-01-{dia:02}")
        datos["actores"][rol] = dict(banco=dict(comunes, saldo_disponible_clp=saldo*10**6),
                                     erp=dict(comunes, documentos=[doc]))
    for i, monto in enumerate((100, 60)):
        datos["obligaciones"].append(dict(id=f"EP{i+1}", de=ROLES[i], a=ROLES[i+1],
            total_clp=monto*10**6, liquidado_clp=0, vence="2027-01-06", prevista="2027-01-06"))
    return datos


if __name__ == "__main__":
    for limite in ([], ["constructora"]):
        for rol in ROLES:
            r = consultar(ejemplo, rol, {"EP1": "2027-01-20"}, limite)
            print(json.dumps([limite, rol, r["cambio_brecha_clp"], r["proyeccion"]["pagos"]]))
