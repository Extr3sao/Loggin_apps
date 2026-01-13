
import pandas as pd
import os

def analyze_results(file_path):
    print(f"Analyzing results from: {file_path}")
    try:
        df = pd.read_excel(file_path)
        print(f"Columns found: {list(df.columns)}")
        # Normalize columns
        df.columns = [c.strip().lower() for c in df.columns]
        
        total = len(df)
        passed = len(df[df['login_status'] == 'OK'])
        failed = len(df[df['login_status'] != 'OK'])
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed/Skipped: {failed}")
        
        failures = df[df['login_status'] != 'OK']
        
        print("\n--- FAILURE ANALYSIS ---")
        for index, row in failures.iterrows():
            test_id = row.get('test_id', 'N/A')
            url = row.get('url', 'N/A')
            status = row.get('login_status', 'N/A')
            error = row.get('error_message', '')
            har = row.get('har_path', '')
            
            print(f"ID: {test_id} | Status: {status}")
            print(f"URL: {url}")
            print(f"Error: {error}")
            print(f"HAR: {har}")
            print("-" * 40)
            
    except Exception as e:
        print(f"Error reading Excel: {e}")

if __name__ == "__main__":
    analyze_results("results_20251127_092954.xlsx")
