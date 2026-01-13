import asyncio
import os
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple, Callable
import pandas as pd
from loguru import logger

from config import NODE_CONFIG
from utils import (
    generate_timestamp, save_json_data, get_dependency_versions, 
    validate_url, is_gicar_auth_required, apply_filter
)
from settings_manager import settings_manager
from node_coverage import NodeCoverageManager
from repositories.models import NodeCoverageResult

# Importar nous mòduls modulars
from automation.models import LoginTestResult
from automation.core.browser_manager import BrowserManager
from automation.core.page_actions import _PageActions
from automation.core.detector import LoginDetector
from automation.handlers.ai_handler import AIHandler

class PlaywrightAutomation:
    """Orquestrador modular per a l'automatització amb Playwright"""
    
    def __init__(self, message_queue: Optional[Any] = None):
        self.message_queue = message_queue
        self.browser_mgr = BrowserManager(message_queue)
        self.detector = LoginDetector()
        self.ai_handler = AIHandler()
        self.settings = settings_manager.get_settings()
        
    def _log_message(self, message: str, level: str = "info"):
        if self.message_queue:
            if level == "error": self.message_queue.put(('error', message))
            else: self.message_queue.put(('status', message))
        else: getattr(logger, level)(message)

    def _modify_url_for_env(self, url: str) -> str:
        """Modifica la URL segons l'entorn (PRE/INT)"""
        if not url: return ""
        env = self.settings.environment.upper()
        if env == "INT" and ".gencat.cat" in url:
            return url.replace("https://", "https://integracio.", 1).replace(".gencat.cat", ".intranet.gencat.cat", 1)
        elif env == "PRE" and "https://" in url:
            return url.replace("https://", "https://preproduccio.", 1)
        return url

    async def run_single_test(self, test_data: Dict[str, Any], page: Any, context: Any, har_path: Optional[Path] = None) -> LoginTestResult:
        """Executa un test individual utilitzant els components modulars"""
        result = LoginTestResult(test_data['id'])
        result.environment = self.settings.environment
        start_time = datetime.now()
        
        try:
            result.nom_aplicacio = test_data.get('nom aplicació', '')
            url = self._modify_url_for_env(test_data.get('url', ''))
            result.url = url
            
            if not validate_url(url): raise ValueError(f"URL no vàlida: {url}")

            self._log_message(f"Processant {test_data['id']} - {result.nom_aplicacio}")
            
            page_actions = _PageActions(page, result, self.message_queue)
            await page_actions.navigate_to_page(url)
            
            if "gicar" not in page.url.lower():
                result.login_status = "SKIPPED"
                result.error_message = "No s'ha detectat redirecció GICAR."
                if self.settings.detailed_logging:
                    self._log_message(f"⚠️ {test_data['id']}: No s'ha detectat GICAR. URL actual: {page.url}", "warning")
                # Capturar pantalla per veure on ha navegat realment
                result.login_screenshot = await page_actions._take_screenshot("skipped_no_gicar")
                return result

            if self.settings.detailed_logging:
                self._log_message(f"🔍 {test_data['id']}: GICAR detectat: {page.url}")

            # Detecció de formulari
            selectors = await self.detector.detect(page)
            if all(selectors.get(k) for k in ['userInput', 'passwordInput', 'submitButton']):
                result.auth_detected = "gicar"
                result.selector_data = selectors
                
                if self.settings.detailed_logging:
                    self._log_message(f"📝 {test_data['id']}: Formulari detectat amb selectors: {selectors}")

                # Executar login
                login_success = await page_actions.execute_login(selectors)
                if login_success:
                    result.login_status = "OK"
                    result.login_timestamp = generate_timestamp()
                    
                    if self.settings.detailed_logging:
                        title = await page.title()
                        self._log_message(f"✅ {test_data['id']}: Login exitós. Títol: {title}")
                        self._log_message(f"🔗 {test_data['id']}: URL final: {page.url}")
                    # Resum amb IA
                    if self.settings.ai_enabled:
                        result.page_summary = await self.ai_handler.gemini.summarize_page_content(await page.content())
                    result.login_screenshot = await page_actions._take_screenshot("login")
                    await page_actions.try_logout()
                else:
                    # Intentar Auto-healing si falla
                    healed_selectors = await self.ai_handler.attempt_auto_healing(page, page_actions, Exception("Login failed"), selectors)
                    if healed_selectors:
                        login_success = await page_actions.execute_login(healed_selectors)
                        if login_success: result.login_status = "OK (Healed)"
                    
                    if result.login_status != "OK (Healed)":
                        result.login_status = "NOK"
                        result.login_screenshot = await page_actions._take_screenshot("login_failed")
            else:
                result.login_status = "NOK"
                result.error_message = "No s'ha trobat el formulari de login."

        except Exception as e:
            result.login_status = "NOK"
            result.error_message = str(e)
            logger.error(f"Error en test {test_data['id']}: {e}")
        
        finally:
            result.processing_time = (datetime.now() - start_time).total_seconds()
            result.final_url = page.url
            try: result.page_title = await page.title()
            except: pass
            
            # Neteja de HAR
            if har_path and har_path.exists() and result.login_status != "NOK":
                har_path.unlink()
        
        return result

    async def save_result_json(self, result: LoginTestResult):
        """Guarda el resultat en format JSON"""
        try:
            timestamp = generate_timestamp()
            json_path = self.settings.get_json_path(result.test_id, timestamp)
            save_json_data(result.to_dict(), json_path)
        except Exception as e:
            logger.error(f"Error guardant JSON: {e}")

async def run_login_tests(excel_path: Path,
                          message_queue: Optional[Any] = None,
                          progress_callback: Optional[Callable] = None,
                          filter_column: Optional[str] = None,
                          filter_value: Optional[str] = None,
                          exact_match: bool = False,
                          concurrency_limit: int = 1,
                          repositories: Optional[List[Any]] = None,
                          stop_event: Optional[asyncio.Event] = None,
                          node_coverage_mode: bool = False,
                          selected_ids: Optional[List[str]] = None) -> Tuple[List[LoginTestResult], Dict[str, Any]]:
    """Funció principal (entrypoint) refactoritzada"""
    automation = PlaywrightAutomation(message_queue)
    results = []
    
    # Llegir i filtrar tests
    df = pd.read_excel(excel_path)
    df.columns = [col.strip().lower() for col in df.columns]

    # Aplicar filtratge
    if selected_ids:
        # Prioritat màxima: selecció directa a la UI (AgGrid)
        # Convertim columnes d'ID a string per comparar correctament
        df['id_str'] = df['id'].astype(str).str.strip()
        df_filtered = df[df['id_str'].isin([str(sid).strip() for sid in selected_ids])]
        df_filtered = df_filtered.drop(columns=['id_str'])
        
        if message_queue:
            message_queue.put(('log', 'info', f"📍 Aplicant selecció directa de la taula: {len(df_filtered)} tests."))
    else:
        # Filtrat estàndard per text/columna
        df_filtered = apply_filter(df, filter_column, filter_value, exact_match)
    
    # Capturar timestamp d'inici ABANS d'executar els tests
    execution_start_time = datetime.now()
    
    await automation.browser_mgr.setup()
    semaphore = asyncio.Semaphore(concurrency_limit)
    total_count = len(df_filtered)

    async def task(test_data, index):
        async with semaphore:
            test_id = str(test_data.get('id', ''))
            
            if progress_callback:
                progress_callback((index + 1) / total_count * 100, f"Processant {test_id}...")

            if node_coverage_mode:
                # Crear funció de login per passar al NodeCoverageManager
                async def login_callback(page):
                    """Intenta fer login durant la detecció de nodes"""
                    try:
                        # Detectar formulari de login
                        selectors = await automation.detector.detect(page)
                        if all(selectors.get(k) for k in ['userInput', 'passwordInput', 'submitButton']):
                            # Crear un LoginTestResult temporal per evitar errors de NoneType
                            temp_result = LoginTestResult(test_id)
                            
                            # Executar login
                            page_actions = _PageActions(page, temp_result, automation.message_queue)
                            login_success = await page_actions.execute_login(selectors)
                            
                            if login_success:
                                # Esperar una mica per veure el resultat
                                await page.wait_for_timeout(2000)
                                
                                # Captura de confirmació d'accés
                                try:
                                    screenshot_dir = automation.settings.reports_dir / "screenshots"
                                    screenshot_dir.mkdir(parents=True, exist_ok=True)
                                    timestamp = datetime.now().strftime("%H%M%S")
                                    screenshot_path = screenshot_dir / f"login_success_{test_id}_{timestamp}.png"
                                    await page.screenshot(path=str(screenshot_path))
                                    
                                    if automation.message_queue:
                                        automation.message_queue.put(('screenshot', str(screenshot_path), test_id))
                                        automation.message_queue.put(('log', 'info', f"✅ Login exitós - Captura guardada"))
                                except Exception as e_screenshot:
                                    logger.debug(f"No s'ha pogut capturar screenshot de confirmació: {e_screenshot}")
                    except Exception as e:
                        logger.debug(f"No s'ha pogut fer login en mode cobertura: {e}")
                
                manager = NodeCoverageManager(
                    automation.settings.environment, 
                    automation.browser_mgr.browser, 
                    automation.settings.reports_dir/"screenshots", 
                    automation.message_queue, 
                    test_id
                )
                # Passar login_callback al check_coverage
                cov_res = await manager.check_coverage(
                    automation._modify_url_for_env(test_data.get('url', '')),
                    login_callback=login_callback
                )
                
                # Crear LoginTestResult amb TOTS els camps necessaris
                res = LoginTestResult(test_id)
                res.environment = automation.settings.environment
                res.nom_aplicacio = test_data.get('nom aplicació', test_data.get('nom_aplicacio', 'Sense nom'))
                res.url = test_data.get('url', '')
                res.login_status = cov_res.coverage_status
                res.logout_status = 'N/A'
                res.error_message = f"Cobertura: {len(cov_res.nodes_seen)}/{cov_res.expected_nodes} nodes" if cov_res.coverage_status != 'COBERTURA TOTAL' else ''
                res.processing_time = cov_res.duration
                res.page_title = cov_res.page_title
                res.detected_nodes = cov_res.nodes_seen
                res.node_coverage_info = {
                    "expected": cov_res.expected_nodes,
                    "seen": len(cov_res.nodes_seen),
                    "ratio": cov_res.coverage_ratio,
                    "status": cov_res.coverage_status,
                    "attempts": len(cov_res.node_details)
                }
                res.node_attempts = [
                    {
                        'attempt_number': att.attempt_number,
                        'node_id': att.node_id,
                        'detection_method': att.detection_method,
                        'status_code': att.status_code,
                        'response_time_ms': att.response_time_ms,
                        'screenshot_path': att.screenshot_path,
                        'app_screenshot_path': att.app_screenshot_path
                    } for att in cov_res.node_details
                ]
                
                # Assignar captura principal per al report PDF
                if cov_res.node_details:
                    # Buscar primera captura d'aplicació ("after_login") que és la real post-login
                    for att in cov_res.node_details:
                        if att.app_screenshot_path:
                            res.login_screenshot = att.app_screenshot_path
                            break
                    
                    # Fallback si no hi ha app_screenshot_path, buscar per nom de fitxer (per compatibilitat)
                    if not res.login_screenshot:
                        for att in cov_res.node_details:
                            if att.screenshot_path and "after_login" in str(att.screenshot_path):
                                res.login_screenshot = att.screenshot_path
                                break
                    
                    # Si encara no n'hi ha cap, agafar l'última de detecció
                    if not res.login_screenshot:
                        for att in reversed(cov_res.node_details):
                            if att.screenshot_path:
                                res.login_screenshot = att.screenshot_path
                                break
                
                return res
            else:
                page, ctx, har = await automation.browser_mgr.create_context(test_id)
                res = await automation.run_single_test(test_data, page, ctx, har)
                await automation.save_result_json(res)
                
                # NO guardar aquí individualment - es guardarà tot al final
                
                await page.close()
                await ctx.close()
                return res

    tasks = [task(row.to_dict(), i) for i, (_, row) in enumerate(df_filtered.iterrows())]
    results = await asyncio.gather(*tasks)
    
    await automation.browser_mgr.cleanup()
    
    # Capturar timestamp de fi DESPRÉS d'executar els tests
    execution_end_time = datetime.now()
    
    metadata = {
        'total_tests': len(results),
        'start_time': execution_start_time.isoformat(),
        'end_time': execution_end_time.isoformat(),
        'environment': automation.settings.environment,
        'app_version': '1.1.0',
        'browser_version': 'Chromium'
    }
    
    # Guardar TOTS els resultats en un únic fitxer Excel/DB al final
    if repositories:
        valid_results = [r for r in results if r is not None]
        for repo in repositories:
            try:
                repo.save_results(valid_results, metadata)
                logger.info(f"Tots els resultats guardats a {type(repo).__name__}")
            except Exception as e:
                logger.error(f"Error guardant tots els resultats al repositori {type(repo).__name__}: {e}")
    
    return [r for r in results if r is not None], metadata
