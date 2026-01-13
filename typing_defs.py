"""
Aquest fitxer centralitza les definicions de tipus personalitzats per al projecte.
L'ús de TypedDict i altres tipus complexos millora la llegibilitat i permet
la verificació estàtica amb eines com mypy, evitant errors de serialització
i inconsistències en les dades.
"""

from typing import TypedDict, Literal, List, Optional


# Tipus per a l'estat del login
LoginStatus = Literal["SUCCESS", "FAILURE", "SKIPPED", "ERROR"]

# Tipus per a l'entorn d'execució
Environment = Literal["preproduccion", "integracion", "produccion", "formacion"]


class TestData(TypedDict):
    """
    Representa les dades d'una fila de l'Excel que es llegirà.
    """
    id: int
    nom_aplicacio: str
    url: str
    autentificació: str
    resultat: Optional[str]


class TestResult(TypedDict):
    """
    Estructura de dades per al resultat d'un test de login individual.
    Aquesta estructura s'utilitza per generar els informes i actualitzar l'Excel.
    """
    id: int
    nom_aplicacio: str
    url: str
    status: LoginStatus
    message: str
    screenshot_path: Optional[str]
    start_time: str
    end_time: str
    duration: float