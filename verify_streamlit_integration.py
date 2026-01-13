
import sys
import os
from unittest.mock import MagicMock, AsyncMock, patch
import asyncio

# Mock libraries that might not be available or we don't want to actually load
sys.modules['streamlit'] = MagicMock()
sys.modules['st_aggrid'] = MagicMock()
sys.modules['playwright.async_api'] = MagicMock()

# Mock internal modules to avoid running real logic
sys.modules['playwright_automation'] = MagicMock()
sys.modules['repositories.excel_repository'] = MagicMock()
sys.modules['repositories.database_repository'] = MagicMock()
sys.modules['settings_manager'] = MagicMock()
sys.modules['report_generator'] = MagicMock()
sys.modules['utils'] = MagicMock()

# Now we can safely import the view, but we need to patch the specific imports inside it
# Because the file "views/execution_view.py" does "from playwright_automation import run_login_tests"
# we need to make sure those are accessible.

# Setup mocks
mock_st = sys.modules['streamlit']
# Simulate checkbox "Activar mode cobertura de nodes" returning True
# The order of checkboxes in the file is: Use Headless, Filter, Node Coverage
# We can configure side_effect or return_value depending on how many checkboxes there are.
# In the code:
# use_headless = st.checkbox(...)
# filter_option = st.checkbox(...)
# node_coverage_option = st.checkbox(...)
mock_st.checkbox.side_effect = [False, False, True] # Headless=False, Filter=False, NodeCoverage=True
# Simulate Start button = True
mock_st.button.return_value = True 
# Simulate session state
mock_st.session_state = {'excel_input_path': 'dummy.xlsx'}
mock_st.columns.return_value = (MagicMock(), MagicMock())
mock_st.expander.return_value.__enter__.return_value = MagicMock()

# Mock run_login_tests
mock_run_login_tests = AsyncMock()
mock_run_login_tests.return_value = ([], {}) # returns results, meta

# Patching where `views.execution_view` looks for them
with patch('views.execution_view.run_login_tests', mock_run_login_tests):
    # We also need to patch asyncio.run because the view calls it
    # But asyncio.run cannot be easily nested if we are already in async (we are not).
    # However the view calls asyncio.run(run_wrapper())
    # We want to intercept that call or let it run the mock.
    
    # We'll just define the module execution
    try:
        import views.execution_view as execution_view
        
        # Override the imports inside the module just in case
        execution_view.run_login_tests = mock_run_login_tests
        
        # We need to mock Path.exists to return True
        with patch('pathlib.Path.exists', return_value=True):
             # Run the function
             print("Executing show_execution()...")
             execution_view.show_execution()
             
             # Verify run_login_tests was called
             print("Verifying run_login_tests call...")
             if mock_run_login_tests.called:
                 args, kwargs = mock_run_login_tests.call_args
                 node_coverage_mode = kwargs.get('node_coverage_mode')
                 print(f"run_login_tests called with node_coverage_mode={node_coverage_mode}")
                 
                 if node_coverage_mode is True:
                     print("SUCCESS: Node Coverage mode passed correctly!")
                 else:
                     print(f"FAILURE: Node Coverage mode was {node_coverage_mode}, expected True.")
             else:
                 print("FAILURE: run_login_tests was NOT called.")

    except Exception as e:
        print(f"EXCEPTION during verification: {e}")
        import traceback
        traceback.print_exc()
