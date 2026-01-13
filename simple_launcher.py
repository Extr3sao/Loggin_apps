"""
Launcher simple per a GICAR Login Tester
Aquest script és més simple i evita problemes de dependències
"""
import os
import sys

def main():
    print("Python path configurat")
    
    # Configurar el path de Python per trobar els mòduls
    if getattr(sys, 'frozen', False):
        # Si estem executant des de l'executable
        base_dir = os.path.dirname(sys.executable)
        # Afegir el directori _internal al path
        internal_dir = os.path.join(base_dir, '_internal')
        if os.path.exists(internal_dir):
            sys.path.insert(0, internal_dir)
    else:
        base_dir = os.path.dirname(__file__)
    
    print(f"Base dir: {base_dir}")
    print(f"Python path: {sys.path[:3]}")
    
    # NOTA: Comentat temporalment per utilitzar la ubicació per defecte de Playwright
    # Configurar navegadors de Playwright
    # browsers_path = os.path.join(base_dir, "browsers")
    # os.environ["PLAYWRIGHT_BROWSERS_PATH"] = browsers_path
    # print(f"Browsers path: {browsers_path}")
    
    # Executar Streamlit
    try:
        import streamlit.web.cli as stcli
        
        # Trobar streamlit_app.py
        app_path = os.path.join(base_dir, "streamlit_app.py")
        if getattr(sys, 'frozen', False):
            # Si estem en executable, buscar a _internal
            internal_app = os.path.join(base_dir, "_internal", "streamlit_app.py")
            if os.path.exists(internal_app):
                app_path = internal_app
        
        print(f"App path: {app_path}")
        
        if not os.path.exists(app_path):
            print(f"ERROR: No es troba streamlit_app.py")
            input("Prem Enter per sortir...")
            sys.exit(1)
        
        # Canviar al directori base
        os.chdir(base_dir)
        
        # Executar Streamlit
        sys.argv = [
            "streamlit",
            "run",
            app_path,
            "--server.headless=false",
        ]
        
        sys.exit(stcli.main())
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        input("Prem Enter per sortir...")
        sys.exit(1)

if __name__ == "__main__":
    main()
