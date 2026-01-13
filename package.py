#!/usr/bin/env python3
"""
Script d'empaquetat i validació final per GICAR Login Tester
Genera un paquet distribuible i valida que tot funcioni correctament
"""

import os
import sys
import shutil
import zipfile
from pathlib import Path
from datetime import datetime

def create_distribution_package():
    """Crea un paquet distribuible del projecte"""
    print("📦 Creant paquet distribuible...")
    
    # Nom del paquet
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    package_name = f"gicar_login_tester_v1.0.0_{timestamp}"
    
    # Directoris a incloure
    source_dir = Path(".")
    distribution_dir = Path(f"../{package_name}")
    
    # Crear directori de distribució
    if distribution_dir.exists():
        shutil.rmtree(distribution_dir)
    distribution_dir.mkdir(parents=True)
    
    # Fitxers a incloure
    files_to_include = [
        # Codi font
        "main.py", "config.py", "utils.py", "playwright_automation.py",
        "gemini_integration.py", "report_generator.py",
        
        # Configuració i instal·lació
        "requirements.txt", ".env.example", "install.py", "pyproject.toml",
        
        # Documentació
        "README.md", "GUIA_RAPIDA.md", "create_sample.py",
        
        # Testing i utilitats
        "test_utils.py", ".gitignore", "gemini_prompt.txt"
    ]
    
    print(f"📋 Copiant {len(files_to_include)} fitxers...")
    
    for file_path in files_to_include:
        src = source_dir / file_path
        if src.exists():
            dst = distribution_dir / file_path
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
            print(f"  ✅ {file_path}")
        else:
            print(f"  ⚠️  {file_path} - No trobat")
    
    # Crear README específic per distribució
    create_distribution_readme(distribution_dir)
    
    # Crear zip
    zip_path = distribution_dir.with_name(f"{package_name}.zip")
    create_zip_archive(distribution_dir, zip_path)
    
    print(f"\n🎉 Paquet creat:")
    print(f"📁 Directori: {distribution_dir}")
    print(f"📦 ZIP: {zip_path}")
    
    return distribution_dir, zip_path

def create_distribution_readme(dist_dir: Path):
    """Crea un README específic per la distribució"""
    readme_content = """# GICAR Login Tester - Distribució

## Contingut del paquet

Aquest paquet conté el codi font complet de GICAR Login Tester, una eina d'automatització per proves de login.

### Fitxers principals

- `main.py` - Aplicació principal amb interfície gràfica
- `config.py` - Configuració centralitzada
- `utils.py` - Utilitats generals
- `playwright_automation.py` - Automatització de navegador
- `gemini_integration.py` - Integració amb IA
- `report_generator.py` - Generació de reports

### Instal·lació ràpida

1. Descompressió: `unzip gicar_login_tester_v1.0.0.zip`
2. Entrar: `cd gicar_login_tester_v1.0.0`
3. Instal·lar: `python install.py`
4. Configurar: `cp .env.example .env` (edita'l)
5. Executar: `python main.py`

### Requisits

- Python 3.10 o superior
- Sistema operatiu: Windows, macOS, Linux
- Navegador web (per Playwright)
- API key de Google Gemini

### Suport

Consulta el fitxer README.md per instruccions detallades.
"""
    
    readme_path = dist_dir / "DISTRIBUCIO_README.md"
    with open(readme_path, 'w', encoding='utf-8') as f:
        f.write(readme_content)

def create_zip_archive(source_dir: Path, zip_path: Path):
    """Crea un arxiu ZIP del directori"""
    print("📦 Creant arxiu ZIP...")
    
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for file_path in source_dir.rglob('*'):
            if file_path.is_file():
                # Calcular ruta relativa
                arcname = file_path.relative_to(source_dir.parent)
                zipf.write(file_path, arcname)
    
    print(f"✅ ZIP creat: {zip_path}")

def validate_installation():
    """Valida que la instal·lació està correcta"""
    print("\n🧪 Validant instal·lació...")
    
    errors = []
    
    # Verificar Python
    python_version = sys.version_info
    if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 10):
        errors.append(f"Python {python_version.major}.{python_version.minor} no suportat (necessari 3.10+)")
    
    # Verificar fitxers
    required_files = [
        "main.py", "config.py", "utils.py", "requirements.txt", "README.md"
    ]
    
    for file_name in required_files:
        if not Path(file_name).exists():
            errors.append(f"Fitxer mancat: {file_name}")
    
    # Verificar imports crítics
    critical_imports = ["pandas", "playwright", "reportlab"]
    for module in critical_imports:
        try:
            __import__(module)
        except ImportError:
            errors.append(f"Mòdul no instal·lat: {module}")
    
    # Resultat
    if errors:
        print("❌ Errors trobats:")
        for error in errors:
            print(f"  • {error}")
        return False
    else:
        print("✅ Validació correcta")
        return True

def show_final_summary():
    """Mostra un resum final del projecte"""
    print("\n" + "="*60)
    print("🎯 GICAR LOGIN TESTER - RESUM FINAL")
    print("="*60)
    
    # Contar fitxers
    source_files = list(Path(".").glob("*.py"))
    config_files = list(Path(".").glob("*.*"))
    total_files = len([f for f in config_files if f.is_file()])
    
    print(f"📁 Fitxers de codi Python: {len(source_files)}")
    print(f"📄 Fitxers totals del projecte: {total_files}")
    print(f"📚 Línies de codi estimades: {sum(f.stat().st_size for f in source_files) // 50}")
    
    print(f"\n🔧 CARACTERÍSTIQUES IMPLEMENTADES:")
    features = [
        "✅ Interfície gràfica amb tkinter",
        "✅ Suport per 4 entorns (preproducció, integració, producció, formació)",
        "✅ Detecció automàtica amb heurístiques locals i IA Gemini",
        "✅ Automatització web amb Playwright",
        "✅ Captures de pantalla i informes PDF",
        "✅ Actualització automàtica d'Excel",
        "✅ Cache intel·ligent de selectors",
        "✅ Logging detallat i configuració per entorn",
        "✅ Gestió d'errors robusta",
        "✅ Instal·lació automàtica",
        "✅ Tests unitàris",
        "✅ Documentació completa"
    ]
    
    for feature in features:
        print(f"   {feature}")
    
    print(f"\n🚀 PASSOS SEGUENTS:")
    steps = [
        "1. Configurar credencials GICAR al fitxer .env",
        "2. Obtenir API key de Gemini (https://aistudio.google.com/)",
        "3. Preparar fitxer Excel amb URLs de login",
        "4. Executar proves: python main.py",
        "5. Revisar reports generats a la carpeta 'reports'"
    ]
    
    for step in steps:
        print(f"   {step}")
    
    print(f"\n📖 DOCUMENTACIÓ:")
    docs = [
        "README.md - Documentació completa",
        "GUIA_RAPIDA.md - Instruccions ràpides", 
        "gemini_prompt.txt - Prompt per Gemini AI"
    ]
    
    for doc in docs:
        print(f"   • {doc}")

def main():
    """Funció principal"""
    print("🚀 EMPAQUETAT GICAR LOGIN TESTER")
    print("="*50)
    
    # Validar instal·lació
    is_valid = validate_installation()
    
    if not is_valid:
        print("\n⚠️  Instal·lació no vàlida. Resolve els errors abans de continuar.")
        return
    
    # Crear paquet
    try:
        distribution_dir, zip_path = create_distribution_package()
        
        # Mostrar resum final
        show_final_summary()
        
        print(f"\n🎉 PROJECTE COMPLETAT EXITOSAMENT!")
        print(f"💾 Paquet disponible a: {zip_path}")
        
    except Exception as e:
        print(f"\n❌ Error creant paquet: {e}")
        return

if __name__ == "__main__":
    main()
