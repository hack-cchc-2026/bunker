"""Solo para evaluar.py: búsqueda por significado, en CPU y sin internet. El servicio no la usa.

Modelo: intfloat/multilingual-e5-small (MIT), revisión 614241f6, de huggingface.co/intfloat, con onnxruntime 1.32.0 y tokenizers 0.23.3. Va fuera del repo; BUNKER_VECTORES dice dónde quedó.
"""
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime
from busqueda import MAXIMO, Indice
from tokenizers import Tokenizer

CARPETA = Path(os.environ["BUNKER_VECTORES"])
opciones = onnxruntime.SessionOptions()
opciones.intra_op_num_threads = 4
modelo = onnxruntime.InferenceSession(CARPETA / "onnx" / "model.onnx", opciones, providers=["CPUExecutionProvider"])
partir = Tokenizer.from_file(str(CARPETA / "tokenizer.json"))


def calcular(texto):
    e = partir.encode(texto)  # las secciones de prueba son cortas: ninguna llega a las 512 piezas del modelo
    entrada = {"input_ids": [e.ids], "attention_mask": [e.attention_mask], "token_type_ids": [e.type_ids]}
    v = modelo.run(None, {i.name: np.array(entrada[i.name], dtype=np.int64) for i in modelo.get_inputs()})[0][0].mean(axis=0)
    return v / np.linalg.norm(v)


seccion = lru_cache(None)(lambda texto: calcular("passage: " + texto))


class Significado(Indice):
    UMBRAL = 0.8  # se elige en comparar(), solo con las preguntas de ajuste

    def _por_significado(self, pregunta, ids, k):
        q = calcular("query: " + pregunta)
        puntos = sorted(((float(q @ seccion(f"{self.secciones[i].titulo}. {self.secciones[i].texto}")), i) for i in ids), reverse=True)
        return [i for p, i in puntos[:k] if p >= self.UMBRAL]

    def buscar(self, pregunta, permitida=lambda s: True, k=MAXIMO):
        ids = [i for i, s in enumerate(self.secciones) if permitida(s)]
        return [self.secciones[i] for i in self._por_significado(pregunta, ids, k)]


class Ambas(Significado):
    """Suma 1/(60 + lugar) de cada lista: no hay que comparar puntajes distintos."""

    def buscar(self, pregunta, permitida=lambda s: True, k=MAXIMO):
        puntos = {}
        for lista in (Indice.buscar(self, pregunta, permitida, k * 2), Significado.buscar(self, pregunta, permitida, k * 2)):
            for lugar, s in enumerate(lista):
                puntos[s] = puntos.get(s, 0) + 1 / (60 + lugar)
        return sorted(puntos, key=puntos.get, reverse=True)[:k]


def comparar(Formas, catalogo, casos, ajuste, medir):
    def bien(clase, umbral):
        Significado.UMBRAL = umbral
        m = medir(Formas(catalogo, clase), "filtro_por_tema", ajuste)
        return m["acierto"] + m["callo"]
    Significado.UMBRAL = max((round(0.78 + x / 100, 2) for x in range(13)), key=lambda u: (bien(Significado, u), u))
    print(f"\nUmbral de parecido elegido con las {len(ajuste)} preguntas de ajuste: {Significado.UMBRAL}\n")
    print("| Búsqueda, con filtro por tema | Preguntas | Trae la fuente | Primera | Dijo «no confirmado» | Equivocada sin avisar | Equivocada, con aviso | ms |\n|---|---|---|---|---|---|---|---|")
    elegido = Significado.UMBRAL
    for nombre, clase, Significado.UMBRAL in (("Palabras", Indice, 0), ("Significado", Significado, elegido), ("Palabras más significado", Ambas, elegido),
                                              ("Significado, sin umbral: siempre entrega 3", Significado, 0)):
        formas = Formas(catalogo, clase)
        for grupo, lista in casos.items():
            medir(formas, "filtro_por_tema", lista)  # deja calculadas las secciones: se mide solo la pregunta
            m = medir(formas, "filtro_por_tema", lista)
            print(f"| {nombre} | {grupo} | {m['acierto']}/{m['con']} | {m['primera']} | {m['callo']}/{m['sin_resp']} | {m['segura']} | {m['equivocada'] - m['segura']} | {m['ms']:.1f} |")
