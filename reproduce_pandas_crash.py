
import pandas as pd
import numpy as np

def test_crash():
    # Create sample DataFrame
    data = {
        'Nom Aplicació': ['App1', 'App1', 'App2', 'App2'],
        'Temps Total (s)': [1.0, 2.0, 3.0, 4.0],
        'Estat Login': ['OK', 'KO', 'OK', 'OK'],
        'ID': [1, 2, 3, 4]
    }
    df = pd.DataFrame(data)
    
    print("Original DataFrame:")
    print(df)
    print(f"Pandas version: {pd.__version__}")

    try:
        # Mimic logic in analytics_service.py
        perf = df.groupby('Nom Aplicació').apply(
            lambda x: pd.Series({
                'avg_time': pd.to_numeric(x['Temps Total (s)'], errors='coerce').mean(),
                'success_rate': (x['Estat Login'].astype(str).str.upper() == 'OK').mean() * 100,
                'executions': len(x)
            })
        )
        
        print("\nResult of apply (before reset_index):")
        print(perf)
        print("Columns:", perf.columns)
        print("Index name:", perf.index.name)
        
        # This is where it crashes
        perf = perf.reset_index()
        print("\nResult after reset_index:")
        print(perf)
        
    except Exception as e:
        print(f"\nCRASHED as expected: {e}")

if __name__ == "__main__":
    test_crash()
