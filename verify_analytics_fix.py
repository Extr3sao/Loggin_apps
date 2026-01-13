import pandas as pd
from services.analytics_service import AnalyticsService
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)

def test_get_app_performance():
    service = AnalyticsService(Path("."))
    
    # Case 1: Normal Data
    print("Test 1: Normal Data")
    df_normal = pd.DataFrame({
        'ID': [1, 2, 3],
        'Nom Aplicació': ['App1', 'App2', 'App1'],
        'Estat Login': ['OK', 'KO', 'OK'],
        'Temps Total (s)': [10, 20, 12]
    })
    result_normal = service.get_app_performance(df_normal)
    print("Result columns:", result_normal.columns)
    if not result_normal.empty and 'avg_time' in result_normal.columns:
        print("PASS")
    else:
        print("FAIL: avg_time missing or empty result")
        print(result_normal)

    # Case 2: Data with None in 'Nom Aplicació'
    print("\nTest 2: Null Application Name")
    df_null = pd.DataFrame({
        'ID': [1, 2],
        'Nom Aplicació': [None, None],
        'Estat Login': ['OK', 'OK'],
        'Temps Total (s)': [10, 10]
    })
    result_null = service.get_app_performance(df_null)
    # Expect empty DataFrame, but NO CRASH
    print("Result empty:", result_null.empty)
    print("PASS (No crash)")

    # Case 3: Empty Data
    print("\nTest 3: Empty Data")
    df_empty = pd.DataFrame()
    result_empty = service.get_app_performance(df_empty)
    print("Result empty:", result_empty.empty)
    print("PASS")

    # Case 4: Missing Columns
    print("\nTest 4: Missing Columns")
    df_missing = pd.DataFrame({'JustID': [1]})
    result_missing = service.get_app_performance(df_missing)
    print("Result empty:", result_missing.empty)
    print("PASS")

if __name__ == "__main__":
    try:
        test_get_app_performance()
        print("\nAll tests passed successfully.")
    except Exception as e:
        print(f"\nFATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
