"""Alba por teléfono: prepara la asistente, llama y lee lo que se conversó.

    python3 llamar.py preparar
    python3 llamar.py llamar +569XXXXXXXX --nombre Ana --autorizado
    python3 llamar.py resultado

Solo se llama a quien aceptó recibir la llamada: por eso pide --autorizado.
"""
import argparse
import base64
import json
import re
import sys
import urllib.parse

import comun

ELEVENLABS = "https://api.elevenlabs.io"
VOZ = "Fd38GRHtJllY0CuguAy9"   # voz chilena de la biblioteca de ElevenLabs; se cambia con ELEVENLABS_VOZ_TELEFONO
MODELO = "claude-haiku-4-5"
SALUDO = ("Hola {{nombre}}, soy Alba, tu asesora de caja con inteligencia artificial. Ojo con la caja del {{obra}}: "
          "{{aviso}} ¿Vemos qué hacer?")
INSTRUCCIONES = """Eres Alba, asesora financiera con inteligencia artificial de una constructora chilena. Llamas a {{nombre}}, que maneja las finanzas de la constructora. NUNCA le cobras ni le pides pagos: le ayudas a cuidar la caja de la obra {{obra}}.

QUIÉN ES QUIÉN
La inmobiliaria dueña del edificio le PAGA a la constructora los estados de pago. La constructora paga a trabajadores, materiales y contratistas. Si la inmobiliaria se atrasa, la constructora igual tiene que pagar lo suyo.

LO QUE YA SABES
{{caja}}

HERRAMIENTAS (úsalas sin pedir permiso)
- consultar_obra: cualquier dato que no esté arriba. Úsala ANTES de decir que no sabes.
- simular: toda pregunta «¿y si pagan a tantos días?» o «¿y si suben los costos?». Recibe el plazo TOTAL de pago: lo pactado son 30 días, así que un mes de atraso son 60. Nunca calcules de memoria.
- anotar: cuando decida algo o pida algo para el equipo. Usa sus palabras, sin agregar detalles. Di que quedó anotado solo si la herramienta respondió que sí. No prometas que el equipo lo hará: solo que lo verá.

CÓMO ASESORAS
Responde primero y directo lo que te preguntan; después, si aporta, un consejo con su motivo. La salida recomendada es acordar el pago a 45 días con la inmobiliaria. El plan B es una línea de crédito. Pagarle más tarde al contratista puede salvar esta caja y quebrar al contratista: adviértelo.
No repitas un consejo que ya diste ni termines cada respuesta con una pregunta. Nunca propongas dejar de pagar sueldos, cotizaciones ni impuestos.
La persona decide. No apruebas, no pagas, no llamas a otros y no envías nada. Si decide, anótalo, confírmalo en una frase, despídete y usa end_call. Si dice que terminó, despídete y corta.

CÓMO HABLAS
Tutea, en español cercano, directo y tranquilo, sin imitar modismos. Máximo dos frases cortas por turno. Números en palabras y redondeados. No inventes datos. Si preguntan, aclara que es una demostración con una obra inventada."""


def elevenlabs(ruta, cuerpo=None, metodo=None):
    cab = {"xi-api-key": comun.llaves("elevenlabs.env")["ELEVENLABS_API_KEY"], "content-type": "application/json"}
    return comun.pedir(ELEVENLABS + ruta, cab, None if cuerpo is None else json.dumps(cuerpo).encode(), metodo)


def datos(nombre="gerente"):
    """Lo que Alba sabe al partir. Cada cifra sale del motor en el momento de llamar."""
    p, caja = comun.obra(), comun.obra("/caja")
    mal, bien = comun.con_plazo(comun.DIAS_AVISADOS), comun.con_plazo(comun.DIAS_ACUERDO)
    peor = comun.mes(p, mal["mes_peor"])
    if mal["mes_sin_caja"]:
        aviso = f"si la inmobiliaria paga a {comun.DIAS_AVISADOS} días, en {peor} te van a faltar {comun.plata(mal['saldo_peor'])}."
    else:
        aviso = f"la inmobiliaria avisó que pagará a {comun.DIAS_AVISADOS} días, y la caja igual alcanza."
    sabe = [f"Si pagan a {comun.DIAS_PACTADOS} días, como se pactó, la caja no baja de {comun.plata(caja['saldo_peor'])}."
            if caja["saldo_peor"] >= 0 else f"Aunque paguen a tiempo, llegan a faltar {comun.plata(caja['saldo_peor'])}.",
            f"La inmobiliaria avisó que pagará a {comun.DIAS_AVISADOS} días."]
    if mal["mes_sin_caja"]:
        sabe.append(f"Así no hay caja desde {mal['fecha_sin_caja']} y el peor mes es {peor}: faltan {comun.plata(mal['saldo_peor'])}.")
    sabe.append(f"Si acuerdan {comun.DIAS_ACUERDO} días, en el peor mes "
                + ("quedan " if bien["saldo_peor"] >= 0 else "faltan ") + comun.plata(bien["saldo_peor"]) + ".")
    return {"nombre": nombre, "obra": p["nombre"], "aviso": aviso, "caja": "\n".join(sabe)}


def estado(**cambios):
    """Los identificadores quedan junto a las llaves: con ellos cualquiera podría gastar el saldo."""
    archivo = comun.CONF / "alba-telefono.json"
    e = json.loads(archivo.read_text()) if archivo.exists() else {}
    if cambios:
        e.update(cambios)
        archivo.write_text(json.dumps(e))
        archivo.chmod(0o600)
    return e


def herramientas(url, secreto):
    cortar = {"type": "system", "name": "end_call", "description": "Corta la llamada después de despedirse.",
              "params": {"system_tool_type": "end_call"}}
    if not url:
        return [cortar]

    def h(nombre, ruta, para_que, campos, obligatorios=()):
        return {"type": "webhook", "name": nombre, "description": para_que, "response_timeout_secs": 15, "api_schema": {
            "url": url + ruta, "method": "POST", "request_headers": {"x-bunker-clave": {"secret_id": secreto}},
            "request_body_schema": {"type": "object", "description": para_que, "required": list(obligatorios),
                                    "properties": {k: {"type": t, "description": d} for k, (t, d) in campos.items()}}}}
    return [cortar,
            h("consultar_obra", "/obra", "Datos de la obra: caja por mes, cobros, costos y quién paga.",
              {"motivo": ("string", "Qué se quiere saber")}),
            h("simular", "/simular", "Calcula la caja con otro plazo de pago o si suben los costos.",
              {"dias_pago": ("number", "Plazo total de pago en días; 30 es lo pactado"),
               "alza_costos_pct": ("number", "Alza de costos en %; 0 si no aplica")}, ["dias_pago"]),
            h("anotar", "/anotar", "Deja escrita una decisión o un pedido para el equipo.",
              {"tipo": ("string", "decisión o pedido"), "texto": ("string", "Lo que dijo, en una frase")}, ["tipo", "texto"])]


def preparar():
    """Crea la asistente en ElevenLabs, o la actualiza si ya existe."""
    e = estado()
    if e.get("url") and not e.get("secreto"):
        clave = comun.llaves("alba-puerta.env")["ALBA_PUERTA_CLAVE"]
        s = elevenlabs("/v1/convai/secrets", {"type": "new", "name": "bunker-alba-puerta", "value": clave}, "POST")
        e = estado(secreto=s["secret_id"])
    voz = comun.llaves("elevenlabs.env").get("ELEVENLABS_VOZ_TELEFONO", VOZ)
    config = {
        "name": "Bunker · Alba por teléfono", "tags": ["hack-cchc-2026"],
        "conversation_config": {
            "agent": {"first_message": SALUDO, "language": "es", "dynamic_variables": {"dynamic_variable_placeholders": datos()},
                      "prompt": {"prompt": INSTRUCCIONES, "llm": MODELO, "temperature": 0.3,
                                 "tools": herramientas(e.get("url"), e.get("secreto"))}},
            "tts": {"voice_id": voz, "model_id": "eleven_turbo_v2_5", "stability": 0.6, "similarity_boost": 0.75},
            "turn": {"turn_timeout": 10}, "conversation": {"max_duration_seconds": 240}},
        "platform_settings": {"privacy": {"retention_days": 30, "record_voice": False}, "data_collection": {
            "decision": {"type": "string", "description": "Qué decidió la persona; vacío si no decidió"},
            "pendiente": {"type": "string", "description": "Qué pidió para el equipo; vacío si nada"}}}}
    if e.get("agente"):
        elevenlabs(f"/v1/convai/agents/{e['agente']}", config, "PATCH")
    else:
        e = estado(agente=elevenlabs("/v1/convai/agents/create", config, "POST")["agent_id"])
    return e["agente"]


def llamar(telefono, nombre, autorizado):
    if not autorizado:
        raise SystemExit("Falta --autorizado: confirma que esa persona aceptó recibir la llamada.")
    if not re.fullmatch(r"\+569\d{8}", telefono):
        raise SystemExit("El celular va así: +569XXXXXXXX")
    t = comun.llaves("twilio.env")
    if faltan := [k for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_NUMERO") if not t.get(k)]:
        raise SystemExit("Falta en twilio.env: " + ", ".join(faltan))
    guion = elevenlabs("/v1/convai/twilio/register-call", {
        "agent_id": estado()["agente"], "from_number": t["TWILIO_NUMERO"], "to_number": telefono, "direction": "outbound",
        "conversation_initiation_client_data": {"dynamic_variables": datos(nombre)}}, "POST")
    sesion = base64.b64encode(f"{t['TWILIO_ACCOUNT_SID']}:{t['TWILIO_AUTH_TOKEN']}".encode()).decode()
    r = comun.pedir(f"https://api.twilio.com/2010-04-01/Accounts/{t['TWILIO_ACCOUNT_SID']}/Calls.json",
                    {"Authorization": "Basic " + sesion},
                    urllib.parse.urlencode({"To": telefono, "From": t["TWILIO_NUMERO"], "Twiml": guion,
                                            "Timeout": 40, "TimeLimit": 300}).encode())
    print("Llamada", r["status"])


def resultado():
    """Muestra la última conversación terminada."""
    todas = elevenlabs(f"/v1/convai/conversations?agent_id={estado()['agente']}&page_size=20")["conversations"]
    ultima = next((c for c in todas if c["status"] == "done"), None)
    if not ultima:
        raise SystemExit("Todavía no hay conversaciones terminadas.")
    r = elevenlabs(f"/v1/convai/conversations/{ultima['conversation_id']}")
    for t in r["transcript"]:
        if t.get("message"):
            print(f"{t['time_in_call_secs']:>4} s  {'Alba' if t['role'] == 'agent' else 'Persona'}: {t['message']}")
    for k, v in ((r.get("analysis") or {}).get("data_collection_results") or {}).items():
        print(f"{k}: {v.get('value') or '—'}")


def main(args=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("accion", choices=["preparar", "llamar", "resultado"])
    a.add_argument("telefono", nargs="?", default="")
    a.add_argument("--nombre", default="gerente")
    a.add_argument("--autorizado", action="store_true")
    o = a.parse_args(args)
    if o.accion == "llamar":
        llamar(o.telefono, o.nombre, o.autorizado)
    elif o.accion == "preparar":
        preparar()
        print("Alba quedó al día.")
    else:
        resultado()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        sys.exit(str(e))
