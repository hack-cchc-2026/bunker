"""Genera 48 partidas ficticias. Ningún precio representa una cotización o serie observada."""
import csv
from pathlib import Path
from random import Random

DESTINO = Path(__file__).resolve().parents[1]/"datos"/"compras-simuladas.csv"
# Familia de presupuesto, unidad, precio inicial CLP y composición relativa en vivienda y mall.
GRUPOS = {
    "hormigon": [
        ("Emplantillado G10","m3",83000,3,3), ("Fundaciones G25","m3",115000,19,12),
        ("Muros G30","m3",124000,22,10), ("Losas G30","m3",126000,26,20),
        ("Pilares G35","m3",135000,8,15), ("Radier G20","m3",101000,4,15),
        ("Vigas G30","m3",126000,6,8), ("Escaleras G25","m3",118000,3,2),
        ("Pavimento exterior G25","m3",112000,4,10), ("Bombeo de hormigón","m3",15000,5,5)],
    "acero": [
        ("Barra A630 de 8 mm","kg",1030,12,6), ("Barra A630 de 10 mm","kg",990,15,8),
        ("Barra A630 de 12 mm","kg",960,23,12), ("Barra A630 de 16 mm","kg",940,18,13),
        ("Barra A630 de 20 mm","kg",940,12,11), ("Malla electrosoldada","m2",4800,9,15),
        ("Perfiles estructurales","kg",1480,8,30), ("Placas de anclaje","kg",1700,3,5)],
    "terminaciones": [
        ("Cerámica de piso","m2",9800,6,2), ("Porcelanato","m2",18200,4,12),
        ("Piso vinílico","m2",13900,6,2), ("Pavimento de caucho","m2",23000,1,4),
        ("Guardapolvo MDF","m",2300,3,1), ("Adhesivo cerámico","kg",410,2,2),
        ("Fragüe","kg",1800,1,1), ("Yeso cartón","m2",4300,5,4),
        ("Placa de fibrocemento","m2",7900,2,3), ("Cielo modular","m2",12700,1,7),
        ("Lana mineral","m2",4900,3,3), ("Membrana asfáltica","m2",8100,2,6),
        ("Impermeabilizante","L",6700,2,4), ("Pintura látex","L",4800,5,4),
        ("Esmalte al agua","L",7600,3,3), ("Sellador acrílico","L",3900,1,1),
        ("Puerta interior","un",85000,7,2), ("Puerta cortafuego","un",360000,2,5),
        ("Ventana PVC","m2",132000,8,1), ("Muro cortina","m2",239000,1,13),
        ("Vidrio templado","m2",69000,2,6), ("Cerradura","un",25500,2,1),
        ("Mueble de cocina","m",179000,8,1), ("Cubierta de granito","m2",112000,4,1),
        ("Clóset","m",146000,6,1), ("Lavamanos","un",57000,3,2),
        ("Inodoro","un",99000,3,2), ("Grifería","un",48000,3,2),
        ("Revestimiento de fachada","m2",32800,3,7), ("Señalética","un",18500,1,3)],
}
BRENT = [76,79,73,78,83,75,71,76,80,74,78,84,80,86,81,88,93,84,90,87,94,86,91,95.66]


def generar():
    azar = Random(278)
    for tipo,col in (("vivienda",3),("mall",4)):
        for grupo,items in GRUPOS.items():
            for item in items:
                nombre,unidad,precio = item[:3]
                beta = {"hormigon":.14, "acero":.025, "terminaciones":.075}[grupo]
                beta *= (1.35 if tipo=="mall" else 1) * azar.uniform(.7,1.3)
                for i,brent in enumerate(BRENT):
                    if i:
                        precio *= 1+beta*(brent/BRENT[i-1]-1)+azar.uniform(-.001,.002)
                    mes = 2024*12+11+i
                    yield ("SIMULADO", tipo, f"{mes//12}-{mes%12+1:02}", grupo, nombre, unidad,
                           round(precio,2), brent, item[col])


if __name__ == "__main__":
    with DESTINO.open("w",newline="",encoding="utf-8") as archivo:
        w = csv.writer(archivo,lineterminator="\n")
        w.writerow("origen tipo mes rubro partida unidad precio_clp brent_usd ponderador".split())
        w.writerows(generar())
