"""Catálogo de documentos por sección. La empresa y la obra salen de la carpeta, nunca del texto.

documentos/<empresa>/<obra>/<documento>.md: cabecera «clave: valor» y secciones «## nombre | p. 2 | temas | reemplaza doc#sección | respalda dato».
`respalda` nombra el dato de la obra que sale de esa sección; `llega: buzon` marca un correo que recién existe cuando lo recibe el buzón.
Se arma leyendo los archivos: no guarda nada propio.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parents[1]
TEMAS = frozenset(json.loads((AQUI / "temas.json").read_text(encoding="utf-8")))
# Qué valor tiene lo que dice cada tipo: un correo avisa, no cambia lo pactado.
DICE = {"contrato": "pactado", "anexo": "pactado", "contrato_linea": "pactado", "contrato_factoring": "pactado", "correo": "avisado", "carta": "avisado",
        "cotizacion": "ofrecido", "acta": "conversado", "informe": "registrado", "guia": "registrado", "registro": "registrado", "libro": "registrado",
        "liquidacion": "registrado", "otro": "sin clasificar"}
CONTRATOS = {"contrato": "el contrato de la obra", "contrato_linea": "el contrato de la línea", "contrato_factoring": "el contrato de factoring"}
# Se lee completo antes de recomendar, aunque la sección tenga otro tema. Lista fija: no depende de una búsqueda.
LECTURA_COMPLETA = {"caja": tuple(CONTRATOS), "financiamiento": tuple(CONTRATOS), "contratos": ("contrato",)}
NOMBRE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
NUMERO = r"\d{1,2}(?!\w|[.,]\d)"
ANEXO = re.compile(r"(?<!\w)anexos?\b")
CITADO = re.compile(rf"[\s:#(-]*(?:(?:numeros?|num|nros?|nos?|n)[\s.o°:#]*)?({NUMERO})")
OTRO_MAS = re.compile(rf"\s*(?:,\s*y|,|/|-|y|e|o|u|al?|hasta)\s*({NUMERO})")
SIN_RESOLVER = re.compile(r"\s*(?:,|/|-|y|e|o|u|al?|hasta)\s*(?:\d|[a-z]\b|[ivx]+\b)")  # «1 y A», «1 al 3», «1 y II»
SIN_IDENTIFICAR = "Hay un anexo citado que no se pudo identificar"


class NoExiste(LookupError):
    """No está, o no es de quien pregunta. Se responde igual."""


class DocumentoMalo(ValueError):
    pass


@dataclass(frozen=True)
class Ambito:
    """Quién pregunta. Sale siempre del permiso de la corrida."""
    empresa: str
    obra: str
    agente: str


@dataclass(frozen=True)
class Seccion:
    empresa: str
    obra: str
    documento: str
    nombre: str
    titulo: str
    tipo: str
    fecha: date
    vence: date | None
    anexo: int | None
    pagina: int
    temas: frozenset
    reemplaza: tuple
    texto: str
    respalda: tuple = ()
    por_buzon: bool = False

    @property
    def ref(self):
        return f"{self.documento}#{self.nombre}"

    @property
    def huella(self):
        return hashlib.sha256(self.texto.encode()).hexdigest()[:16]


def leer(archivo, empresa, obra):
    cabecera, *partes = archivo.read_text(encoding="utf-8").split("\n## ")
    c = dict(x.split(": ", 1) for x in cabecera.strip().splitlines())
    if c["tipo"] not in DICE:
        raise DocumentoMalo(f"{archivo.name}: tipo desconocido")
    for parte in partes:
        titulo, texto = parte.split("\n", 1)
        nombre, pagina, temas, *mas = (x.strip() for x in titulo.split("|"))
        temas = frozenset(filter(None, (t.strip() for t in temas.split(","))))
        if temas - TEMAS:
            temas = frozenset()  # tema desconocido: en cuarentena
        yield Seccion(empresa, obra, archivo.stem, nombre, c["titulo"], c["tipo"], date.fromisoformat(c["fecha"]),
                      date.fromisoformat(c["vence"]) if "vence" in c else None, int(c["anexo"]) if "anexo" in c else None, int(pagina.removeprefix("p.")),
                      temas, tuple(r.strip() for m in mas if not m.startswith("respalda ") for r in m.removeprefix("reemplaza ").split(",")), texto.strip(),
                      tuple(r.strip() for m in mas if m.startswith("respalda ") for r in m.removeprefix("respalda ").split(",")), c.get("llega") == "buzon")


def anexos_citados(texto, es_anexo=False):
    """(números, si quedó alguno sin identificar). Ante la duda, queda sin identificar."""
    plano = "".join(x for x in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(x))
    if es_anexo:
        plano = re.sub(r"\b(?:este|presente)\s+anexo\b", "", plano)  # habla de sí mismo
    numeros, dudoso = set(), False
    for m in ANEXO.finditer(plano):
        varios, c = m.group() == "anexos", CITADO.match(plano, m.end())
        if not c:
            dudoso = True
            continue
        numeros.add(int(c[1]))
        fin = c.end()
        while varios and (otro := OTRO_MAS.match(plano, fin)) and not re.search(r"-|a|hasta", plano[fin:otro.start(1)]):
            numeros.add(int(otro[1]))
            fin = otro.end()
        dudoso |= bool(SIN_RESOLVER.match(plano, fin))
    return numeros, dudoso


class Catalogo:
    def __init__(self, carpeta):
        self._obras = {}
        for archivo in sorted(Path(carpeta).glob("*/*/*.md")):
            empresa, obra = archivo.parts[-3:-1]
            if not all(NOMBRE.fullmatch(x) for x in (empresa, obra, archivo.stem)):
                raise DocumentoMalo("Nombre de carpeta o archivo no permitido")
            self._obras.setdefault((empresa, obra), []).extend(leer(archivo, empresa, obra))
        self._nuevas = {}  # sección -> las que la reemplazan
        for secciones in self._obras.values():
            self._revisar(secciones)
            for s in secciones:
                for r in s.reemplaza:
                    self._nuevas.setdefault((s.empresa, s.obra, r), []).append(s)

    @staticmethod
    def _revisar(secciones):
        por_ref = {s.ref: s for s in secciones}
        if len(por_ref) != len(secciones):
            raise DocumentoMalo("Hay dos secciones con la misma referencia")
        for s in secciones:
            for r in s.reemplaza:
                if r not in por_ref or por_ref[r].fecha >= s.fecha:
                    raise DocumentoMalo(f"{s.ref} reemplaza algo que no está o que es posterior: {r}")
                if s.tipo != "anexo" and DICE[por_ref[r].tipo] == "pactado":
                    raise DocumentoMalo(f"{s.ref}: solo un anexo cambia lo pactado")

    def obras(self):
        return sorted(self._obras)

    def de_la_obra(self, a):
        return self._obras.get((a.empresa, a.obra), [])

    def mias(self, a):
        return [s for s in self.de_la_obra(a) if a.agente in s.temas]

    def reemplazo(self, s, hoy):
        """La sección que la reemplaza, aunque sea de otro tema. Una en cuarentena todavía no reemplaza nada."""
        nuevas = [x for x in self._nuevas.get((s.empresa, s.obra, s.ref), ()) if x.temas and x.fecha <= hoy]
        return max(nuevas, key=lambda x: x.fecha, default=None)

    def estado(self, s, hoy):
        if self.reemplazo(s, hoy):
            return "reemplazada"
        if any(not x.temas and x.fecha <= hoy for x in self._nuevas.get((s.empresa, s.obra, s.ref), ())):
            return "por confirmar"  # un documento sin clasificar dice que la reemplaza
        return "vencida" if s.vence and s.vence < hoy else "futura" if s.fecha > hoy else "vigente"

    def faltan_anexos(self, a):
        """Anexos citados, saltados en la numeración, sin número o sin tema. Ante la duda, falta."""
        por_anexo, citados, dudoso, sin_numero = {}, set(), False, False
        for s in self.de_la_obra(a):
            if s.tipo == "anexo":
                por_anexo.setdefault(s.anexo, []).append(bool(s.temas))
                sin_numero |= not s.anexo
            numeros, duda = anexos_citados(s.texto if s.tipo == "anexo" else f"{s.titulo}. {s.texto}", s.tipo == "anexo")
            if s.tipo in ("contrato_linea", "contrato_factoring"):  # sus anexos son otros: aquí solo se siguen los de la obra
                dudoso |= bool(numeros) or duda
            else:
                citados, dudoso = citados | numeros, dudoso or duda
        citados |= set(range(1, max((n for n in por_anexo if n), default=0) + 1))
        faltan = [f"Falta el Anexo {n}" for n in sorted(citados) if not all(por_anexo.get(n, [False]))]
        return faltan + ["Hay un anexo cargado sin número"] * sin_numero + [SIN_IDENTIFICAR] * dudoso

    def ficha(self, s, hoy, a, texto=True):
        f = {"documento": s.documento, "seccion": s.nombre, "titulo": s.titulo, "tipo": s.tipo, "dice": DICE[s.tipo], "pagina": s.pagina,
             "fecha": s.fecha.isoformat(), "estado": self.estado(s, hoy), "huella": s.huella}
        if f["estado"] == "reemplazada":
            nueva = self.reemplazo(s, hoy)
            f["reemplazada_por"] = nueva.ref if a.agente in nueva.temas else None  # vacío: es de otro tema y lo ve una persona
        return f | {"cita": s.texto} if texto else f

    # Las operaciones de base
    def listar(self, a, hoy):
        """Lo suyo, con los datos de su tema que respalda, y cuánto hay en su obra que no ve. Del resto, solo el número: una persona decide si hay que rotular mejor."""
        obra, mias = self.de_la_obra(a), self.mias(a)
        sin_clasificar = sum(not s.temas for s in obra)
        return {"faltan": self.faltan_anexos(a), "sin_clasificar": sin_clasificar,
                "en_otro_tema": len(obra) - len(mias) - sin_clasificar, "secciones": [self.ficha(s, hoy, a, texto=False) | {"respalda": [r for r in s.respalda if r.startswith(f"{a.agente}/")]} for s in mias]}

    def abrir(self, a, documento, seccion, hoy):
        for s in self.mias(a):
            if (s.documento, s.nombre) == (documento, seccion):
                return self.ficha(s, hoy, a) | {"faltan": self.faltan_anexos(a)}
        raise NoExiste("No existe esa sección")

    def citada(self, a, documento, seccion, huella, hoy):
        for s in self.de_la_obra(a):
            if s.temas and (s.documento, s.nombre, s.huella) == (documento, seccion, huella):
                return self.ficha(s, hoy, a) | {"faltan": self.faltan_anexos(a)}
        raise NoExiste("No existe esa sección")

    def lectura_completa(self, a, hoy):
        """Los contratos que se leen enteros antes de recomendar, con sus anexos. Dice qué falta, no lo adivina."""
        obra, pedidos = self.de_la_obra(a), LECTURA_COMPLETA.get(a.agente, ())
        secciones = [s for s in obra if s.temas and (s.tipo in pedidos or (s.tipo == "anexo" and "contrato" in pedidos))]
        faltan = [f"Falta {CONTRATOS[t]}" for t in pedidos if not any(s.tipo == t for s in secciones)]
        faltan += [f"Falta clasificar una parte de {CONTRATOS[t]}" for t in pedidos if any(s.tipo == t and not s.temas for s in obra)]
        faltan += self.faltan_anexos(a) if "contrato" in pedidos else []
        dueno = Ambito(a.empresa, a.obra, "contratos")  # estos contratos se ven enteros: también su cadena de reemplazos
        return {"estado": "incompleto" if faltan else "completo", "faltan": faltan, "secciones": [self.ficha(s, hoy, dueno) for s in secciones]}

    def para_el_gerente(self, empresa, obra, tema, hoy):
        """Lo de un tema más los contratos completos, con lo que reemplazó a cada sección. El gerente ve todos los temas de su empresa, así que el reemplazo se nombra.

        No entrega lo que no tiene tema, lo que todavía no rige ni el correo que se muestra cuando lo recibe el buzón."""
        a = Ambito(empresa, obra, tema)
        if not self.de_la_obra(a):
            raise NoExiste("No hay documentos de esa obra")
        completa = self.lectura_completa(a, hoy)
        contratos = {(f["documento"], f["seccion"]) for f in completa["secciones"]}
        leidas = [s for s in self.de_la_obra(a) if s in self.mias(a) or (s.documento, s.nombre) in contratos]
        for s in leidas:  # la lista crece: un reemplazo también puede estar reemplazado
            if (nueva := self.reemplazo(s, hoy)) and nueva not in leidas:
                leidas.append(nueva)
        fichas = []
        for s in leidas:
            if s.por_buzon or s.fecha > hoy:
                continue
            nueva = self.reemplazo(s, hoy)
            fichas.append(self.ficha(s, hoy, a) | {"reemplazada_por": nueva and nueva.ref, "vence": s.vence and s.vence.isoformat(), "respalda": list(s.respalda)})
        return {"faltan": list(dict.fromkeys(completa["faltan"] + self.faltan_anexos(a))), "secciones": fichas}
