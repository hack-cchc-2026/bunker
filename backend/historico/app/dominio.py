"""Mira todas las versiones de una obra: qué cambió, qué no calza y de dónde sale cada número. No corrige nada."""
from collections import defaultdict

DOCUMENTO_DE = {"planificacion": "gantt", "contratos": "contrato", "costos": "presupuesto", "configuracion": "configuracion", "anexo": "anexo"}  # a qué documento pertenece cada referencia
UNICOS = ("contrato", "gantt", "flujo_caja", "presupuesto", "configuracion", "pronostico")  # puede haber varios anexos y varios respaldos


def etiqueta(v):
    return f"{v['nombre']} v{v['version']}" if v["tipo"] == "pronostico" else f"{v['tipo']} {v['nombre']} v{v['version']}"


def cambios(versiones, estados):
    """Un evento por cada cambio de estado: qué, quién, cuándo y de qué versión a cuál."""
    por_id = {v["id"]: v for v in versiones}
    eventos = []
    for e in estados:
        v = por_id[e["version_id"]]
        de = [etiqueta(por_id[i]) for i in v["reemplaza_a"]]
        eventos.append({"clave": f"cambio/{e['n']}", "que": e["que"], "detalle": e["motivo"][:600], "quien": e["quien"], "cuando": e["cuando"],
                        "de_version": ", ".join(de) or None if e["que"] != "reemplazada" else etiqueta(v), "a_version": etiqueta(v) if e["que"] != "reemplazada" else None})
    return eventos


def inconsistencias(versiones):
    """{clave: detalle}. Se reportan al supervisor y a una persona; aquí no se elige cuál vale."""
    vigentes, por_id = [v for v in versiones if v["estado"] == "vigente"], {v["id"]: v for v in versiones}
    salida, por_tipo, por_huella = {}, defaultdict(list), defaultdict(set)
    for v in vigentes:
        por_tipo[v["tipo"]].append(v)
    for tipo in UNICOS:
        if len(por_tipo[tipo]) > 1:
            salida[f"alerta/dos_vigentes/{tipo}"] = f"Hay {len(por_tipo[tipo])} documentos vigentes de tipo {tipo}: {', '.join(v['nombre'] for v in por_tipo[tipo])}"
    for a in por_tipo["anexo"]:
        if (c := por_id.get(a["anexo_de"])) and c["estado"] == "reemplazado":
            salida[f"alerta/anexo_sin_contrato/{a['id']}"] = f"{a['nombre']} sigue vigente, pero su contrato ({etiqueta(c)}) fue reemplazado"
    for v in versiones:
        if v["tipo"] != "pronostico" and v["estado"] != "reemplazado":
            por_huella[v["hash_contenido"]].add(v["nombre"])
    for h, nombres in por_huella.items():
        if len(nombres) > 1:
            salida[f"alerta/misma_huella/{h[:16]}"] = f"Es el mismo contenido con distinto nombre: {', '.join(sorted(nombres))}"
    for v in danadas(versiones):
        salida[f"alerta/danado/{v['id']}"] = f"El contenido de {v['documento']}, {v['estado']}, {v['problema']}"
    return salida


def danadas(versiones):
    """Versiones que no se pueden leer. Las demás siguen sirviendo."""
    return [{"id": v["id"], "documento": etiqueta(v), "estado": v["estado"], "problema": v["danado"]} for v in versiones if v["danado"]]


def al_dia(versiones):
    """Si ya se calculó con los documentos que hoy valen, aunque el resultado espere a una persona o ella lo haya rechazado. La caja no cuenta: no entra en este cálculo."""
    hoy = {v["id"] for v in versiones if v["estado"] == "vigente" and v["tipo"] not in ("pronostico", "sin_leer", "flujo_caja")}
    tipo = {v["id"]: v["tipo"] for v in versiones}
    return not hoy or any(hoy == {i for i in v["calculado_con"] if tipo[i] != "flujo_caja"} for v in versiones
                          if v["tipo"] == "pronostico" and (v["estado"] != "reemplazado" or v["ultimo_cambio"] == "rechazada"))


def eventos_de_alertas(encontradas, anotados, ahora):
    """Abre las nuevas y cierra las que ya no están. Lo último anotado con una clave dice si sigue abierta."""
    ultimo = {e["clave"]: e for e in anotados if e["clave"].startswith("alerta/")}
    nuevo = lambda clave, que, detalle: {"clave": clave, "que": que, "detalle": detalle[:600], "quien": "historico", "cuando": ahora}
    return [nuevo(c, "alerta", d) for c, d in encontradas.items()] + [nuevo(c, "resuelta", e["detalle"]) for c, e in ultimo.items() if e["que"] == "alerta" and c not in encontradas]


def linea(versiones, estados):
    """Una fila por versión del pronóstico, de la primera a la última."""
    suyos = defaultdict(list)
    for e in estados:
        suyos[e["version_id"]].append({k: e[k] for k in ("que", "quien", "cuando", "motivo")})
    return [{"id": v["id"], "version": v["version"], "estado": v["estado"], "creada": v["creada"], "confianza": v["confianza"], "comprobacion": v["contenido"]["comprobacion"]["resultado"], "motivos": v["contenido"]["motivos"],
             **{k: v["contenido"]["calculo"][k] for k in ("medido_el", "termino_programado", "termino_estimado", "desvio_dias", "fecha_comprometida", "dias_con_multa", "costo_uf", "valor_ganado", "accion")},
             "documentos": {n: d["version"] for n, d in v["contenido"]["documentos"].items()}, "cambios": suyos[v["id"]]} for v in versiones if v["tipo"] == "pronostico" and not v["danado"]]


def traza(versiones, version_id):
    """Cada número del pronóstico, con su fórmula, los datos que usó y el documento exacto (versión y huella) de donde salieron."""
    v = next((v for v in versiones if v["id"] == version_id and v["tipo"] == "pronostico"), None)
    if v is None:
        raise LookupError("No existe ese pronóstico")
    if v["danado"]:
        raise LookupError(f"No se puede mostrar de dónde sale: el contenido de ese pronóstico {v['danado']}")
    documentos, externos = v["contenido"]["documentos"], {e["id"]: e for e in v["contenido"]["externos"]}
    por_id = {x["id"]: x for x in versiones}

    def origen(ref):
        tema, resto = ref.split("/", 1)
        if tema == "economia":
            e = externos[resto.split("/")[0]]
            return {"fuente": e["fuente"], "fecha": e["fecha"], "url": e["url"]}
        tipo = DOCUMENTO_DE[tema]
        nombre = next(n for n in documentos if (n == f"anexo/{resto.rsplit('/', 1)[0]}" if tema == "anexo" else n.startswith(f"{tipo}/")))
        d = documentos[nombre]
        return {"documento": nombre, **d, "original": por_id[d["id"]]["original"], "estado_hoy": por_id[d["id"]]["estado"]}
    numeros = [{**t, "usa": [{**u, "origen": origen(u["ref"])} for u in t["usa"]]} for t in v["contenido"]["calculo"]["traza"]]
    return {"id": v["id"], "version": v["version"], "estado": v["estado"], "hash_contenido": v["hash_contenido"], "comprobacion": v["contenido"]["comprobacion"], "numeros": numeros}


def exposicion(versiones):
    """Plata en riesgo de la empresa, en UF: el costo máximo del pronóstico vigente de cada obra, sumado.

    No se suman porcentajes: 10 %, 20 % y 10 % de bases distintas no son 40 % de nada. Una obra cuenta una vez, y un mismo contrato cargado en dos obras también.
    """
    obras, sin_cifra, repetidas, por_revisar = {}, [], [], []
    for v in versiones:
        if v["tipo"] != "pronostico":
            continue
        if v["estado"] == "a_revisar":
            por_revisar.append(v["obra_id"])
        if v["estado"] == "vigente" and v["danado"]:
            sin_cifra.append(v["obra_id"])
        elif v["estado"] == "vigente":
            uf = v["contenido"]["calculo"]["costo_uf"]["total"]["max"]
            contrato = next(d["hash_contenido"] for n, d in v["contenido"]["documentos"].items() if n.startswith("contrato/"))
            if uf is None:
                sin_cifra.append(v["obra_id"])
            elif v["obra_id"] not in obras or uf > obras[v["obra_id"]]["uf"]:
                obras[v["obra_id"]] = {"obra_id": v["obra_id"], "uf": uf, "version": v["version"], "contrato": contrato}
    sumadas = {}
    for o in sorted(obras.values(), key=lambda o: (-o["uf"], o["obra_id"])):
        if o["contrato"] in sumadas:
            repetidas.append(o["obra_id"])
        else:
            sumadas[o["contrato"]] = o
    filas = [{k: o[k] for k in ("obra_id", "uf", "version")} for o in sumadas.values()]
    return {"total_uf": round(sum(o["uf"] for o in filas), 1), "obras": filas, "mismo_contrato_no_sumado": repetidas, "sin_cifra": sorted(sin_cifra), "con_version_por_revisar": sorted(set(por_revisar))}
