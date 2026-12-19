"""Búsqueda por palabras con SQLite FTS5, encima del catálogo. Solo la usa evaluar.py: no pasó la medición y el servicio no la ofrece (ver README)."""
import math
import re
import sqlite3
import unicodedata

from app.catalogo import Ambito

VACIAS = frozenset("""a al algo ante antes aqui asi cada como con cual cuales cuando cuanta cuantas cuanto cuantos de del desde dice donde dos el ella ellos en entre
es esa ese eso esta estan estas este esto estos fue ha han hasta hay hizo la las le les lo los mas me mi mis muy ni no nos o otra otro para pero por porque que
quien se sea ser si sin sobre son su sus te tiene tienen tu un una unas uno y ya""".split())
RAIZ = 5     # letras que se comparan: «pagarán» y «pagaremos» calzan
CUBRE = 0.5  # parte de la pregunta que una sección tiene que cubrir
MAXIMO = 3


def palabras(texto):
    plano = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [p[:RAIZ] for p in re.findall(r"[a-z0-9]+", plano) if p not in VACIAS and (len(p) > 1 or p.isdigit())]


class Indice:
    """Un índice de las secciones que recibe. Cada obra tiene el suyo: lo de otra empresa no puede influir ni en el orden."""

    def __init__(self, secciones):
        self.secciones = list(secciones)
        self._palabras = [frozenset(palabras(f"{s.titulo} {s.texto}")) for s in self.secciones]
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute("CREATE VIRTUAL TABLE t USING fts5(titulo, texto)")
        self._db.executemany("INSERT INTO t(rowid, titulo, texto) VALUES (?, ?, ?)",
                             ((i, " ".join(palabras(s.titulo)), " ".join(palabras(s.texto))) for i, s in enumerate(self.secciones)))

    def __del__(self):
        self._db.close()

    def buscar(self, pregunta, permitida=lambda s: True, k=MAXIMO):
        """Primero se decide qué se puede mirar; después se busca solo ahí."""
        ids = {i for i, s in enumerate(self.secciones) if permitida(s)}
        pedidas = sorted(set(palabras(pregunta)))
        if not ids or not pedidas:
            return []
        peso = {p: math.log(1 + len(ids) / (1 + sum(p in self._palabras[i] for i in ids))) for p in pedidas}
        total = sum(peso.values())
        filas = self._db.execute(f"SELECT rowid FROM t WHERE t MATCH ? AND rowid IN ({','.join(map(str, ids))}) ORDER BY bm25(t, 0.5, 1.0), rowid",
                                 (" OR ".join(f'"{p}"' for p in pedidas),))
        buenas = (i for i, in filas if sum(peso[p] for p in pedidas if p in self._palabras[i]) >= CUBRE * total)
        return [self.secciones[i] for _, i in zip(range(k), buenas)]


class Buscador:
    def __init__(self, catalogo, indice=Indice):
        self._catalogo = catalogo
        self._indices = {o: indice(catalogo.de_la_obra(Ambito(*o, ""))) for o in catalogo.obras()}

    def buscar(self, a, pregunta, hoy, k=MAXIMO):
        c, indice = self._catalogo, self._indices.get((a.empresa, a.obra))
        vigentes, avisos = [], []
        for s in indice.buscar(pregunta, lambda s: a.agente in s.temas, k * 2) if indice else ():
            estado = c.estado(s, hoy)
            while estado == "reemplazada":  # se sigue la cadena: el anexo aparece aunque use otras palabras
                nueva = c.reemplazo(s, hoy)
                if a.agente not in nueva.temas:
                    avisos.append("Lo que se encontró fue reemplazado por un documento de otro tema: lo revisa una persona")
                    break
                s, estado = nueva, c.estado(nueva, hoy)
            if estado == "vencida":
                avisos.append("Hay un documento vencido sobre esto: pedir uno nuevo")
            if estado == "vigente" and s not in vigentes:
                vigentes.append(s)
        vigentes = vigentes[:k]
        if indice and indice.buscar(pregunta, lambda s: s.temas and a.agente not in s.temas and c.estado(s, hoy) == "vigente", 1):
            avisos.append("Hay documentos de otro tema de esta obra que podrían importar: los revisa una persona")
        if (not vigentes or any(s.tipo in ("contrato", "anexo") or "anexo" in s.texto.lower() for s in vigentes)) and (n := c.faltan_anexos(a)):
            avisos.append("Incompleto: " + "; ".join(n))
        return {"estado": "con_respaldo" if vigentes else "no_confirmado", "citas": [c.ficha(s, hoy, a) for s in vigentes],
                "avisos": list(dict.fromkeys(avisos)), "mensaje": None if vigentes else "No lo pude confirmar en los documentos. Lo revisa una persona"}
