import asyncio
from playwright.async_api import async_playwright
import sys
import os

# Add local path
sys.path.append(os.getcwd())

from config import NODE_CONFIG
from node_detection import NodeDetector

async def debug_login_and_headers():
    url = "http://aplicacions.gestioeducativa.gencat.cat/ords/pls/apex/f?p=2021004"
    user = "45485456N"
    password = "Larios26"
    
    print(f"--- Debugging Full Login Flow ---")
    print(f"URL: {url}")
    print(f"User: {user}")
    
    async with async_playwright() as p:
        # Launch visible to see if it works
        browser = await p.chromium.launch(headless=True) 
        context = await browser.new_context(ignore_https_errors=True)
        page = await context.new_page()
        
        print("1. Navigating to login page...")
        try:
            resp = await page.goto(url, wait_until="commit", timeout=30000)
            print(f"   Initial Status: {resp.status}")
            
            # Wait for login form
            print("2. Filling credentials...")
            await page.wait_for_selector("input[id*='user']", state="visible")
            await page.fill("input[id*='user']", user)
            
            await page.wait_for_selector("input[id*='pass']", state="visible")
            await page.fill("input[id*='pass']", password)
            
            # Click login
            print("3. Submitting form...")
            # Detectar boto
            if await page.query_selector("input[type='submit']"):
                 await page.click("input[type='submit']")
            elif await page.query_selector("button:has-text('Entrar')"):
                 await page.click("button:has-text('Entrar')")
            elif await page.query_selector("#login-button"):
                 await page.click("#login-button")
            else:
                 print("   ⚠️ Could not find specific submit button, trying generic...")
                 await page.press("input[id*='pass']", "Enter")
            
            # Wait for navigation
            print("4. Waiting for post-login navigation...")
            final_resp = await page.wait_for_navigation(timeout=15000)
            
            if final_resp:
                print(f"   Final Status: {final_resp.status}")
                print(f"   Final URL: {page.url}")
                
                # INSPECT HEADERS
                print("\n[Final Headers]")
                headers = final_resp.all_headers()
                for k, v in headers.items():
                    print(f"  {k}: {v}")
                    
                # INSPECT COOKIES
                print("\n[Final Cookies]")
                cookies = await context.cookies()
                for c in cookies:
                    print(f"  {c['name']}: {c['value']}")
                
                # INSPECT BODY FOR NODE ID
                content = await page.content()
                print("\n[Body Snippet]")
                if "Frontal" in content:
                    print("FOUND 'Frontal' in body!")
                else:
                    print("Did NOT find 'Frontal' in body.")
                    
            else:
                print("   ⚠️ Navigation did not return a response object (maybe SPA navigation?)")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            
            # Capture screenshot on error
            await page.screenshot(path="debug_error.png")
            print("   Screenshot saved to debug_error.png")
            
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(debug_login_and_headers())
