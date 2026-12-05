"""
Pydantic te permite crear un modelo "filtro". 
Tú le dices: "De todo el JSON gigante que me manda Flask, 
a mí solo me importan estos 3 o 4 datos. Valídalos y descarta el resto".
"""
from pydantic import BaseModel, ValidationError
from typing import Optional

class DatosPerson(BaseModel):
    dni: str
    name: str
    lastname: str
    member: bool
    cuota_al_dia: bool
    photo: Optional[str] = None  # Puede ser None si no tiene foto cargada