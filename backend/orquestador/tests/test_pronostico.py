import unittest

from app import pronostico
from bunker_shared.cliente import FallaVecino
from bunker_shared.contratos import Salida
from fastapi import HTTPException

RANGO = {"min": 2, "max": 4}
VIGENTE = {"version": 1, "estado": "vigente", "desvio_dias": RANGO, "dias_con_multa": RANGO, "comprobacion": "confirmada", "accion": {"externa": True, "texto": "Preparar la carta"}, "motivos": [], "cambios": [{"motivo": ""}]}
ESPERA = VIGENTE | {"version": 2, "estado": "a_revisar", "motivos": ["Cambia 12 días"]}


class Falso:
    """Los demás servicios, de mentira. `choques`: cuántas veces llega un documento mientras el supervisor calcula."""
    tenant, obra = "e", "o"

    def __init__(self, choques=0, linea=(VIGENTE,), resultado="vigente", sin=()):
        self.choques, self.linea, self.resultado, self.sin, self.avisados, self.pedidos = choques, linea, resultado, sin, [], []

    def pedir(self, servicio, metodo, ruta, **mas):
        self.pedidos.append((servicio, metodo, ruta))
        if ruta == "/v1/linea":
            return {"pronosticos": list(self.linea), "documentos": [], "al_dia": True, "danadas": []}
        if ruta == "/v1/registrar":
            return {"nuevos": [], "alertas": []}
        if self.choques:
            self.choques -= 1
            raise FallaVecino("supervisor", "respondió 409", 409)
        return {"resultado": self.resultado, "motivo": "", "version": {"id": 1}}

    def correr(self, nombre, _):
        if nombre in self.sin:
            raise FallaVecino(nombre, "no se pudo conectar")
        return Salida(agente=nombre, run_id="r", estado="ok")

    def contrastar(self, h):
        raise AssertionError("Aquí nadie trae hallazgos")

    def costos(self):
        return {}

    def proyectar(self, **mas):
        return mas

    def avisar(self, a):
        self.avisados.append(a)
        return {"estado": "creado"}

    def cerrar(self, *a):
        return []


class Ciclo(unittest.TestCase):
    def test_si_llega_algo_mientras_calcula_vuelve_a_calcular_una_vez(self):
        self.assertEqual(pronostico.ciclo(Falso(choques=1))["resultado"], "vigente")
        with self.assertRaises(HTTPException) as e:
            pronostico.ciclo(Falso(choques=2))
        self.assertEqual(e.exception.status_code, 409)

    def test_un_pronostico_por_revisar_avisa_y_no_propone_una_carta(self):
        v = Falso(linea=(ESPERA,), resultado="a_revisar")
        pronostico.ciclo(v)
        self.assertEqual([(a.clave, a.motivo) for a in v.avisados], [("pronostico/por_revisar", "Cambia 12 días")])

    def test_la_carta_la_decide_una_persona(self):
        v = Falso()
        self.assertFalse(pronostico.ciclo(v)["enviado"])
        self.assertEqual([(a.clave, a.requiere_decision) for a in v.avisados], [("pronostico/carta", True)])

    def test_si_un_agente_no_responde_los_demas_siguen_y_se_dice(self):
        r = pronostico.ciclo(Falso(sin=("contratos",)))
        self.assertEqual((r["falto"], r["lecturas"]["planificacion"]["estado"]), (["contratos"], "ok"))

    def test_vuelve_a_consultar_a_caja_con_los_dias_vigentes(self):
        self.assertEqual(pronostico.ciclo(Falso(linea=(VIGENTE, ESPERA)))["caja_con_el_pronostico"], {"dias_atraso": 4})

    def test_nunca_pide_nada_a_datos(self):
        v = Falso()
        pronostico.ciclo(v)
        self.assertEqual({s for s, _, _ in v.pedidos}, {"historico", "supervisor"})


if __name__ == "__main__":
    unittest.main()
