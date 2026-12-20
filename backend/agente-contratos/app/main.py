from bunker_shared.agente import crear_agente

from .dominio import revisar
from .respaldo import respaldar

app = crear_agente("contratos", revisar, respaldar)
