# import streamlit.web.cli as stcli  <-- Moved inside main to catch errors
import os, sys, subprocess

# Playwright browser path is now handled by default (global cache) or explicit install logic below

def resolve_path(path):
    if getattr(sys, 'frozen', False):
        if hasattr(sys, '_MEIPASS'):
            return os.path.join(sys._MEIPASS, path)
        return os.path.join(os.path.dirname(sys.executable), path)
    return os.path.join(os.getcwd(), path)

if __name__ == "__main__":
    # Start with a bare minimum import to handle the log file path if possible
    # We keep os and sys imported at top level as they are very unlikely to fail and required for basic logic
    
    # --- TKINTER ISOLATION MODE ---
    # Move this as early as possible to avoid ANY print statements before the path
    if "--file-selector" in sys.argv:
        try:
            import tkinter as tk
            from tkinter import filedialog
            
            # Hide the main window
            root = tk.Tk()
            root.withdraw()
            root.wm_attributes('-topmost', 1)
            
            # Open dialog
            file_path = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx *.xls")])
            
            # Print path to stdout (captured by caller) - ONLY THING printed
            if file_path:
                print(file_path)
            
            root.destroy()
            sys.exit(0)
        except Exception as e:
            # Print error to stderr so caller knows something went wrong
            print(f"Error in file selector subprocess: {e}", file=sys.stderr)
            sys.exit(1)
    # ------------------------------

    # Initialize f_log to None so we can safely check it in finally block
    f_log = None
    
    # Determine log file path safely - do this AFTER file-selector check
    try:
        base_dir_log = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.getcwd()
        log_file = os.path.join(base_dir_log, "startup_log.txt")
    except Exception as e:
        # Fallback to current directory if path determination fails
        log_file = os.path.join(os.getcwd(), "startup_log.txt")
        print(f"Warning: Could not determine executable directory, using current directory for log: {e}")
    
    try:
        class Tee(object):
            def __init__(self, *files):
                self.files = files
            def write(self, obj):
                for f in self.files:
                    try:
                        f.write(obj)
                        f.flush()
                    except: pass
            def flush(self, *args, **kwargs): # Added *args, **kwargs to match sys.stdout/stderr signature
                for f in self.files:
                    try:
                        f.flush()
                    except: pass

        # Setup logging - create file with explicit error handling
        try:
            f_log = open(log_file, "w", encoding="utf-8")
            sys.stdout = Tee(sys.stdout, f_log)
            sys.stderr = Tee(sys.stderr, f_log)
            print(f"✅ Log file creat correctament: {log_file}")
        except Exception as e:
            print(f"⚠️  Warning: No s'ha pogut configurar el logging a fitxer: {e}")
            print(f"   Path intentat: {log_file}")
            # Continue without file logging but keep running

        # Suppress annoying pkg_resources deprecation warning
        import warnings
        warnings.filterwarnings("ignore", category=UserWarning, module='pkg_resources')
        
        print(f"Iniciant Gicar Login Tester (Log: {log_file})...")
        
        import subprocess
        
        # NOTA: Comentat temporalment per utilitzar la ubicació per defecte de Playwright
        # CRITICAL FIX: Tell Playwright to look in a helper folder "./browsers"
        # This ensures persistence across runs (fixing repeated downloads).
        # base_dir = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.getcwd()
        # browsers_path = os.path.abspath(os.path.join(base_dir, "browsers"))
        # os.environ["PLAYWRIGHT_BROWSERS_PATH"] = browsers_path
        
        base_dir = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.getcwd()
        
        # Enhanced logging for diagnostics
        print(f"🔍 Base directory: {base_dir}")
        # print(f"🔍 PLAYWRIGHT_BROWSERS_PATH set to: {browsers_path}")
        # print(f"🔍 Directory exists: {os.path.exists(browsers_path)}")
        
        # Ensure directory exists
        # if not os.path.exists(browsers_path):
        #     os.makedirs(browsers_path, exist_ok=True)
        #     print(f"✅ Created browsers directory: {browsers_path}")
        
        # List browser contents if directory exists
        # if os.path.exists(browsers_path):
        #     try:
        #         browser_contents = os.listdir(browsers_path)
        #         if browser_contents:
        #             print(f"📦 Browser directory contents: {', '.join(browser_contents)}")
        #         else:
        #             print("⚠️  Browser directory is empty!")
        #     except Exception as e:
        #         print(f"⚠️  Could not list browser directory: {e}")
        
        # Pre-flight check: Verify critical internal modules
        print("Verificant integritat de l'executable...")
        try:
            import playwright_automation
            import gemini_integration
            print("✅ Mòduls interns verificats.")
        except ImportError as e:
            print(f"\n❌ ERROR CRÍTIC: Falta un mòdul intern: {e}")
            print("Això indica que l'executable no s'ha construït correctament.")
            input("Prem Enter per sortir...")
            sys.exit(1)

        # Assegurar que els navegadors estan instal·lats
        print("Verificant navegadors de Playwright...")
        try:
            # Check if browsers are actually runnable before blindly installing
            from playwright.sync_api import sync_playwright
            
            try:
                 with sync_playwright() as p:
                    # Try to launch browser (will use PLAYWRIGHT_BROWSERS_PATH)
                    browser = p.chromium.launch(headless=True)
                    browser.close()
                    print("✅ Navegador Chromium detectat i funcional.")
            except Exception as e:
                print(f"⚠️  Error llançant el navegador: {e}")
                print("\n" + "="*60)
                print("ATENCIÓ: Els navegadors de Playwright no estan disponibles.")
                print("="*60)
                print("\nIntentant instal·lar navegadors automàticament...")
                
                # Intentar instal·lar automàticament
                install_success = False
                try:
                    result = subprocess.run(
                        [sys.executable, "-m", "playwright", "install", "chromium"],
                        env=os.environ,
                        capture_output=True,
                        text=True,
                        check=False
                    )
                    
                    if result.returncode == 0:
                        print("✅ Navegadors instal·lats correctament!")
                        install_success = True
                        
                        # Verificar que ara funciona
                        try:
                            with sync_playwright() as p:
                                browser = p.chromium.launch(headless=True)
                                browser.close()
                                print("✅ Navegador verificat correctament després de la instal·lació.")
                        except Exception as verify_err:
                            print(f"⚠️  Error verificant navegador després de la instal·lació: {verify_err}")
                            install_success = False
                    else:
                        print(f"❌ Error instal·lant navegadors:")
                        if result.stderr:
                            print(f"   {result.stderr}")
                        if result.stdout:
                            print(f"   {result.stdout}")
                            
                except Exception as install_err:
                    print(f"❌ Error durant la instal·lació automàtica: {install_err}")
                
                if not install_success:
                    print("\n" + "="*60)
                    print("Solucions possibles:")
                    print("1. L'executable s'ha construït sense incloure els navegadors.")
                    print("   Solució: Executar 'python prepare_browsers.py' i reconstruir.")
                    print("\n2. Els navegadors no estan instal·lats correctament.")
                    print("   Pot intentar instal·lar manualment amb:")
                    print("   playwright install chromium")
                    print("="*60)
                    input("\nPrem Enter per continuar igualment (l'app pot fallar)...")
            
        except Exception as e:
            print(f"⚠️  Error gestionant els navegadors: {e}")
            print(f"Detall: {e}")
            print("Continuant amb l'execució, però és possible que falli si no estan instal·lats.")

        print("Llançant Streamlit...")
        try:
            # Import moved here to catch ImportError/PackageNotFoundError
            import streamlit.web.cli as stcli
            print("✅ Streamlit CLI importat correctament.")
        except Exception as e:
            print(f"\n❌ ERROR LLANÇANT STREAMLIT: {e}")
            if "PackageNotFoundError" in str(e) or "streamlit" in str(e).lower():
                print("\n" + "!"*60)
                print("ERROR DE METADADES DE STREAMLIT DETECTAT")
                print("Aquest error sol passar quan PyInstaller no empaqueta correctament")
                print("la informació de la versió de Streamlit.")
                print("!"*60)
            
            import traceback
            traceback.print_exc()
            print("\nConsulteu el log per a més detalls.")
            input("Prem Enter per sortir...")
            sys.exit(1)
        
        app_path = resolve_path("streamlit_app.py")
        if not os.path.exists(app_path):
             print(f"❌ ERROR: No es troba l'arxiu principal: {app_path}")
             raise FileNotFoundError(f"Missing {app_path}")

        print(f"App path: {app_path}")
        
        # Forçar workdir al del executable per evitar problemes relatius
        os.chdir(base_dir)
        print(f"Working Directory set to: {os.getcwd()}")

        sys.argv = [
            "streamlit",
            "run",
            app_path,
            "--global.developmentMode=false",
            "--server.headless=false", # Ensure it tries to open browser
        ]
        sys.exit(stcli.main())

    except SystemExit as e:
        # If it's a normal exit (0), we just exit. If it's an error, we show it.
        if e.code != 0:
            print(f"\n❌ SystemExit amb codi d'error: {e}")
            import traceback
            traceback.print_exc()
            input("Prem Enter per sortir...")
        # If code is 0, we don't necessarily need to pause, but user asked to be able to see "everything"?
        # Usually success doesn't need a pause unless debug.
        # But if the user wants to see "Prem Enter per sortir..." broadly, maybe they want it always?
        # The prompt says "Afegir input... al bloc final per pausar l'execució abans de tancar."
        # It's usually for errors. Let's assume errors for now, or if line 166 was catching it.
        # If I want to be safe and strictly follow "per pausar l'execució abans de tancar" (generally),
        # I might put it in finally or catch-all. 
        # But for successful close (e.g. user closes app), pausing is annoying.
        # I'll stick to error cases.
        raise e
            
    except BaseException as e:
        print(f"\n❌ CRITICAL ERROR (Caught): {e}")
        print(f"Error Type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        print("\n" + "="*60)
        print("L'aplicació s'ha aturat a causa d'un error inesperat.")
        print(f"Consulteu el log: {log_file}")
        print("="*60)
        input("Prem Enter per sortir...")
        sys.exit(1)
    finally:
        # Close log file if it was successfully opened
        try:
            if f_log is not None and not f_log.closed:
                f_log.flush()
                f_log.close()
                print(f"Log file tancat: {log_file}")
        except Exception as e:
            # Silent fail - we're already exiting
            pass
