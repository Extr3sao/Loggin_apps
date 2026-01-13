# Script de prueba unitaria para CredentialManager
from settings_manager import settings_manager
from pathlib import Path
import os
import json

def test_credentials():
    print("Iniciant test de credencials...")
    
    # 1. Neteja prèvia
    base_dir = settings_manager.get_settings().base_dir
    cred_file = base_dir / "credentials.json"
    if cred_file.exists():
        os.remove(cred_file)
        print("Fitxer de credencials existent eliminat.")
        
    # Re-instanciar manager internament per assegurar cache net (una mica hacky per un singleton, 
    # però suficient per aquest test ràpid, ja que hem esborrat el fitxer)
    settings_manager._credential_manager._cache = {}

    # 2. Guardar credencial per PRE
    print("Guardant credencials per PRE...")
    settings_manager.save_credentials("PRE", "user_pre", "pass_pre")
    
    # 3. Verificar fitxer creat
    if cred_file.exists():
        print("Fitxer credentials.json creat correctament.")
        with open(cred_file, 'r') as f:
            data = json.load(f)
            # Fix: The key is stored as "PRE" (normalized), not "pre"
            assert data.get("PRE", {}).get("user") == "user_pre"
            print("Dades JSON verificades.")
    else:
        print("ERROR: Fitxer no creat.")
        return

    # 4. Verificar canvi d'entorn
    print("Canviant entorn a PRE...")
    settings_manager.set_environment("PRE")
    s = settings_manager.get_settings()
    
    print(f"User actual: {s.test_user}")
    print(f"Pass actual: {s.test_password}")
    
    assert s.test_user == "user_pre"
    assert s.test_password == "pass_pre"
    print("Credencials carregades correctament al canviar entorn!")

    # 5. Guardar credencial PRO
    print("Guardant credencials per PRO...")
    settings_manager.save_credentials("PRO", "user_pro", "pass_pro")
    
    # 6. Verificar canvi a PRO
    settings_manager.set_environment("PRO")
    s = settings_manager.get_settings()
    assert s.test_user == "user_pro"
    print("Credencials PRO carregades correctament.")
    
    print("\nTEST DE CREDENCIALS FINALITZAT AMB ÈXIT! ✅")

if __name__ == "__main__":
    try:
        test_credentials()
    except AssertionError as e:
        print(f"\n❌ ERROR D'ASSERT: {e}")
    except Exception as e:
        print(f"\n❌ ERROR EXCEPCIÓ: {e}")
