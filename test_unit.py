"""
Tests unitaris per a funcions i classes de GICAR Login Tester.
Aquests tests verifiquen la lògica de negoci aïllada, com la gestió
de la configuració i les funcions d'utilitat, sense dependre
de serveis externs com el navegador o la xarxa.
"""

import pytest
from settings_manager import settings_manager
from utils import get_environment_display_info
from config import ENVIRONMENTS

@pytest.fixture(autouse=True)
def reset_settings():
    """
    Fixture per assegurar que la configuració es reinicia a un estat
    conegut abans de cada test, evitant efectes secundaris entre proves.
    """
    # Guardem l'estat original
    original_env = settings_manager.get_settings().environment
    yield
    # Restaurem l'estat original
    settings_manager.set_environment(original_env)

def test_set_environment_and_timeouts():
    """
    Verifica que en canviar l'entorn, els timeouts s'actualitzen correctament.
    Això prevé regressions si s'afegeixen o modifiquen entorns.
    """
    # Estat inicial (per defecte és 'PRO')
    settings_manager.set_environment("PRO")
    settings = settings_manager.get_settings()
    assert settings.environment == "PRO"
    assert settings.login_timeout == ENVIRONMENTS["PRO"].timeout_login

    # Canviem a 'PRE'
    settings_manager.set_environment("PRE")
    settings = settings_manager.get_settings() # Obtenim la instància actualitzada
    assert settings.environment == "PRE"
    assert settings.login_timeout == ENVIRONMENTS["PRE"].timeout_login
    assert settings.page_timeout == ENVIRONMENTS["PRE"].timeout_page

def test_get_environment_display_info():
    """Verifica que la informació de l'entorn per a la UI és correcta."""
    settings_manager.set_environment("INT")
    info = get_environment_display_info()
    assert info['name'] == "Integració"
    assert info['timeout_login'] == ENVIRONMENTS["INT"].timeout_login
    assert info['retries'] == ENVIRONMENTS["INT"].retries