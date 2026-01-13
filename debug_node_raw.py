
import asyncio
import logging
import re
from playwright.async_api import async_playwright

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Config
DIAGNOSTIC_URL = "https://aplicacions.gestioeducativa.gencat.cat/webapps.html"
MAIN_URL = "https://aplicacions.gestioeducativa.gencat.cat/"

# Regex patterns from node_detection.py
PATTERNS = [
    re.compile(r"Frontal:\s*(node\d+)", re.IGNORECASE),
    re.compile(r"Server:\s*(node\d+)", re.IGNORECASE),
    re.compile(r"Node:\s*(node\d+)", re.IGNORECASE),
    re.compile(r"Srv:\s*(node\d+)", re.IGNORECASE)
]

async def debug_node_detection():
    logger.info("Starting raw node detection debug v3...")
    
    async with async_playwright() as p:
        # Launch browser (headless=False to see what happens and because headless might have proxy issues)
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(ignore_https_errors=True)
        page = await context.new_page()

        # TEST 0: Connectivity Check
        logger.info("\n=== TEST 0: Connectivity Check (www.gencat.cat) ===")
        try:
            response = await page.goto("https://www.gencat.cat", wait_until="domcontentloaded", timeout=10000)
            if response:
                logger.info(f"Status: {response.status}")
                logger.info(f"Title: {await page.title()}")
            else:
                logger.error("No response for www.gencat.cat")
        except Exception as e:
            logger.error(f"Connectivity check failed: {e}")

        # TEST 1: Diagnostic URL
        logger.info(f"\n=== TEST 1: Diagnostic URL ({DIAGNOSTIC_URL}) ===")
        try:
            response = await page.goto(DIAGNOSTIC_URL, wait_until="domcontentloaded", timeout=30000)
            if response:
                logger.info(f"Status: {response.status}")
                await analyze_page(page, response, context)
            else:
                logger.error("No response received for Diagnostic URL.")
        except Exception as e:
            logger.error(f"Error accessing Diagnostic URL: {e}")

        # TEST 2: Main URL
        logger.info(f"\n=== TEST 2: Main URL ({MAIN_URL}) ===")
        try:
            response = await page.goto(MAIN_URL, wait_until="domcontentloaded", timeout=30000)
            if response:
                logger.info(f"Status: {response.status}")
                await analyze_page(page, response, context)
            else:
                logger.error("No response received for Main URL.")
        except Exception as e:
            logger.error(f"Error accessing Main URL: {e}")

        await browser.close()
        logger.info("\nBrowser closed.")

async def analyze_page(page, response, context):
    # 1. Headers
    logger.info("--- HEADERS ANALYSIS ---")
    headers = await response.all_headers()
    target_headers = ["x-server", "x-node", "server", "srv", "x-backend", "via", "x-powered-by"]
    
    found_header_node = False
    for k, v in headers.items():
        if k.lower() in target_headers:
            logger.info(f"[HEADER HIT] {k}: {v}")
            # Try to match node in header value
            match = re.search(r"(node\d+)", v, re.IGNORECASE)
            if match:
                 logger.info(f"   -> NODE FOUND IN HEADER: {match.group(1)}")
                 found_header_node = True
        elif "node" in k.lower() or "node" in v.lower():
             logger.info(f"[POTENTIAL HEADER] {k}: {v}")

    if not found_header_node:
        logger.info("No obvious node info found in targeted headers.")

    # 2. Cookies
    logger.info("--- COOKIES ANALYSIS ---")
    cookies = await context.cookies()
    target_cookies = ["route", "serverid", "jsessionid", "bigipserver", "f5_cspm"]
    
    found_cookie_node = False
    for cookie in cookies:
        name = cookie["name"].lower()
        value = cookie["value"]
        
        if any(t in name for t in target_cookies):
            logger.info(f"[COOKIE HIT] {name}: {value}")
            
            # Special logic for JSESSIONID
            if "jsessionid" in name and "." in value:
                parts = value.split(".")
                potential_node = parts[-1]
                match = re.search(r"(node\d+)", potential_node, re.IGNORECASE)
                if match:
                    logger.info(f"   -> NODE FOUND IN JSESSIONID: {match.group(1)}")
                    found_cookie_node = True
            
            # General check
            match = re.search(r"(node\d+)", value, re.IGNORECASE)
            if match:
                logger.info(f"   -> NODE FOUND IN COOKIE VALUE: {match.group(1)}")
                found_cookie_node = True
        elif "node" in name or "node" in value:
            logger.info(f"[POTENTIAL COOKIE] {name}: {value}")

    if not found_cookie_node:
        logger.info("No obvious node info found in targeted cookies.")

    # 3. Content Pattern Check
    logger.info("--- HTML CONTENT ANALYSIS ---")
    try:
        # Get raw content
        content = await page.content()
        # Get text content (simulated render)
        inner_text = await page.inner_text("body")
        
        logger.info(f"Content length: {len(content)} chars")
        logger.info(f"Inner Text length: {len(inner_text)} chars")
        
        # Dump a preview of text
        preview_len = min(500, len(inner_text))
        logger.info(f"Text Preview: {inner_text[:preview_len].replace(chr(10), ' ')}")

        match_found = False
        # Check patterns against inner_text (preferred)
        for i, pattern in enumerate(PATTERNS):
            match = pattern.search(inner_text)
            if match:
                logger.info(f"[MATCH] Pattern #{i} ({pattern.pattern}) in INNER_TEXT: {match.group(1)}")
                match_found = True
        
        # Check patterns against raw content (fallback)
        if not match_found:
            for i, pattern in enumerate(PATTERNS):
                match = pattern.search(content)
                if match:
                    logger.info(f"[MATCH] Pattern #{i} ({pattern.pattern}) in RAW CONTENT: {match.group(1)}")
                    match_found = True
        
        if not match_found:
             logger.warning("NO REGEX MATCHES FOUND in this page.")

    except Exception as e:
        logger.error(f"Error checking content: {e}")

if __name__ == "__main__":
    asyncio.run(debug_node_detection())
