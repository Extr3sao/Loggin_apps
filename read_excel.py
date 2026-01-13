import pandas as pd
try:
    df = pd.read_excel('coverage_test.xlsx')
    print(df.to_string())
except Exception as e:
    print(f"Error reading excel: {e}")
