
import pandas as pd
import numpy as np

def test_crash_duplicates():
    print("--- Testing Duplicate Columns ---")
    data = {
        'Nom Aplicació': ['App1', 'App2'],
        'Temps Total (s)': [1.0, 3.0],
        'Estat Login': ['OK', 'KO'],
        'ID': [1, 2]
    }
    df = pd.DataFrame(data)
    # Add duplicate column by concat
    df = pd.concat([df, df[['Nom Aplicació']]], axis=1)
    
    print("DataFrame with duplicates:")
    print(df)
    
    try:
        # Mimic logic
        # Note: groupby on duplicate column might be ambiguous
        perf = df.groupby('Nom Aplicació').apply(
            lambda x: pd.Series({
                'avg_time': pd.to_numeric(x['Temps Total (s)'], errors='coerce').mean(),
                'success_rate': (x['Estat Login'].astype(str).str.upper() == 'OK').mean() * 100,
                'executions': len(x)
            })
        )
        
        print("\nResult of apply:")
        print(perf)
        print("Columns:", perf.columns)
        
        if 'Nom Aplicació' in perf.columns:
            perf = perf.reset_index(drop=True)
        else:
            perf = perf.reset_index()
        
        print("\nResult after reset_index (FIXED logic):")
        print(perf)
        
    except Exception as e:
        print(f"\nCRASHED as expected: {e}")

if __name__ == "__main__":
    test_crash_duplicates()
