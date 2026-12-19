"""Del PDF a las condiciones que revisa el agente. Es un paso aparte: el servicio nunca abre un PDF ni llama a un modelo.

La IA local solo ubica la frase (agentes/contrato.py), el código comprueba la cifra y una persona confirma.

  cd backend/agente-contratos && PYTHONPATH=../bunker-shared python -m app.lectura CONTRATO.pdf 2026-03-02
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "agentes"))
import contrato  # noqa: E402

PALABRAS_MINIMAS = 10  # supuesto: con menos, la página está en blanco o no se distingue
CERTEZA_MEDIA = 60  # supuesto: de 100, según tesseract, para la mitad de las palabras de la página


def _problema(pagina, respuesta, n):
    """(motivo, condiciones afectadas) o None. Sin condiciones, afecta a todas."""
    certezas = sorted(c for _, c in pagina["palabras"])
    if len(certezas) < PALABRAS_MINIMAS or certezas[len(certezas) // 2] < CERTEZA_MEDIA:
        return "no se distingue el texto", None
    if isinstance(respuesta, Exception):
        return "la IA no respondió bien", None
    if not isinstance(respuesta, dict) or not isinstance(respuesta.get("hallazgos"), list):
        return "la IA respondió con otra forma", None
    malos = [h for h in respuesta["hallazgos"] if contrato.comprobar(h, pagina, n) is None]
    campos = [h.get("campo") if isinstance(h, dict) else None for h in malos]
    if not malos:
        return None
    return "la IA citó algo que no calza con la página", None if any(c not in contrato.CAMPOS for c in campos) else set(campos)


def leer(pdf, preguntar=None):
    """(filas, por_revisar). Lee con contrato.py y anota qué páginas no se pudieron leer: una cláusula ahí no está ausente, no se sabe.

    por_revisar = {página: (motivo, condiciones afectadas o None si son todas)}
    """
    preguntar = preguntar or (lambda texto: contrato.redactor.consultar(contrato.INSTRUCCION, {"pagina": texto}, espera=90))
    paginas, por_revisar, respuestas = contrato.ver(pdf), {}, []
    for n, p in enumerate(paginas, 1):
        try:
            r = preguntar(p["texto"])
        except Exception as e:  # una página que falla no bota la lectura de las demás
            r = e
        if problema := _problema(p, r, n):
            por_revisar[n] = problema
        respuestas.append(r)
    siguiente = iter(respuestas)  # ubicar pregunta una vez por página, en orden
    return contrato.resumir(contrato.ubicar(paginas, lambda _: next(siguiente))), por_revisar


def condiciones(filas, fecha, decisiones=None, cargo=None, por_revisar=None):
    """fecha: la del contrato, año-mes-día. Sin decisiones, todo queda sin confirmar. Con ellas valen las reglas de contrato.confirmar: cada dato leído necesita la suya.

    Lo que la persona descarta queda sin cifra. Si corrige la cifra, se cita la página solo cuando una frase dice ese valor.
    """
    firmado = contrato.confirmar(filas, decisiones, cargo) if decisiones is not None else None
    salida = {}
    for f in filas:
        campo, valor, quien = f["campo"], f["valor"], None
        if firmado:
            valor = firmado["condiciones"].get(campo)
            quien = firmado["persona"] if valor is not None else None
        cita = next((c for c in f["citas"] if c["valor"] == valor), None) if valor is not None else next(iter(f["citas"]), None)
        salida[campo] = {"valor": valor, "pagina": cita and cita["pagina"], "frase": cita and cita["frase"],
                         "paginas_por_revisar": [n for n, (_, campos) in (por_revisar or {}).items() if campos is None or campo in campos], "fecha": fecha, "confirmada_por": quien}
    return salida


if __name__ == "__main__":
    fecha = date.fromisoformat(sys.argv[2]).isoformat()
    filas, por_revisar = leer(sys.argv[1])
    for n, (motivo, _) in por_revisar.items():
        print(f"Página {n} por revisar a mano: {motivo}", file=sys.stderr)
    print(json.dumps(condiciones(filas, fecha, por_revisar=por_revisar), ensure_ascii=False, indent=2))
