
import asyncio
import sys
from unittest.mock import MagicMock, AsyncMock, patch
from pathlib import Path

# Mock dependencies
sys.modules['streamlit'] = MagicMock()
sys.modules['st_aggrid'] = MagicMock()

async def verify_headless_passing():
    print("Verifying headless parameter passing...")
    
    # Needs to import run_login_tests
    # But run_login_tests is in playwright_automation.py which imports NodeCoverageManager
    
    # We will patch 'playwright_automation.NodeCoverageManager'
    
    with patch('playwright_automation.NodeCoverageManager') as MockManager, \
         patch('playwright_automation.PlaywrightAutomation') as MockAutomationClass, \
         patch('playwright_automation.apply_filter') as mock_filter, \
         patch('pandas.read_excel') as mock_read_excel:
         
        # Configure mocks
        mock_read_excel.return_value = MagicMock()
        mock_read_excel.return_value.columns = ['id', 'url', 'autenticació']
        mock_read_excel.return_value.iterrows.return_value = []
        mock_read_excel.return_value.to_dict.return_value = [{'id': 1, 'url': 'http://example.com', 'autenticació': 'GICAR'}]
        
        mock_filter.return_value.to_dict.return_value = [{'id': 1, 'url': 'http://example.com', 'autenticació': 'GICAR'}]
        mock_filter.return_value.__len__.return_value = 1
        
        # Setup Automation mock instance
        mock_automation = MockAutomationClass.return_value
        mock_automation.settings.environment = "PRO"
        mock_automation.settings.headless = "EXPECTED_HEADLESS_VALUE"
        mock_automation.settings.reports_dir = Path("./reports")
        mock_automation.playwright = MagicMock()
        mock_automation.setup_browser = AsyncMock()
        mock_automation.close_browser = AsyncMock()
        
        # Setup Manager mock instance
        mock_manager_instance = MockManager.return_value
        mock_manager_instance.check_coverage = AsyncMock()
        mock_manager_instance.check_coverage.return_value = MagicMock()
        mock_manager_instance.check_coverage.return_value.coverage_status = "OK"
        mock_manager_instance.check_coverage.return_value.nodes_seen = []
        mock_manager_instance.check_coverage.return_value.expected_nodes = 1
        mock_manager_instance.check_coverage.return_value.coverage_ratio = 1.0
        mock_manager_instance.check_coverage.return_value.node_details = []

        # Import function to test
        from playwright_automation import run_login_tests
        
        # Run
        print("Calling run_login_tests with node_coverage_mode=True...")
        await run_login_tests(
            excel_path=Path("dummy.xlsx"),
            node_coverage_mode=True
        )
        
        # Verify NodeCoverageManager init args
        print("Checking NodeCoverageManager instantiation...")
        if MockManager.called:
            args, kwargs = MockManager.call_args
            print(f"Call arguments: {kwargs}")
            
            passed_headless = kwargs.get('headless')
            if passed_headless == "EXPECTED_HEADLESS_VALUE":
                print("SUCCESS: headless parameter was passed correctly from settings!")
            else:
                print(f"FAILURE: headless parameter mismatch. Expected 'EXPECTED_HEADLESS_VALUE', got '{passed_headless}'")
        else:
            print("FAILURE: NodeCoverageManager was not instantiated.")

if __name__ == "__main__":
    try:
        asyncio.run(verify_headless_passing())
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
