
import asyncio
import pandas as pd
from pathlib import Path
from playwright_automation import run_login_tests
from settings_manager import settings_manager
from credentials_manager import CredentialsManager
from logging_config import setup_logging
from repositories.excel_repository import ExcelRepository

async def reproduce_failures():
    print("Starting reproduction of failures...")
    
    # 1. Setup
    settings_manager.set_environment("PRE")
    settings = settings_manager.get_settings()
    settings.headless = False # Run visible to see what happens
    
    # Load credentials
    creds = CredentialsManager().load_credentials(settings.environment)
    settings.test_user, settings.test_password = creds
    
    setup_logging()
    
    # 2. Prepare Input Data
    source_file = "results_20251127_212638.xlsx"
    target_ids = [18, 42, 92, 236, 262, 279, 325, 326, 361, 362, 366, 377]
    
    try:
        df = pd.read_excel(source_file)
        # Normalize columns for filtering but keep original for writing if needed
        # Actually, run_login_tests expects specific columns like 'URL', 'Usuari', etc.
        # Let's check if the results file has these columns. Usually results file has them.
        
        # We need to ensure the columns match what ExcelRepository expects:
        # 'ID', 'Aplicació', 'URL', 'Usuari', 'Password', 'Autenticació'
        
        # Let's map normalized columns back to expected headers if necessary
        # Or just use the rows as is if they have the data.
        
        # Filter
        df_filtered = df[df['id'].isin(target_ids)].copy()
        
        if df_filtered.empty:
            print("No matching IDs found in source file.")
            return

        # Create temporary input file
        reproduce_file = Path("reproduce_input.xlsx")
        df_filtered.to_excel(reproduce_file, index=False)
        print(f"Created reproduction input file: {reproduce_file} with {len(df_filtered)} tests.")
        
        # 3. Run Tests
        repo = ExcelRepository(reproduce_file)
        
        results, _ = await run_login_tests(
            excel_path=reproduce_file,
            concurrency_limit=1, # Sequential for better debugging
            repositories=[repo]
        )
        
        print("\n--- Reproduction Results ---")
        for res in results:
            print(f"ID: {res.test_id} | Status: {res.login_status} | Error: {res.error_message}")
            
    except Exception as e:
        print(f"Error during reproduction: {e}")

if __name__ == "__main__":
    asyncio.run(reproduce_failures())
