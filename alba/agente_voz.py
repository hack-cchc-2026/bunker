"""Crea o actualiza en ElevenLabs el agente que conversa, desde `agente-voz.json`. Se puede repetir: no duplica.

  python alba/agente_voz.py            crea o actualiza
  python alba/agente_voz.py --revisar  muestra lo que enviaría, sin salir a la red

Los identificadores quedan fuera del repo, en ~/.config/hack/bunker-voz-agente.json, con permisos 600.
Para probar sin tocar el agente en uso: BUNKER_VOZ_AGENTE=<otro archivo> python alba/agente_voz.py crea uno aparte.
Solo toca el agente y las herramientas anotadas en ese archivo: nunca lista ni cambia otros agentes de la cuenta.
"""
import json
import os
import sys
from pathlib import Path

import httpx

import conversacion

DEFINICION = Path(__file__).with_name("agente-voz.json")


def herramienta(h):
    """Todas corren en el navegador de la persona, con su sesión, y el agente espera la respuesta."""
    return {"tool_config": {"type": "client", "expects_response": True, **h}}


def agente(d, herramientas):
    return {
        "name": d["nombre"],
        "conversation_config": {
            "agent": {
                "language": "es", "first_message": d["primera_frase"],
                "prompt": {"prompt": "\n\n".join(d["instrucciones"]), "llm": d["modelo"], "temperature": None,
                           "tool_ids": herramientas, "ignore_default_personality": True},
            },
            "tts": {"model_id": d["voz_modelo"], "voice_id": d["voz"]},   # chilena, sin moderación en vivo: con ella no sirve para agentes
            "turn": {"silence_end_call_timeout": d["segundos_de_silencio"]},
            "conversation": {
                "max_duration_seconds": d["minutos_maximos"] * 60,
                "client_events": ["conversation_initiation_metadata", "ping", "audio", "interruption", "user_transcript",
                                  "agent_response", "agent_response_correction", "client_tool_call", "client_error"],
            },
        },
        "platform_settings": {
            "auth": {"enable_auth": True},   # sin conexión firmada por nuestro servidor no se entra
            "call_limits": {"agent_concurrency_limit": d["conversaciones_a_la_vez"], "daily_limit": d["conversaciones_por_dia"],
                            "bursting_enabled": False},
            "privacy": {"record_voice": False, "retention_days": d["dias_que_se_guarda_el_texto"]},
            # El navegador solo puede pedir una conversación sin audio. No puede cambiar instrucciones, voz ni herramientas.
            "overrides": {"conversation_config_override": {"conversation": {"text_only": True}}},
        },
    }


def guardar(datos):
    """Se crea ya cerrado: en ningún momento queda legible para otros usuarios del servidor."""
    conversacion.AGENTE.parent.mkdir(parents=True, exist_ok=True)
    nuevo = conversacion.AGENTE.with_suffix(".nuevo")
    nuevo.unlink(missing_ok=True)
    with os.fdopen(os.open(nuevo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(datos, f, indent=1)
    nuevo.replace(conversacion.AGENTE)


def publicar(cliente, d):
    """Guarda cada identificador apenas lo recibe: si algo falla a medio camino, repetir no duplica."""
    ids = conversacion.identificadores()
    hechas = ids.setdefault("herramientas", {})

    def enviar(ruta, id, cuerpo, campo):
        r = cliente.patch(f"{ruta}/{id}", json=cuerpo) if id else cliente.post(ruta if ruta != "/agents" else "/agents/create", json=cuerpo)
        if r.is_error:
            raise SystemExit(f"ElevenLabs respondió {r.status_code} en {ruta}: {r.text[:600]}")
        return id or r.json()[campo]

    for h in d["herramientas"]:
        hechas[h["name"]] = enviar("/tools", hechas.get(h["name"]), herramienta(h), "id")
        guardar(ids)
    nuevo = not ids.get("agente")
    ids["agente"] = enviar("/agents", ids.get("agente"), agente(d, [hechas[h["name"]] for h in d["herramientas"]]), "agent_id")
    guardar(ids)
    return nuevo


if __name__ == "__main__":
    d = json.loads(DEFINICION.read_text(encoding="utf-8"))
    if "--revisar" in sys.argv:
        print(json.dumps(agente(d, [h["name"] for h in d["herramientas"]]), ensure_ascii=False, indent=1))
        sys.exit()
    if "BUNKER_VOZ_AGENTE" in os.environ:
        d["nombre"] += " (prueba)"
    llave = conversacion.llave_elevenlabs()
    if not llave:
        sys.exit(f"Falta ELEVENLABS_API_KEY en {conversacion.LLAVES}")
    with httpx.Client(base_url=conversacion.ELEVENLABS, headers={"xi-api-key": llave}, timeout=30) as c:
        print("Agente creado" if publicar(c, d) else "Agente actualizado", "con", len(d["herramientas"]), "herramientas")
