"""
Mòdul per a estratègies de test personalitzades.

Aquest fitxer conté la definició de fluxos de test específics per a aplicacions
conegudes que requereixen una lògica de login o validació particular,
evitant així falsos positius o negatius de la detecció heurística/IA.
"""

import yaml
from pathlib import Path
from typing import Protocol, List, Optional, Dict, Any, TYPE_CHECKING
from playwright.async_api import Page
from loguru import logger

from credentials_manager import CredentialsManager

if TYPE_CHECKING:  # pragma: no cover
    from playwright_automation import LoginTestResult, _PageActions


class CustomStrategy(Protocol):
    """
    Interfície (Protocol) per a estratègies de test personalitzades.
    """
    def applies_to(self, url: str, page_content: str) -> bool:
        """
        Determina si aquesta estratègia s'aplica a la URL o contingut donat.
        Retorna True si l'estratègia és adequada, False altrament.
        """
        ...

    async def execute(self, page_actions: "_PageActions") -> bool:
        """
        Executa la lògica de test personalitzada.
        Retorna True si el test ha finalitzat (amb èxit o no),
        o False si el flux estàndard ha de continuar.
        """
        ...


class DeclarativeStrategy:
    """
    Implementació d'una estratègia personalitzada basada en una definició declarativa (YAML/JSON).
    """
    def __init__(self, definition: Dict[str, Any]):
        self.name = definition.get("name", "Estratègia sense nom")
        self.match_logic = definition.get("match_logic", "OR").upper()
        self.match_conditions = definition.get("match_conditions", [])
        self.actions = definition.get("actions", [])

    def applies_to(self, url: str, page_content: str) -> bool:
        """Determina si l'estratègia s'aplica segons les condicions de 'match'."""
        if not self.match_conditions:
            return False

        results = []
        for condition in self.match_conditions:
            cond_type = condition.get("type")
            value = condition.get("value", "").lower()
            
            if cond_type == "url_contains":
                results.append(value in url.lower())
            elif cond_type == "content_contains":
                results.append(value in page_content.lower())
        
        if self.match_logic == "AND":
            return all(results)
        return any(results)

    async def execute(self, page_actions: "_PageActions") -> bool:
        """Executa la seqüència d'accions definida."""
        logger.info(f"Executant accions per a l'estratègia '{self.name}'.")
        for action in self.actions:
            action_type = action.get("type")
            
            if action_type == "skip":
                page_actions.result.login_status = "SKIPPED"
                page_actions.result.error_message = action.get("message", "Omès per estratègia personalitzada.")
                page_actions.result.steps.append({'step': f"Acció: {self.name}", 'status': 'SKIPPED', 'info': page_actions.result.error_message})
                return True # Finalitza el test

            elif action_type == "fill":
                selector = action.get("selector")
                value = self._resolve_value(action.get("value"), page_actions)
                if selector and value is not None:
                    await page_actions.page.locator(selector).fill(value)
                    page_actions.result.steps.append({'step': f"Omplir camp '{selector}'", 'status': 'OK', 'info': "Valor introduït."})

            elif action_type == "click_if_visible":
                selector = action.get("selector")
                timeout = action.get("timeout", 2000)
                if selector:
                    try:
                        locator = page_actions.page.locator(selector)
                        if await locator.is_visible(timeout=timeout):
                            await locator.click()
                            page_actions.result.steps.append({'step': f"Clic opcional a '{selector}'", 'status': 'OK', 'info': "Element visible i clicat."})
                        else:
                            page_actions.result.steps.append({'step': f"Clic opcional a '{selector}'", 'status': 'SKIPPED', 'info': "Element no visible."})
                    except Exception:
                        page_actions.result.steps.append({'step': f"Clic opcional a '{selector}'", 'status': 'SKIPPED', 'info': "Element no trobat o no visible a temps."})

            elif action_type == "click":
                selector = action.get("selector")
                if selector:
                    await page_actions.page.locator(selector).click()
                    page_actions.result.steps.append({'step': f"Clic a '{selector}'", 'status': 'OK', 'info': "Element clicat."})

            elif action_type == "wait_for_navigation":
                await page_actions.page.wait_for_load_state("networkidle")
                page_actions.result.steps.append({'step': "Esperar navegació", 'status': 'OK', 'info': f"Pàgina carregada: {page_actions.page.url}"})

            elif action_type == "wait_for_selector":
                selector = action.get("selector")
                timeout = action.get("timeout", 5000)
                if selector:
                    await page_actions.page.locator(selector).wait_for(state="visible", timeout=timeout)
                    page_actions.result.steps.append({'step': f"Esperar selector '{selector}'", 'status': 'OK', 'info': "Element visible."})

            elif action_type == "wait_for_popup":
                timeout = action.get("timeout", 5000)
                try:
                    async with page_actions.page.expect_popup(timeout=timeout) as popup_info:
                        pass
                    
                    popup_page = await popup_info.value
                    await popup_page.wait_for_load_state("networkidle")
                    
                    # Actualitzar la pàgina activa a les accions
                    page_actions.page = popup_page
                    await popup_page.bring_to_front()
                    
                    page_actions.result.steps.append({'step': "Esperar popup", 'status': 'OK', 'info': f"Popup detectat i actiu: {popup_page.url}"})
                except Exception as e:
                    page_actions.result.steps.append({'step': "Esperar popup", 'status': 'NOK', 'info': f"Error esperant popup: {e}"})

            elif action_type == "validate_login":
                # Reutilitza la lògica de validació existent
                if await page_actions.wait_for_login_response():
                    page_actions.result.login_status = "OK"
                else:
                    page_actions.result.login_status = "NOK"
                return True # Finalitza el test

        return False # El flux estàndard ha de continuar

    def _resolve_value(self, value: str, page_actions: "_PageActions") -> Optional[str]:
        """Resol placeholders com {TEST_USER}."""
        if value == "{TEST_USER}":
            user, _ = CredentialsManager().get_credentials(page_actions.settings.environment)
            return user
        if value == "{TEST_PASSWORD}":
            _, password = CredentialsManager().get_credentials(page_actions.settings.environment)
            return password
        return value


class StrategyLoader:
    """Carrega i gestiona les estratègies personalitzades des d'un fitxer."""

    def __init__(self, file_path: Path = Path("app_definitions.yaml")):
        self.file_path = file_path
        self.strategies: List[CustomStrategy] = self._load_strategies()

    def _load_strategies(self) -> List[CustomStrategy]:
        if not self.file_path.exists():
            logger.debug(f"El fitxer de definicions '{self.file_path}' no existeix. No es carregaran estratègies declaratives.")
            return []
        
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                definitions = yaml.safe_load(f)
            
            loaded_strategies = [DeclarativeStrategy(s) for s in definitions.get("strategies", [])]
            logger.info(f"S'han carregat {len(loaded_strategies)} estratègies personalitzades des de '{self.file_path}'.")
            return loaded_strategies
        except Exception as e:
            logger.error(f"No s'ha pogut carregar o interpretar el fitxer d'estratègies '{self.file_path}': {e}")
            return []

    def get_strategies(self) -> List[CustomStrategy]:
        """Retorna la llista d'estratègies carregades."""
        return self.strategies