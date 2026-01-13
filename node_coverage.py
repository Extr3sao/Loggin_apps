"""
Gestor de cobertura de nodes.
Sprint 2 - Tasca 2.2 i 2.3
"""
import asyncio
import logging
import os
from pathlib import Path
from typing import Set, List, Optional, Callable, Awaitable, Any
from datetime import datetime
from urllib.parse import urlparse
from playwright.async_api import Browser, BrowserContext, Page

from config import NODE_CONFIG, NodeConfig
from settings_manager import settings_manager
from repositories.models import NodeCoverageResult, NodeAttempt
from node_detection import NodeDetector

logger = logging.getLogger(__name__)

class NodeCoverageManager:
    """Gestiona la lògica per intentar accedir a tots els nodes d'un entorn."""

    def __init__(self, environment: str, browser: Browser, output_dir: Optional[Path] = None, message_queue: Optional[Any] = None, test_id: str = "Unknown", fast_mode: bool = False):
        """
        Args:
            environment: Nom de l'entorn (PRO, PRE, INT, etc.)
            browser: Instància de Browser de Playwright
            output_dir: Directori on guardar screenshots (opcional)
            message_queue: Cua per enviar missatges a la UI en temps real
            test_id: Identificador del test per als logs
            fast_mode: Si True, salta el login i navega directament a webapps.html per detectar nodes més ràpidament
        """
        self.environment = environment
        self.browser = browser
        self.output_dir = output_dir
        self.message_queue = message_queue
        self.test_id = test_id
        self.fast_mode = fast_mode
        
        # Carregar configuració (si no existeix, fallback a INT per seguretat)
        self.config: NodeConfig = NODE_CONFIG.get(environment, NODE_CONFIG.get("INT"))
        if not self.config:
             raise ValueError(f"No hi ha configuració de nodes per l'entorn: {environment}")

        self.detector = NodeDetector(self.config)

    async def check_coverage(self, url: str, login_callback: Optional[Callable[[Page], Awaitable[bool]]] = None) -> NodeCoverageResult:
        """
        Executa el bucle de comprovació de cobertura per a una URL donada.
        
        Args:
            url: URL a comprovar
            login_callback: Funció opcional async que rep la Page i realitza el login
        """
        start_time = asyncio.get_event_loop().time()
        nodes_seen: Set[str] = set()
        attempts: List[NodeAttempt] = []
        consecutive_same_node = 0
        last_node_str = None
        captured_page_title = ""
        
        logger.info(f"Iniciant comprovació de cobertura de nodes per {url} a {self.environment}")
        if self.message_queue:
            self.message_queue.put(('log', 'info', f"Iniciant cobertura ({self.environment}) per: {url}"))
            self.message_queue.put(('log', 'info', f"Nodes esperats: {self.config.expected_nodes}"))

        for i in range(1, self.config.max_attempts + 1):
            # 1. Comprovar condicions de parada
            current_time = asyncio.get_event_loop().time()
            elapsed_time = current_time - start_time
            
            # LOG DE DEBUG: Estat actual
            debug_msg = f"Intent {i}/{self.config.max_attempts}: Nodes={len(nodes_seen)}/{self.config.expected_nodes}, Consecutius={consecutive_same_node}/{self.config.consecutive_same_node_limit}, Temps={elapsed_time:.1f}s/{self.config.timeout}s"
            logger.debug(debug_msg)
            if self.message_queue:
                self.message_queue.put(('log', 'debug', debug_msg))
            
            if elapsed_time > self.config.timeout:
                msg = f"⏱️ Timeout excedit: {elapsed_time:.1f}s > {self.config.timeout}s"
                logger.warning(msg)
                if self.message_queue: self.message_queue.put(('log', 'warning', msg))
                break
                
            if len(nodes_seen) >= self.config.expected_nodes:
                msg = f"✅ Tots els nodes esperats detectats: {len(nodes_seen)}/{self.config.expected_nodes}"
                logger.info(msg)
                if self.message_queue: self.message_queue.put(('log', 'info', msg))
                break

            if consecutive_same_node >= self.config.consecutive_same_node_limit:
                msg = f"🔒 Sessió sticky detectada: {consecutive_same_node} intents consecutius al node '{last_node_str}'"
                logger.warning(msg)
                if self.message_queue: self.message_queue.put(('log', 'warning', msg))
                break

            # 2. Executar intent
            attempt_start = asyncio.get_event_loop().time()
            context = await self._create_fresh_context()
            page = await context.new_page()
            
            node_id = "unknown"
            status_code = 0
            screenshot_path = None
            
            try:
                # FASE 1 i 2: Navegació i Login (o mode ràpid)
                if self.fast_mode:
                    # MODE RÀPID: Navegar directament a webapps.html
                    parsed_url = urlparse(url)
                    webapps_url = f"{parsed_url.scheme}://{parsed_url.netloc}/webapps.html"
                    
                    logger.info(f"Intent {i} (MODE RÀPID): Navegant directament a {webapps_url}")
                    response = await page.goto(webapps_url, wait_until="networkidle", timeout=5000)
                    
                    if response:
                        status_code = response.status
                    
                    await page.wait_for_timeout(300)
                else:
                    # MODE NORMAL: Navegar a l'aplicació i fer login si cal
                    logger.info(f"Intent {i}: Navegant a {url}")
                    response = await page.goto(url, wait_until="networkidle", timeout=8000)
                    
                    if response:
                        status_code = response.status
                    
                    # Esperar que la pàgina redirigeixi a GICAR si cal (reduït)
                    await page.wait_for_timeout(500)
                    
                    # FASE 2: Executar Login si estem a GICAR
                    login_success = False
                    app_screenshot_path = None
                    
                    if login_callback and "gicar" in page.url.lower():
                        try:
                            logger.info(f"Detectat GICAR, intentant login...")
                            await login_callback(page)
                            login_success = True
                            logger.info(f"Login exitós")
                            
                            # Capturar pantalla de l'aplicació després del login
                            if self.output_dir:
                                app_screenshot_path = await self._capture_node_screenshot(page, "app", i, suffix="after_login")
                                logger.info(f"Captura de l'aplicació guardada: {app_screenshot_path}")
                        except Exception as e_login:
                            logger.error(f"Error executant login: {e_login}")
                        if self.output_dir:
                            app_screenshot_path = await self._capture_node_screenshot(page, "app", i, suffix="no_gicar")
                    
                    # Capturar títol de la pàgina si encara no el tenim
                    if not captured_page_title:
                        try:
                            captured_page_title = await page.title()
                        except:
                            pass
                    
                    # FASE 3: Navegar a /webapps.html per detectar el node
                    parsed_url = urlparse(url)
                    webapps_url = f"{parsed_url.scheme}://{parsed_url.netloc}/webapps.html"
                    
                    logger.info(f"Navegant a {webapps_url} per detectar node...")
                    await page.goto(webapps_url, wait_until="networkidle", timeout=5000)
                    await page.wait_for_timeout(300)
                
                # Detectar node
                detection_result = await self.detector.detect(page)
                node_id = detection_result.node_id
                
                settings = settings_manager.get_settings()
                if settings.detailed_logging:
                    logger.info(f"Node detectat: {node_id} via {detection_result.detection_method}")
                    if self.message_queue:
                        self.message_queue.put(('log', 'debug', f"🔍 Intent {i}: Node {node_id} detectat via {detection_result.detection_method}"))
                        self.message_queue.put(('log', 'debug', f"📄 Títol pàgina: '{captured_page_title}'"))
                        self.message_queue.put(('log', 'debug', f"🌐 URL actual: {page.url}"))
                else:
                    logger.info(f"Node detectat: {node_id}")
                
                # Capturar screenshot del node
                screenshot_path = None
                if self.output_dir:
                    screenshot_path = await self._capture_node_screenshot(page, node_id, i, suffix="node_detection")


                # Actualitzar comptadors
                if node_id != "unknown":
                    nodes_seen.add(node_id)
                    
                    if node_id == last_node_str:
                        consecutive_same_node += 1
                    else:
                        consecutive_same_node = 1
                        last_node_str = node_id
                
            except Exception as e:
                logger.error(f"Error en intent {i}: {e}")
                status_code = 500 if status_code == 0 else status_code
            finally:
                attempt_end = asyncio.get_event_loop().time()
                duration_ms = (attempt_end - attempt_start) * 1000
                
                # Registrar intent
                attempt = NodeAttempt(
                    attempt_number=i,
                    node_id=node_id,
                    status_code=status_code,
                    response_time_ms=duration_ms,
                    timestamp=datetime.now().isoformat(),
                    detection_method=detection_result.detection_method if 'detection_result' in locals() else "unknown",
                    raw_indicator=detection_result.raw_indicator if 'detection_result' in locals() else "unknown",
                    screenshot_path=screenshot_path,
                    app_screenshot_path=app_screenshot_path
                )
                attempts.append(attempt)
                
                # LOG EN TEMPS REAL A LA UI
                if self.message_queue:
                    status_icon = "OK" if status_code < 400 and node_id != "unknown" else "NOK"
                    log_msg = f"• Intent {i}: Node: {node_id}, Temps: {duration_ms:.0f}ms ({status_icon})"
                    self.message_queue.put(('log', 'info', log_msg))
                    
                    if screenshot_path:
                        self.message_queue.put(('screenshot', screenshot_path, self.test_id))

                await context.close()
                await asyncio.sleep(0.1)

        # 3. Preparar resultats finals
        total_duration = asyncio.get_event_loop().time() - start_time
        coverage_ratio = len(nodes_seen) / self.config.expected_nodes if self.config.expected_nodes > 0 else 0.0
        
        status = self._determine_status(nodes_seen, consecutive_same_node)

        return NodeCoverageResult(
            url=url,
            environment=self.environment,
            expected_nodes=self.config.expected_nodes,
            nodes_seen=list(nodes_seen),
            coverage_ratio=coverage_ratio,
            coverage_status=status,
            attempts=len(attempts),
            node_details=attempts,
            duration=total_duration,
            page_title=captured_page_title
        )


        
    async def _create_fresh_context(self) -> BrowserContext:
        """Creates a new, clean browser context (no previous cache/cookies)."""
        context = await self.browser.new_context(
            ignore_https_errors=True,
            java_script_enabled=True
        )
        return context

    async def _capture_node_screenshot(self, page: Page, node_id: str, attempt_num: int, suffix: str = "") -> str:
        """Captura un screenshot del node detectat."""
        if not self.output_dir:
             return None
             
        try:
             # Assegurar que el directori existeix
             self.output_dir.mkdir(parents=True, exist_ok=True)
             
             timestamp = datetime.now().strftime("%H%M%S")
             suffix_str = f"_{suffix}" if suffix else ""
             filename = f"node_{node_id}_att{attempt_num}{suffix_str}_{timestamp}.png"
             file_path = self.output_dir / filename
             
             await page.screenshot(path=str(file_path))
             return str(file_path)
        except Exception as e:
             logger.warning(f"No s'ha pogut capturar screenshot per {node_id}: {e}")
             return None

    def _add_cache_buster(self, url: str) -> str:
        """Afegeix un paràmetre únic a la URL per evitar cache."""
        separator = "&" if "?" in url else "?"
        import time
        timestamp = int(time.time() * 1000)
        return f"{url}{separator}_nc={timestamp}"
        
    def _determine_status(self, nodes_seen: Set[str], consecutive_sticky: int) -> str:
        """Determina l'estat final de la cobertura."""
        if len(nodes_seen) >= self.config.expected_nodes:
            return "COBERTURA TOTAL"
        elif consecutive_sticky >= self.config.consecutive_same_node_limit:
            return "INCONCLUSIU" 
        elif len(nodes_seen) > 0:
            return "COBERTURA PARCIAL"
        else:
            return "SENSE COBERTURA"
