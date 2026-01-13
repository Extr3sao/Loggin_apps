"""
Gestor de configuració centralitzat per garantir un estat coherent.

"""
"""
Gestor de configuració centralitzat per garantir un estat coherent.

Aquest mòdul implementa un patró Singleton per a la gestió de la configuració.
Totes les parts de l'aplicació han d'accedir a la configuració a través
de la instància `settings_manager` per assegurar que els canvis (com la
modificació de l'entorn des de la GUI) es propaguin de manera consistent.
"""

from typing import Literal, Optional, Dict
from loguru import logger
import threading
import json
import os
import sys
from pathlib import Path

from config import Settings, ENVIRONMENTS

class CredentialManager:
    """
    Gestiona la persistència de credencials locals per entorn.
    Guarda les dades en un fitxer JSON local (credentials.json).
    """
    def __init__(self, base_dir: Path):
        self.file_path = base_dir / "credentials.json"
        self._cache = self._load()

    def _load(self) -> Dict[str, Dict[str, str]]:
        """Carrega les credencials del disc."""
        if not self.file_path.exists():
            return {}
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error carregant credencials: {e}")
            return {}

    def save(self, env: str, user: str, password: str):
        """Guarda usuari i contrasenya per un entorn donat."""
        self._cache[env] = {"user": user, "password": password}
        try:
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(self._cache, f, indent=2)
            logger.info(f"Credencials guardades per entorn {env}")
        except Exception as e:
            logger.error(f"Error guardant credencials: {e}")

    def get(self, env: str) -> Optional[Dict[str, str]]:
        """Retorna {user, password} per l'entorn o None si no existeix."""
        return self._cache.get(env)

class SettingsManager:
    """
    Classe Singleton que gestiona una única instància de la configuració.
    Thread-safe implementation.
    Includeix gestió de credencials persitents.
    """
    _instance: Optional["SettingsManager"] = None
    _lock: threading.Lock = threading.Lock()
    _settings: "Settings"  # Type annotation for mypy
    _credential_manager: "CredentialManager"
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(SettingsManager, cls).__new__(cls)
                    cls._instance._settings = Settings()
                    # Inicialitzar CredentialManager amb el directori base de Settings
                    cls._instance._credential_manager = CredentialManager(cls._instance._settings.base_dir)
                    logger.debug("Inicialitzada nova instància de SettingsManager amb CredentialManager")
                    
                    # Forçar càrrega de credencials per l'entorn inicial definit a .env
                    initial_env = cls._instance._settings.environment
                    cls._instance.set_environment(initial_env)
        return cls._instance

    def get_settings(self) -> "Settings":
        """Retorna la instància actual de la configuració."""
        return self._settings

    def set_environment(self, env: Literal["PRE", "INT", "PRO", "formacion"]):
        """Actualitza l'entorn de manera centralitzada i carrega credencials si existeixen."""
        # Normalitzar clau d'entorn
        normalized_env = self._settings._normalize_environment_key(env)
        
        if normalized_env in ENVIRONMENTS:
            self._settings.set_environment(normalized_env)
            logger.info(f"Canvi d'entorn global a: {self._settings.environment_display_name} ({normalized_env})")
            
            # Intentar carregar credencials persistents per aquest entorn
            creds = self._credential_manager.get(normalized_env)
            if creds:
                self._settings.test_user = creds.get("user", "")
                self._settings.test_password = creds.get("password", "")
                logger.info(f"Credencials carregades automàticament per {normalized_env}")
            else:
                logger.debug(f"Cap credencial guardada per {normalized_env}, mantenint actuals/defecte.")
                
        else:
            logger.warning(f"Intent de canvi a entorn desconegut: {env}")

    def save_credentials(self, env: str, user: str, password: str):
        """Guarda credencials i les aplica si és l'entorn actual."""
        normalized_env = self._settings._normalize_environment_key(env)
        
        # Guardar a disc
        self._credential_manager.save(normalized_env, user, password)
        
        # Si estem editant l'entorn actual, aplicar canvis immediatament a la memòria
        current_env = self._settings.environment
        if normalized_env == current_env:
            self._settings.test_user = user
            self._settings.test_password = password
            logger.info("Credencials actualitzades en memòria per l'entorn actiu.")

    def get_stored_credentials(self, env: str) -> Dict[str, str]:
        """Obté credencials guardades (per UI). Retorna dict buit si no n'hi ha."""
        normalized_env = self._settings._normalize_environment_key(env)
        return self._credential_manager.get(normalized_env) or {"user": "", "password": ""}

    def reload_settings(self):
        """Força una recàrrega de la configuració (útil per hot-reload si calgués llegir de disc)"""
        # En aquest disseny, Settings llegeix de variables d'entorn al __init__.
        # Si volguéssim recarregar .env, caldria fer-ho aquí.
        pass

# Instància global exportada per facilitat d'ús
settings_manager = SettingsManager()
