import asyncio
import os
import sys
from pathlib import Path

# Add current directory to path
sys.path.append(os.getcwd())

from playwright_automation import run_login_tests
from repositories.excel_repository import ExcelRepository
import queue

async def main():
    print("Starting debug script...")
    
    # Mock queue
    q = queue.Queue()
    
    # Create dummy Excel ensures we have data
    excel_path = Path("debug_input.xlsx")
    import pandas as pd
    df = pd.DataFrame([{
        'id': 'TEST_DEBUG', 
        'url': 'https://google.com', 
        'autenticació': 'none',
        'nom aplicació': 'Debug App'
    }])
    df.to_excel(excel_path, index=False)

    print(f"Using excel: {excel_path}")
    
    try:
        print("Calling run_login_tests...")
        # Clean filter to ensure we match
        results, meta = await run_login_tests(
            excel_path=excel_path,
            message_queue=q,
            concurrency_limit=1,
            filter_column=None,
            filter_value=None
        )
        print(f"Success! Run {len(results)} tests.")
        for r in results:
            print(f"Test {r.test_id}: {r.login_status}")
            
    except Exception as e:
        print(f"CAUGHT EXCEPTION: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"Top level error: {e}")
