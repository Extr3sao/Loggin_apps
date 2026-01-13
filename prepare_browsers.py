"""
Script per preparar els navegadors de Playwright per a la distribució.
Descarrega els navegadors necessaris a una carpeta local 'browsers/'
que després es pot incloure a l'executable.
"""
import os
import sys
import subprocess
from pathlib import Path

def prepare_browsers():
    """Descarrega els navegadors de Playwright a la carpeta local browsers/"""
    
    print("=" * 60)
    print("Preparant navegadors per a empaquetar amb l'executable")
    print("=" * 60)
    
    # Definir on es desen els navegadors
    base_dir = Path(__file__).parent
    browsers_dir = base_dir / "browsers"
    
    # Crear directori si no existeix
    browsers_dir.mkdir(exist_ok=True)
    
    print(f"\n[+] Directori de navegadors: {browsers_dir}")
    print(f"[+] Path absolut: {browsers_dir.absolute()}")
    
    # Configurar variable d'entorn per a Playwright amb path absolut
    browsers_path_str = str(browsers_dir.absolute())
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = browsers_path_str
    print(f"[+] PLAYWRIGHT_BROWSERS_PATH = {browsers_path_str}")
    
    print("\n[>] Descarregant navegador Chromium...")
    print("   (Aixo pot trigar uns minuts la primera vegada)")
    
    try:
        # Executar playwright install per descarregar chromium
        result = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            env=os.environ,
            capture_output=True,
            text=True,
            check=True
        )
        
        print("[OK] Chromium descarregat correctament")
        
        if result.stdout:
            print("\nSortida de Playwright:")
            print(result.stdout)
        
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Error descarregant navegador: {e}")
        print(f"Stdout: {e.stdout}")
        print(f"Stderr: {e.stderr}")
        return False
    
    except Exception as e:
        print(f"[ERROR] Error inesperat: {e}")
        return False
    
    # Verificar que s'ha descarregat
    print("\n[>] Verificant navegadors descarregats...")
    
    if not browsers_dir.exists() or not any(browsers_dir.iterdir()):
        print(f"[!] ADVERTENCIA: El directori {browsers_dir} esta buit!")
        return False
    
    # Llistar el que s'ha descarregat
    print("\n[+] Contingut de la carpeta browsers/:")
    for item in browsers_dir.iterdir():
        size_mb = sum(f.stat().st_size for f in item.rglob('*') if f.is_file()) / (1024 * 1024)
        print(f"   - {item.name} ({size_mb:.1f} MB)")
    
    total_size = sum(f.stat().st_size for f in browsers_dir.rglob('*') if f.is_file()) / (1024 * 1024)
    print(f"\n[+] Mida total: {total_size:.1f} MB")
    
    print("\n[OK] Navegadors preparats correctament!")
    print("\nPot continuar amb: python build_exe.py")
    
    return True

if __name__ == "__main__":
    success = prepare_browsers()
    
    if not success:
        print("\n[ERROR] Error preparant navegadors")
        sys.exit(1)
    
    sys.exit(0)
