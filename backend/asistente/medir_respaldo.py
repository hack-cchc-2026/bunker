"""¿Alba cita el documento correcto? Con las preguntas de la biblioteca, todos los servicios de verdad y datos inventados.

  python backend/asistente/medir_respaldo.py propias.txt            solo reglas, y con el modelo si está BUNKER_LLM_URL
  python backend/asistente/medir_respaldo.py ajenas.txt --detalle   además, cada respuesta
  python backend/asistente/medir_respaldo.py propias.txt --conversar   la misma pregunta escrita a Alba, con la obra y sin decirle que busque un documento. El modelo elige frases solo con BUNKER_LLM_RESPALDO=1. Solo las obras que ella ve

Cuenta qué documento cita, no si la respuesta le sirve a una persona: eso lo tiene que corregir alguien.
"""
import os
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND / "bunker-shared"), str(BACKEND / "asistente")]
from levantar import Backend  # noqa: E402

EMPRESAS = ("constructora-piloto", "constructora-dos")
NOMBRES = {"edificio": "Edificio T3", "edificio-norte": "Edificio Norte", "bodegas-sur": "Bodegas Sur"}


def preguntas(archivo):
    """(empresa, obra, pregunta, fuente, también debe ver). El agente anotado no se usa: Alba no lo sabe."""
    lista = lambda x: [] if x == "-" else [r.strip() for r in x.split(",")]
    for linea in (BACKEND / "biblioteca" / "preguntas" / archivo).read_text(encoding="utf-8").splitlines():
        if linea.strip() and not linea.startswith("#"):
            _, lugar, texto, fuente, tambien = (x.strip() for x in linea.split("|")[:5])
            yield (*lugar.split("/"), texto, lista(fuente), lista(tambien))


def juzgar(citas, fuente, tambien, dicho):
    mal = "citó uno equivocado" + (", pero dice que no lo puede confirmar" if "No te lo puedo confirmar" in dicho else "")
    if not citas:
        return "dijo que no está, y no está" if not fuente else "no lo encontró, y sí estaba"
    if not fuente:
        return "citó solo lo que avisa de la duda" if set(citas) <= set(tambien) else mal
    if not set(citas) & set(fuente):
        return mal
    return "citó el correcto" if set(tambien) <= set(citas) else "citó el correcto, sin lo que lo cambia"


def medir(b, archivo, detalle, conversar):
    from app.main import Vecinos
    from app.respaldo import Respaldo
    cuenta = Counter()
    for empresa, obra, texto, fuente, tambien in preguntas(archivo):
        if conversar:
            if empresa != b.empresa or obra == "bodegas-sur":
                continue
            m = b.decir(f"En el {NOMBRES[obra]}, {texto[0].lower()}{texto[1:]}")
            dicho, tarjeta = m["texto"], m["tarjeta"]
        else:
            v = Vecinos(b.llave(empresa), empresa)
            avisos = [{**a, "obra": NOMBRES.get(a["obra_id"], a["obra_id"])} for a in v.avisos()]
            alba = SimpleNamespace(v=v, e={"ultimo": None, "cambios": {}, "inventados": True}, informe=None)
            dicho, tarjeta = Respaldo(alba).responder(texto, {"obra_id": obra, "nombre": NOMBRES[obra]}, avisos, None, abierta=True)
        citas = [f"{c['documento']}#{c['seccion']}" for c in tarjeta["datos"]["citas"]] if tarjeta and tarjeta["tipo"] == "respaldo" else []
        r = juzgar(citas, fuente, tambien, dicho) if citas or not conversar or "No encontré" in dicho or "Eso no lo sé" in dicho else "contestó otra cosa, sin citar"
        cuenta[r] += 1
        if detalle:
            print(f"\n[{r}] {empresa}/{obra} · {texto}\n  esperaba {fuente or 'nada'} {tambien or ''}, citó {citas or 'nada'}\n  {dicho}")
    return cuenta


def main():
    archivo, detalle, conversar = next((x for x in sys.argv[1:] if x.endswith(".txt")), "propias.txt"), "--detalle" in sys.argv, "--conversar" in sys.argv
    with Backend(demo=True, empresas=EMPRESAS) as b:
        for obra in ("edificio", "edificio-norte", "mall-poniente"):
            b.revisar(obra=obra)
        b.correo("Estimados: Desde este mes pagaremos los estados de pago del Edificio T3 a 75 días corridos, no a 30. Incluye los ya presentados. Saludos.")
        con_modelo = {k: v for k, v in os.environ.items() if k.startswith("BUNKER_LLM_")}
        os.environ.update(b._entorno("asistente"))
        for nombre, entorno in (("Solo reglas", {}), ("Reglas y modelo", {**con_modelo, "BUNKER_LLM_RESPALDO": "1"})):
            if (nombre == "Solo reglas") is conversar and conversar or (nombre != "Solo reglas" and "BUNKER_LLM_URL" not in con_modelo):
                continue
            for k in {*con_modelo, "BUNKER_LLM_RESPALDO"}:
                os.environ.pop(k, None)
            os.environ.update(entorno)
            cuenta = medir(b, archivo, detalle, conversar)
            print(f"\n{archivo} · {nombre if not conversar else 'Conversando con Alba'} · {sum(cuenta.values())} preguntas")
            for r, n in cuenta.most_common():
                print(f"  {n:>3}  {r}")


if __name__ == "__main__":
    main()
