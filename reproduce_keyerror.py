import pandas as pd
import numpy as np

def get_app_performance(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or 'Nom Aplicació' not in df.columns:
        return pd.DataFrame()

    df_clean = df.dropna(subset=['Nom Aplicació'])
    if df_clean.empty:
        return pd.DataFrame()

    print("Columns before agg:", df_clean.columns.tolist())
    
    # Simulate the exact agg call
    try:
        perf = df_clean.groupby('Nom Aplicació').agg({
            'Temps Total (s)': lambda x: pd.to_numeric(x, errors='coerce').mean(),
            'Estat Login': lambda x: (x.astype(str).str.upper() == 'OK').mean() * 100,
            'ID': 'count'
        }).reset_index()
    except Exception as e:
        print(f"Aggregation failed: {e}")
        raise

    print("Columns after agg:", perf.columns.tolist())

    perf = perf.rename(columns={
        'Temps Total (s)': 'avg_time',
        'Estat Login': 'success_rate',
        'ID': 'executions'
    })
    
    print("Columns after rename:", perf.columns.tolist())

    return perf.sort_values('avg_time', ascending=False)

def test_repro():
    print("--- Test 1: Normal case ---")
    df = pd.DataFrame({
        'Nom Aplicació': ['App1', 'App2'],
        'Temps Total (s)': [1.5, 2.0],
        'Estat Login': ['OK', 'KO'],
        'ID': [1, 2]
    })
    try:
        get_app_performance(df)
        print("Test 1 Passed")
    except Exception as e:
        print(f"Test 1 Failed: {e}")

    print("\n--- Test 2: Missing 'Temps Total (s)' column ---")
    df = pd.DataFrame({
        'Nom Aplicació': ['App1'],
        'Estat Login': ['OK'],
        'ID': [1]
    })
    # NOTE: In the real app, load_all_execution_data ensures the column exists (as None), 
    # but let's see what happens if it doesn't.
    try:
        get_app_performance(df)
        print("Test 2 Passed")
    except Exception as e:
        print(f"Test 2 Failed: {e}")

    print("\n--- Test 3: 'Temps Total (s)' exists but is all None ---")
    df = pd.DataFrame({
        'Nom Aplicació': ['App1'],
        'Estat Login': ['OK'],
        'ID': [1],
        'Temps Total (s)': [None]
    })
    try:
        get_app_performance(df)
        print("Test 3 Passed")
    except Exception as e:
        print(f"Test 3 Failed: {e}")

    print("\n--- Test 4: 'Temps Total (s)' with typo/space ---")
    df = pd.DataFrame({
        'Nom Aplicació': ['App1'],
        'Estat Login': ['OK'],
        'ID': [1],
        'Temps Total (s) ': [1.5] # Note trailing space, but NO correct column
    })
    # This simulates if the "ensure column exists" logic FAILED or wasn't called.
    try:
        get_app_performance(df)
        print("Test 4 Passed")
    except Exception as e:
        print(f"Test 4 Failed: {e}")

if __name__ == "__main__":
    test_repro()
