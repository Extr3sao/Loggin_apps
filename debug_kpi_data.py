
import pandas as pd
from pathlib import Path
import os
import glob

def debug_latest_result():
    base_dir = Path(os.getcwd())
    reports_dirs = [base_dir, base_dir / "reports"]
    
    # Try to find latest results_*.xlsx
    files = []
    for d in reports_dirs:
        if d.exists():
            files.extend(list(d.glob("results_*.xlsx")))
            
    if not files:
        print("No result files found.")
        return

    # Sort by mtime
    latest_file = max(files, key=lambda f: f.stat().st_mtime)
    print(f"DEBUG: Inspecting file: {latest_file}")
    
    try:
        df = pd.read_excel(latest_file)
        print("DEBUG: Columns found:", list(df.columns))
        
        # Check for status columns variations
        status_cols = [c for c in df.columns if 'login' in c.lower() or 'estat' in c.lower() or 'status' in c.lower()]
        print(f"DEBUG: Potential status columns: {status_cols}")
        
        for col in status_cols:
            print(f"DEBUG: Unique values in '{col}': {df[col].unique()}")
            print(f"DEBUG: Null count in '{col}': {df[col].isna().sum()}")
            
        print(f"DEBUG: Total rows: {len(df)}")
            
    except Exception as e:
        print(f"ERROR reading file: {e}")

if __name__ == "__main__":
    debug_latest_result()
