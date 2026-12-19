"""Deja como al inicio las dos empresas INVENTADAS de la prueba con login: obras, cobros y usuarios. Se puede repetir.

  BUNKER_DB="dbname=bunker_voz" python empresas_demo.py            carga las dos empresas
  BUNKER_DB="dbname=bunker_voz" python empresas_demo.py --cifras   solo muestra lo que debe salir de cada una

La primera empresa usa el edificio de siempre. La segunda es otro edificio: cambian el contrato, el anticipo, los costos y
la caja, y todo lo calcula el mismo modelo. Las claves se crean al azar una vez y quedan en un archivo fuera del repo.
"""
import json
import os
import secrets
import sys
from collections import defaultdict
from pathlib import Path

import datos

RAIZ = datos.AQUI.parent
for carpeta in ("modelo", "motor", "agentes"):
    sys.path.insert(0, str(RAIZ / carpeta))

CLAVES = Path(os.environ.get("BUNKER_USUARIOS", "~/.config/hack/bunker-voz-usuarios.json")).expanduser()
EMPRESAS = {
    "rocanorte": {"nombre": "Constructora Rocanorte", "obra": "edificio-t3",
                "usuarios": [("Ana Rojas", "ana", "aprueba"), ("Luis Vera", "luis", "propone"), ("Marta Soto", "marta", "ve")]},
    "montelar": {"nombre": "Constructora Montelar", "obra": "edificio-arrayan",
              "usuarios": [("Pedro Lagos", "pedro", "aprueba"), ("Carla Muñoz", "carla", "propone"), ("Jorge Díaz", "jorge", "ve")]},
}
# Todo inventado, como el edificio de siempre. Lo que no está aquí es igual en los dos.
ARRAYAN = {"unidades": 36, "terreno_uf": 31500, "proyectos_uf": 3600, "preventa": 11, "velocidad": 1.2, "admin_uf": 160, "aporte_uf": 57600,
           "contrato_uf": 67500, "anticipo": 15, "caja_constructora_uf": 3000, "caja_contratista_uf": 1200,
           "p_generales": 11, "p_electrico": 8, "p_hormigon": 12, "p_terminaciones": 11}
PALABRAS = ("arena barco cobre disco faro globo hielo isla jardin lapiz mapa nube olivo piedra queso raiz sol torre uva viento "
            "bosque campo dado espejo fuego grano hoja iman lago metal nido oro puente rio silla taza valle yeso zorro luna").split()


def edificio_de_siempre():
    obras = json.loads((RAIZ / "datos" / "edificio-api.json").read_text(encoding="utf-8"))
    return [p for p in obras if p["id"] in datos.DEMO]


def edificio_arrayan():
    """Mismas partidas y mismo formato que el edificio de siempre, con los montos que calcula el modelo para este."""
    from edificio import simular
    from parametros import HOY
    sim = simular(base={**HOY, **ARRAYAN})
    salida = []
    for molde in edificio_de_siempre():
        montos = defaultdict(lambda: defaultdict(float))
        for mes, paga, recibe, concepto, x in sim["pagos"]:
            if molde["rol"] in (paga, recibe):
                montos[concepto, "ingreso" if recibe == molde["rol"] else "egreso"][mes] += x
        partidas = [{**x, "flujo": [{"mes": m, "proyectado": round(v, 2), "real": round(v, 2) if m <= molde["mes_actual"] else None}
                                    for m, v in sorted(montos.pop((x["nombre"], x["sentido"])).items())]} for x in molde["partidas"]]
        if montos:
            raise ValueError(f"El modelo trae pagos sin partida: {sorted(montos)}")
        salida.append({**molde, "id": f"edificio-arrayan-{molde['rol']}", "nombre": "Edificio Arrayán",
                       "caja_inicial": round(sim["caja_inicial"][molde["rol"]], 2), "partidas": partidas,
                       "nota": "Edificio ficticio. Supuestos sin validar con mentores. Montos en millones de pesos, con IVA."})
    return salida


def obras():
    return {"rocanorte": edificio_de_siempre(), "montelar": edificio_arrayan()}


def en_motor(p):
    """Del archivo al formato que entrega la base: el flujo va por mes."""
    return {**p, "partidas": [{**x, "flujo": {f["mes"]: f for f in x["flujo"]}} for x in p["partidas"]]}


def consejo(empresa, dias=75):
    """Lo que el Consejero responde en esa empresa si la inmobiliaria paga a tantos días."""
    import acciones
    constructora, contratista = map(en_motor, obras()[empresa])
    return acciones.comparar(constructora, {"dias_pactados": 30, "dias_pago": dias}, contratista,
                             {"compra_partida": datos.COBRO_DEMO["compra_partida"]})


def claves():
    """Correo y clave de cada persona. Si el archivo ya existe, se conservan las mismas."""
    guardadas = json.loads(CLAVES.read_text(encoding="utf-8")) if CLAVES.exists() else {}
    for empresa, e in EMPRESAS.items():
        for persona, corto, rol in e["usuarios"]:
            correo = f"{corto}@{empresa}.example"
            clave = guardadas.get(correo, {}).get("clave") or "-".join(secrets.choice(PALABRAS) for _ in range(3)) + f"-{secrets.randbelow(90) + 10}"
            guardadas[correo] = {"persona": persona, "rol": rol, "empresa": empresa, "clave": clave}
    CLAVES.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(CLAVES, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(guardadas, f, ensure_ascii=False, indent=1)
    CLAVES.chmod(0o600)
    return guardadas


def exigir_otra_base(con):
    if con.info.dbname == "hackcchc":
        sys.exit("Esa es la base de la demo: esto borraría sus avisos. Usa otra en BUNKER_DB.")


def cargar(con):
    """Borra y vuelve a cargar solo las obras de las dos empresas. Las personas conservan su clave."""
    import sesiones
    personas = claves()
    for empresa, e in EMPRESAS.items():
        constructora, contratista = obras()[empresa]
        datos.cargar(con, [constructora, contratista])
        sesiones.crear_empresa(con, empresa, e["nombre"])
        for p in (constructora, contratista):
            sesiones.asignar(con, p["id"], empresa)
        datos.anotar_cobro_demo(con, constructora, contratista["id"])
        for correo, u in personas.items():
            if u["empresa"] == empresa:
                sesiones.crear_usuario(con, correo, u["clave"], u["persona"], u["rol"], empresa)


def tabla():
    """Las cifras esperadas, en el formato de docs/dos-empresas.md."""
    plata = lambda n: f"{'−' if round(n) < 0 else ''}${abs(round(n))} millones"
    casos = {e: {d: consejo(e, d) for d in (45, 60, 75, 90)} for e in EMPRESAS}
    opcion = lambda e, id: next(o for o in casos[e][75]["opciones"] if o["id"] == id)
    filas = [("Obra", lambda e: obras()[e][0]["nombre"]),
             ("Peor mes si pagan a 30 días", lambda e: "{}, {}".format(plata(casos[e][75]["antes"]["saldo_peor"]), casos[e][75]["antes"]["mes_peor"]))]
    for d in (45, 60, 75, 90):
        filas.append((f"Peor mes si pagan a {d} días", lambda e, d=d: "{}, {}".format(plata(casos[e][d]["sin_actuar"]["saldo_peor"]), casos[e][d]["sin_actuar"]["mes_peor"])))
    filas += [("A 75 días, sin caja desde", lambda e: casos[e][75]["sin_actuar"]["sin_caja"]),
              ("Salida que recomienda a 75 días", lambda e: "{}, a {} días como máximo".format(opcion(e, casos[e][75]["recomendada"])["nombre"], opcion(e, "calendario")["datos"]["dias_pago"])),
              ("Peor mes con esa salida", lambda e: plata(opcion(e, "calendario")["constructora"]["saldo_peor"])),
              ("Línea de crédito que haría falta", lambda e: "{}, con un costo de {}".format(plata(opcion(e, "linea")["datos"]["monto"]), plata(opcion(e, "linea")["costo"]))),
              ("Estado de pago 10, pendiente", lambda e: plata(next(f["proyectado"] for x in obras()[e][0]["partidas"] if x["id"] == datos.COBRO_DEMO["partida"] for f in x["flujo"] if f["mes"] == 10)))]
    return "\n".join(["| | " + " | ".join(e["nombre"] for e in EMPRESAS.values()) + " |", "|---|" + "---|" * len(EMPRESAS)]
                     + [f"| {n} | " + " | ".join(f(e) for e in EMPRESAS) + " |" for n, f in filas])


if __name__ == "__main__":
    if sys.argv[1:] == ["--cifras"]:
        print(tabla())
    elif sys.argv[1:] or not datos.DSN:
        sys.exit(__doc__ + "\nFalta decir la base en BUNKER_DB: así no se toca por error la de la demo.")
    else:
        with datos.conectar() as con:
            exigir_otra_base(con)
            datos.crear_tablas(con)
            cargar(con)
        print(f"Cargadas: {', '.join(e['nombre'] for e in EMPRESAS.values())}. Correos y claves en {CLAVES}")
