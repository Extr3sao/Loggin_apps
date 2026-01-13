
import asyncio
import os
from pathlib import Path
from loguru import logger
from playwright_automation import run_login_tests
from settings_manager import settings_manager
from credentials_manager import CredentialsManager
from logging_config import setup_logging
from repositories.excel_repository import ExcelRepository

async def run_validation_test():
    print("Starting validation test...")
    
    # 1. Setup Environment
    settings_manager.set_environment("PRE") # Or INT/PRO, using PRE as default safety
    settings = settings_manager.get_settings()
    settings.headless = True # Run headless for speed/background
    
    # 2. Load Credentials
    creds = CredentialsManager().load_credentials(settings.environment)
    settings.test_user, settings.test_password = creds
    
    if not settings.test_user or not settings.test_password:
        print("ERROR: No credentials found for PRE environment. Please check credentials.json")
        return

    # 3. Create a dummy Excel file for testing if input.xlsx is too big or we want a specific test
    # However, let's try to use the existing input.xlsx but filter for a known problematic URL if possible
    # Or just run the first row of input.xlsx
    
    input_file = Path("input.xlsx")
    if not input_file.exists():
        print("ERROR: input.xlsx not found.")
        return

    print(f"Using input file: {input_file}")
    
    # 4. Run Test (Limit to 1 concurrent, filter for a specific ID if we knew one, but we'll just run the first one found)
    # We can use the filter_value argument to pick a specific test if we knew the ID.
    # Let's try to run a test that was failing before if we can identify it from the HARs.
    # The HARs showed issues with 'accesvalidat'.
    
    # Let's just run the first test in the list to verify the navigation/login logic doesn't crash.
    
    setup_logging()
    
    # Initialize repository
    excel_repo = ExcelRepository(input_file)
    
    print("Executing run_login_tests...")
    try:
        results, metadata = await run_login_tests(
            excel_path=input_file,
            concurrency_limit=1,
            # We can't easily limit to 1 test without a filter, so we rely on the user stopping it or it running all.
            # Wait, run_login_tests runs everything in the excel.
            # Let's create a temporary filtered excel to run just ONE test.
            repositories=[excel_repo]
        )
        print(f"Test execution completed. Results: {len(results)}")
        for res in results:
            print(f"Test {res.test_id}: {res.login_status} - {res.url}")
            
    except Exception as e:
        print(f"Exception during test execution: {e}")

if __name__ == "__main__":
    asyncio.run(run_validation_test())
