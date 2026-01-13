"""
Capa d'abstracció per a la gestió de credencials.

Aquest mòdul desacobla la lògica de l'aplicació de la font de les credencials.
Permet implementar diferents "proveïdors" (ex: fitxer .env, JSON, Vault)
sense modificar el codi que les consumeix.

El CredentialsManager selecciona el proveïdor adequat i actua com a
únic punt d'accés a les credencials.
"""

import os
import json
from pathlib import Path
from typing import Protocol, Tuple, Optional, List
from loguru import logger


class CredentialsProvider(Protocol):
    """
    Interfície (Protocol) que han de complir tots els proveïdors de credencials.
    Defineix un mètode per obtenir les credencials d'un entorn específic.
    """
    def get_credentials(self, environment: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Retorna un tuple (usuari, contrasenya) per a l'entorn donat.
        Si no es troben credencials, retorna (None, None).
        """
        ...


class EnvFileCredentialsProvider:
    """
    Proveïdor que llegeix les credencials de les variables d'entorn
    (normalment carregades des d'un fitxer .env).
    Aquest proveïdor no distingeix per entorn, retorna sempre les mateixes.
    """
    def get_credentials(self, environment: str) -> Tuple[Optional[str], Optional[str]]:
        logger.debug(f"Intentant obtenir credencials del fitxer .env per a l'entorn '{environment}'.")
        user = os.getenv("TEST_USER")
        password = os.getenv("TEST_PASSWORD")
        if user and password:
            logger.info("Credencials carregades correctament des de variables d'entorn.")
            return user, password
        return None, None


class JsonCredentialsProvider:
    """
    Proveïdor que llegeix les credencials d'un fitxer JSON.
    El fitxer ha de tenir una estructura com:
    {
        "preproduccion": {"user": "...", "password": "..."},
        "integracion": {"user": "...", "password": "..."}
    }
    """
    def __init__(self, file_path: Path = Path("credentials.json")):
        self.file_path = file_path
        self.credentials = self._load_from_file()

    def _load_from_file(self) -> dict:
        if not self.file_path.exists():
            return {}
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                logger.info(f"Carregant credencials des de '{self.file_path}'.")
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"No s'ha pogut llegir o parsejar el fitxer de credencials JSON '{self.file_path}': {e}")
            return {}

    def get_credentials(self, environment: str) -> Tuple[Optional[str], Optional[str]]:
        env_creds = self.credentials.get(environment)
        if env_creds and "user" in env_creds and "password" in env_creds:
            logger.info(f"Credencials trobades per a l'entorn '{environment}' al fitxer JSON.")
            return env_creds["user"], env_creds["password"]
        return None, None

    def save_credentials(self, environment: str, user: str, password: str) -> None:
        """Actualitza o crea credencials al fitxer JSON."""
        self.credentials[environment] = {"user": user, "password": password}
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(self.credentials, f, ensure_ascii=False, indent=4)
            logger.info(f"Credencials per a '{environment}' guardades a '{self.file_path}'.")
        except IOError as e:
            logger.error(f"No s'han pogut guardar les credencials al fitxer JSON '{self.file_path}': {e}")
            raise


class CredentialsManager:
    """
    Orquestra els proveïdors de credencials.
    Prova cada proveïdor en ordre fins que un retorna credencials vàlides.
    """
    def __init__(self, providers: Optional[List[CredentialsProvider]] = None):
        self.providers = providers or [JsonCredentialsProvider(), EnvFileCredentialsProvider()]

    def load_credentials(self, environment: str, fallback: bool = True) -> Tuple[str, str]:
        """
        Carrega credencials per a un entorn.
        Si fallback és False, només es consulta el primer proveïdor (persistit).
        """
        for index, provider in enumerate(self.providers):
            user, password = provider.get_credentials(environment)
            if user and password:
                return user, password
            if not fallback:
                break
        logger.warning(f"No s'han trobat credencials per a l'entorn '{environment}' en cap proveïdor.")
        return "", ""

    def get_credentials(self, environment: str) -> Tuple[str, str]:
        """Alias per compatibilitat enrere."""
        return self.load_credentials(environment)

    def save_credentials(self, environment: str, user: str, password: str) -> None:
        """Desa credencials utilitzant el primer proveïdor que soporta persistència."""
        for provider in self.providers:
            if hasattr(provider, "save_credentials"):
                provider.save_credentials(environment, user, password)
                return
        raise AttributeError("Cap proveïdor configurat permet guardar credencials.")
