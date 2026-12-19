from bunker_shared.agente import crear_agente

from .dominio import revisar

app = crear_agente("planificacion", revisar)
