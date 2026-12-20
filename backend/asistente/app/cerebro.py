"""Lo que la pantalla muestra de cómo piensa Alba: su modelo y los prompts que de verdad se le mandan. Son las mismas constantes que usa, no una copia."""
import os

from bunker_shared import conexiones

from . import adverso, entender, modelo, voz


def ver(tenant):
    nombre, propio = conexiones.nombre_modelo(tenant)
    documentos = bool(nombre) and os.environ.get("BUNKER_LLM_RESPALDO") == "1"
    prompt = lambda titulo, cuando, texto, activo: {"titulo": titulo, "cuando": cuando, "texto": texto, "activo": activo}
    return {"modelo": nombre, "propio": propio, "prompts": [
        prompt("Entender qué le piden", "Cuando las reglas no reconocen la frase", entender.INSTRUCCION, bool(nombre)),
        prompt("Leer un caso raro", "Cuando preguntan por algo fuera de lo común que podría pasarle a la obra", adverso.INSTRUCCION, bool(nombre)),
        prompt("Elegir la carpeta", "Cuando la respuesta puede estar en un documento", modelo.CARPETAS, documentos),
        prompt("Buscar la frase en un documento", "Después de elegir la carpeta", modelo.ELEGIR, documentos),
        prompt("Comprobar la frase", "Antes de mostrar lo que encontró", modelo.COMPROBAR, documentos),
        prompt("Redactar la respuesta", "Con lo que calcularon los agentes y lo que ya conversaron. Es la misma voz en la página y en WhatsApp", voz.REGLAS, bool(nombre) and voz.encendida())]}
