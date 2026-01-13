
import asyncio
from playwright_automation import run_login_tests
from settings_manager import settings_manager
from credentials_manager import CredentialsManager
from logging_config import setup_logging
from repositories.excel_repository import ExcelRepository
from pathlib import Path
import pandas as pd

async def validate_infrastructure_fixes():
    print("Validating infrastructure fixes...")
    
    # 1. Setup
    settings_manager.set_environment("PRE")
    settings = settings_manager.get_settings()
    settings.headless = True
    
    # Load credentials
    creds = CredentialsManager().load_credentials(settings.environment)
    settings.test_user, settings.test_password = creds
    
    setup_logging()
    
    # 2. Create a test Excel with problematic URLs
    data = {
        'ID': ['TEST-119', 'TEST-70', 'TEST-093515', 'TEST-AGORA'],
        'Aplicació': ['CMD_GES', 'FORMACIO_GAF', 'ANALYTICS', 'AGORA'],
        'URL': [
            'https://aplicacions.gestioeducativa.gencat.cat/ords/pls/e13_cmd_ges/',
            'https://aplicacions.gestioeducativa.gencat.cat/ords/pls/e13_formacio_gaf/',
            'https://ie.gestioeducativa.intranet.gencat.cat/analytics/',
            'https://preproduccio.agora.xtec.cat/portal/'
        ],
        'Usuari': ['user', 'user', 'user', 'user'],
        'Password': ['pass', 'pass', 'pass', 'pass'],
        'Autenticació': ['GICAR', 'GICAR', 'GICAR', 'GICAR']
    }
    
    df = pd.DataFrame(data)
    test_file = Path("infrastructure_test.xlsx")
    df.to_excel(test_file, index=False)
    
    print(f"Created test file: {test_file}")
    
    # 3. Run tests
    repo = ExcelRepository(test_file)
    
    try:
        results, _ = await run_login_tests(
            excel_path=test_file,
            concurrency_limit=1,
            repositories=[repo]
        )
        
        print("\n--- Validation Results ---")
        for res in results:
            print(f"ID: {res.test_id}")
            print(f"URL: {res.url}")
            print(f"Status: {res.login_status}")
            print(f"Error: {res.error_message}")
            print("-" * 30)
            
    except Exception as e:
        print(f"Error running validation: {e}")

if __name__ == "__main__":
    asyncio.run(validate_infrastructure_fixes())
