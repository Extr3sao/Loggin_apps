
import pandas as pd
import sys

def analyze_failures(file_path, target_ids):
    print(f"Analyzing failures in {file_path} for IDs: {target_ids}")
    try:
        df = pd.read_excel(file_path)
        # Normalize columns
        df.columns = [c.strip().lower() for c in df.columns]
        
        # Filter by ID
        # Convert target_ids to strings for comparison if needed, or keep as int
        # Filter
        failures = df[df['id'].isin(target_ids)]
        
        if failures.empty:
            print("No matching test IDs found.")
            return

        print("\n--- DETAILED FAILURE ANALYSIS ---")
        for index, row in failures.iterrows():
            test_id = row.get('id', 'N/A')
            url = row.get('url', 'N/A')
            status = row.get('login_status', 'N/A')
            error = row.get('error_message', 'N/A')
            har = row.get('har_path', 'N/A')
            
            print(f"ID: {test_id}")
            print(f"URL: {url}")
            print(f"Status: {status}")
            print(f"Error: {error}")
            print(f"HAR: {har}")
            print("-" * 40)
            
    except Exception as e:
        print(f"Error analyzing Excel: {e}")

if __name__ == "__main__":
    ids = [18, 42, 92, 236, 262, 279, 325, 326, 361, 362, 366, 377]
    analyze_failures("results_20251127_212638.xlsx", ids)
