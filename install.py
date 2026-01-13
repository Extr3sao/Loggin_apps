"""
Script per instal·lar i configurar GICAR Login Tester
"""

import subprocess
import sys
import os
from pathlib import Path

def run_command(command, description):
    """Executa una comanda i mostra el resultat"""
    print(f"\n🔄 {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} - Èxit")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} - Error: {e}")
        print(f"Stdout: {e.stdout}")
        print(f"Stderr: {e.stderr}")
        return False

def check_python_version():
    """Comprova la versió de Python"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print(f"❌ Python {version.major}.{version.minor} no suportat. Necessites Python 3.10 o superior.")
        return False
    print(f"✅ Python {version.major}.{version.minor}.{version.micro} - OK")
    return True

def install_dependencies():
    """Instal·la les dependències Python"""
    return run_command("pip install -r requirements.txt", "Instal·lant dependències Python")

def install_playwright():
    """Instal·la els navegadors Playwright"""
    print("\n📦 Instal·lant navegadors Playwright...")
    try:
        # Instal·lar navegadors
        subprocess.run(["playwright", "install"], check=True, capture_output=True)
        print("✅ Navegadors Playwright instal·lats correctament")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error instal·lant navegadors Playwright: {e}")
        return False

def create_env_file():
    """Crea el fitxer .env si no existeix"""
    env_file = Path(".env")
    if env_file.exists():
        print("ℹ️  Fitxer .env ja existeix")
        return True
    
    env_example = Path(".env.example")
    if env_example.exists():
        env_example.copy_to(env_file)
        print("✅ Fitxer .env creat des de .env.example")
        print("⚠️  IMPORTANT: Edita el fitxer .env i configura les teves credencials i API key")
        return True
    else:
        print("❌ No s'ha trobat el fitxer .env.example")
        return False

def create_sample_data():
    """Crea fitxers de dades d'exemple"""
    try:
        # Crear fitxer Excel d'exemple
        from create_sample import create_sample_excel
        create_sample_excel()
        print("✅ Fitxer Excel d'exemple creat")
        return True
    except Exception as e:
        print(f"⚠️  No s'ha pogut crear el fitxer d'exemple: {e}")
        return False

def test_installation():
    """Prova la instal·lació executant una verificació bàsica"""
    print("\n🧪 Provant la instal·lació...")
    try:
        # Provar imports
        import pandas
        import playwright
        import reportlab
        import google.generativeai
        
        print("✅ Totes les biblioteques es poden importar")
        
        # Provar configuració
        from settings_manager import settings_manager
        settings = settings_manager.get_settings()
        print("✅ Configuració carregada correctament")
        
        return True
    except Exception as e:
        print(f"❌ Error provant la instal·lació: {e}")
        return False

def main():
    """Funció principal d'instal·lació"""
    print("🚀 INSTAL·LACIÓ GICAR LOGIN TESTER")
    print("=" * 50)
    
    # Comprovar Python
    if not check_python_version():
        return False
    
    success_count = 0
    total_steps = 6
    
    # Instal·lar dependències
    if install_dependencies():
        success_count += 1
    
    # Instal·lar Playwright
    if install_playwright():
        success_count += 1
    
    # Crear fitxer .env
    if create_env_file():
        success_count += 1
    
    # Crear dades d'exemple
    if create_sample_data():
        success_count += 1
    
    # Provar instal·lació
    if test_installation():
        success_count += 1
    
    # Final
    success_count += 1  # Per la verificació inicial
    print("\n" + "=" * 50)
    print(f"📊 RESUM D'INSTAL·LACIÓ: {success_count}/{total_steps} passos completats")
    
    if success_count == total_steps:
        print("\n🎉 INSTAL·LACIÓ COMPLETADA!")
        print("\n📋 PASSOS SEGUENTS:")
        print("1. Edita el fitxer .env amb les teves credencials")
        print("2. Afegeix la teva API key de Gemini al .env")
        print("3. Executa: python main.py")
        print("4. Consulta el README.md per instruccions detallades")
    else:
        print("\n⚠️  INSTAL·LACIÓ INCOMPLETA")
        print("Revisa els errors anteriors i torna a executar l'script.")
    
    return success_count == total_steps

if __name__ == "__main__":
    main()
