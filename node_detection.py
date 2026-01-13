"""
Mòdul de detecció de nodes per GICAR Login Tester.
Sprint 1 - Tasca 1.3
"""
import re
import logging
from typing import Optional, List
from playwright.async_api import Page, Response, BrowserContext
from repositories.models import NodeDetectionResult
from config import NodeConfig

logger = logging.getLogger(__name__)

class NodeDetector:
    """Detecta en quin node del clúster s'està executant la petició."""
    
    # Patrons per defecte si no s'especifiquen altres
    DEFAULT_PATTERNS = [
        re.compile(r"T'està responent l'Apache\s*\"([a-zA-Z0-9]+)\"", re.IGNORECASE),
        re.compile(r"Frontal:\s*(node\d+)", re.IGNORECASE),
        re.compile(r"Server:\s*(node\d+)", re.IGNORECASE),
        re.compile(r"Node:\s*(node\d+)", re.IGNORECASE),
        re.compile(r"Srv:\s*(node\d+)", re.IGNORECASE)
    ]

    def __init__(self, config: NodeConfig):
        """
        Inicialitza el detector de nodes.
        
        Args:
            config: Configuració de nodes (NodeConfig) per a l'entorn actual
        """
        self.config = config
        self.patterns = self.DEFAULT_PATTERNS

    async def detect(self, page: Page) -> NodeDetectionResult:
        """
        Intenta detectar el node actual utilitzant els mètodes disponibles en ordre (Fallback).
        
        1. HTML Diagnòstic
        2. HTTP Headers
        3. Cookies
        
        Args:
            page: Objecte Page de Playwright actiu
            
        Returns:
            NodeDetectionResult amb la informació detectada
        """
        if not self.config.diagnostic_url:
            return NodeDetectionResult("unknown", "unknown", "No diagnostic URL", 0.0)

        timeout = getattr(self.config, "timeout", 5.0)
        
        import asyncio
        try:
            return await asyncio.wait_for(self._detect_core(page), timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning(f"Timeout global excedit ({timeout}s) en la detecció de nodes")
            return NodeDetectionResult("unknown", "unknown", f"Timeout global {timeout}s", 0.0)
        except Exception as e:
            logger.error(f"Error inesperat en detecció: {e}")
            return NodeDetectionResult("unknown", "unknown", f"Error: {str(e)}", 0.0)

    async def detect_parallel(self, page: Page, response: Optional[Response] = None) -> NodeDetectionResult:
        """
        Executa tots els mètodes de detecció en paral·lel per accelerar el procés.
        
        Args:
            page: Objecte Page de Playwright actiu
            response: Resposta HTTP opcional (si ja s'ha navegat)
            
        Returns:
            NodeDetectionResult amb la informació detectada
        """
        import asyncio
        
        # Crear tasques per executar en paral·lel
        tasks = [
            self._detect_from_content(page),
            self._detect_from_cookies(page.context)
        ]
        
        # Afegir detecció de headers si tenim resposta
        if response:
            tasks.append(self._detect_from_headers(response))
        
        try:
            # Executar totes les deteccions en paral·lel
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Processar resultats en ordre de prioritat
            # 1. HTML (més confiable)
            if results[0] and not isinstance(results[0], Exception):
                return NodeDetectionResult(results[0], "html", "Found in HTML body", 1.0)
            
            # 2. Headers (si disponible)
            if response and len(results) > 2 and results[2] and not isinstance(results[2], Exception):
                return NodeDetectionResult(results[2], "header", "Found in HTTP Headers", 0.9)
            
            # 3. Cookies
            if results[1] and not isinstance(results[1], Exception):
                return NodeDetectionResult(results[1], "cookie", "Found in Cookies", 0.8)
            
        except Exception as e:
            logger.error(f"Error en detecció paral·lela: {e}")
        
        return NodeDetectionResult("unknown", "unknown", "None", 0.0)

    async def _detect_core(self, page: Page) -> NodeDetectionResult:
        """Lògica interna de detecció sense el wrapper de timeout global."""
        response = None
        try:
            logger.debug(f"Navegant a URL diagnòstic: {self.config.diagnostic_url}")
            # Navegar i capturar la resposta (fem que el timeout aquí sigui una mica menor per donar espai al global)
            nav_timeout = max(1000, (getattr(self.config, "timeout", 5.0) * 1000) - 500)
            response = await page.goto(self.config.diagnostic_url, wait_until="domcontentloaded", timeout=nav_timeout)
        except Exception as e:
            logger.warning(f"Error navegant a URL diagnòstic: {e}")

        # 1. Fallback: Contingut HTML (Mètode preferit)
        node_id = await self._detect_from_content(page)
        if node_id:
            return NodeDetectionResult(node_id, "html", "Found in HTML body", 1.0)

        # 2. Fallback: Headers HTTP
        if response:
            node_id = await self._detect_from_headers(response)
            if node_id:
                return NodeDetectionResult(node_id, "header", "Found in HTTP Headers", 0.9)

        # 3. Fallback: Cookies
        node_id = await self._detect_from_cookies(page.context)
        if node_id:
            return NodeDetectionResult(node_id, "cookie", "Found in Cookies", 0.8)

        return NodeDetectionResult(
            node_id="unknown",
            detection_method="unknown",
            raw_indicator="None",
            confidence=0.0
        )

    async def _detect_from_content(self, page: Page) -> Optional[str]:
        """Cerca patrons en el contingut HTML de la pàgina actual."""
        try:
            # Preferim inner_text per evitar tags HTML, però fallback a content
            try:
                content = await page.inner_text("body")
            except Exception:
                content = await page.content()
            
            for pattern in self.patterns:
                match = pattern.search(content)
                if match:
                    node_id = match.group(1).lower()
                    logger.info(f"Node detectat via HTML: {node_id}")
                    return node_id
        except Exception as e:
            logger.warning(f"Error en detecció HTML: {e}")
        return None

    async def _detect_from_headers(self, response: Response) -> Optional[str]:
        """Analitza els headers de la resposta HTTP."""
        try:
            headers = await response.all_headers()
            # Headers típics de load balancers o servidors
            target_headers = ["x-server", "x-node", "server", "srv", "x-backend"]
            
            for name, value in headers.items():
                if name.lower() in target_headers:
                    # Comprovem si el valor sembla un node_id (nodeX)
                    match = re.search(r"(node\d+)", value, re.IGNORECASE)
                    if match:
                        node_id = match.group(1).lower()
                        logger.info(f"Node detectat via Header {name}: {node_id}")
                        return node_id
        except Exception as e:
            logger.warning(f"Error en detecció Headers: {e}")
        return None

    async def _detect_from_cookies(self, context: BrowserContext) -> Optional[str]:
        """Analitza les cookies del context del navegador."""
        try:
            cookies = await context.cookies()
            # Cookies típiques d'afinitat
            target_cookies = ["route", "serverid", "jsessionid", "bigipserver"]
            
            for cookie in cookies:
                name = cookie["name"].lower()
                value = cookie["value"]
                
                if name in target_cookies:
                    # Cas especial JSESSIONID sovint té el node al final després d'un punt
                    if "jsessionid" in name and "." in value:
                        parts = value.split(".")
                        potential_node = parts[-1]
                        match = re.search(r"(node\d+)", potential_node, re.IGNORECASE)
                        if match:
                            return match.group(1).lower()
                            
                    # Casos generals: busquem 'nodeX' en el valor
                    match = re.search(r"(node\d+)", value, re.IGNORECASE)
                    if match:
                        node_id = match.group(1).lower()
                        logger.info(f"Node detectat via Cookie {name}: {node_id}")
                        return node_id
        except Exception as e:
            logger.warning(f"Error en detecció Cookies: {e}")
        return None
