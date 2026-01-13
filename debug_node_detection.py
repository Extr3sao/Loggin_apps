import asyncio
from playwright.async_api import async_playwright
import sys
import os

# Add local path
sys.path.append(os.getcwd())

from config import NODE_CONFIG
from node_detection import NodeDetector

async def debug_detection():
    env = "PRO"
    config = NODE_CONFIG[env]
    url = config.diagnostic_url
    
    print(f"--- Debugging Node Detection ({env}) ---")
    print(f"Target URL: {url}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True) # Headless for speed
        context = await browser.new_context(ignore_https_errors=True)
        page = await context.new_page()
        
        print(f"Navigating to {url}...")
        try:
            response = await page.goto(url, wait_until="networkidle", timeout=15000)
            status = response.status if response else "N/A"
            print(f"Status: {status}")
            
            # 1. Print raw headers
            headers = response.all_headers()
            print("\n[Headers]")
            for k, v in headers.items():
                if "server" in k.lower() or "node" in k.lower():
                    print(f"  {k}: {v}")
                    
            # 2. Print cookies
            cookies = await context.cookies()
            print("\n[Cookies]")
            for c in cookies:
                if c['name'] in ['route', 'SERVERID', 'JSESSIONID']:
                    print(f"  {c['name']}: {c['value']}")
                    
            # 3. Print HTML snippet
            content = await page.content()
            print("\n[HTML Content Snippet]")
            # Look for specific patterns
            if "Frontal:" in content:
                print("  'Frontal:' found in content.")
            else:
                print("  'Frontal:' NOT found in content.")
                
            idx = content.find("Frontal:")
            if idx != -1:
                print(f"  Snippet: {content[idx:idx+50]}...")
            else:
                 print(f"  Snippet (Start): {content[:200]}...")

            # 4. Run Detector
            detector = NodeDetector(config)
            result = await detector.detect(page)
            print(f"\n[Detector Result]")
            print(f"  Node ID: {result.node_id}")
            print(f"  Method: {result.detection_method}")
            print(f"  Raw: {result.raw_indicator}")
            
        except Exception as e:
            print(f"Error: {e}")
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(debug_detection())
