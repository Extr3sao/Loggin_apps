
import json
import os
import sys
from datetime import datetime
from urllib.parse import urlparse

def analyze_har(file_path):
    print(f"\n{'='*80}")
    print(f"ANALYZING: {os.path.basename(file_path)}")
    print(f"{'='*80}")

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            har_data = json.load(f)
    except Exception as e:
        print(f"Error loading HAR file: {e}")
        return

    log = har_data.get('log', {})
    entries = log.get('entries', [])
    pages = log.get('pages', [])

    # 1. Page Load Timings
    print(f"\n--- PAGE LOAD TIMINGS ---")
    for page in pages:
        timings = page.get('pageTimings', {})
        on_content_load = timings.get('onContentLoad', -1)
        on_load = timings.get('onLoad', -1)
        print(f"Page ID: {page.get('id')}")
        print(f"  - DOMContentLoaded: {on_content_load} ms")
        print(f"  - Load: {on_load} ms")
        if on_load == -1:
            print("  [!] 'load' event never fired or not recorded.")

    # 2. Slow Requests & Blocking Resources
    print(f"\n--- SLOW REQUESTS (>3s) ---")
    long_redirects = []
    auth_issues = []
    
    for entry in entries:
        request = entry.get('request', {})
        response = entry.get('response', {})
        timings = entry.get('timings', {})
        time_total = entry.get('time', 0)
        url = request.get('url', '')
        status = response.get('status', 0)
        
        # Check for slow requests
        if time_total > 3000:
            print(f"[{status}] {time_total:.2f}ms - {url[:100]}...")
            if timings.get('wait', 0) > 1000:
                print(f"    -> High TTFB (Wait): {timings.get('wait'):.2f}ms")
            if timings.get('receive', 0) > 1000:
                print(f"    -> High Download (Receive): {timings.get('receive'):.2f}ms")

        # Check for Auth Issues (401, 403, 404)
        if status in [401, 403, 404]:
            auth_issues.append(f"[{status}] {url}")

        # Check for Redirects
        if response.get('redirectURL'):
            long_redirects.append({
                'from': url,
                'to': response.get('redirectURL'),
                'time': time_total,
                'status': status
            })

    # 3. Auth & Redirect Analysis
    print(f"\n--- AUTHENTICATION & ERRORS ---")
    if auth_issues:
        for issue in auth_issues:
            print(issue)
    else:
        print("No 401/403/404 errors found.")

    print(f"\n--- REDIRECT CHAINS (SAML/SSO) ---")
    # Try to reconstruct chains
    if long_redirects:
        for r in long_redirects:
            if "saml" in r['from'].lower() or "gicar" in r['from'].lower() or "idp" in r['from'].lower():
                 print(f"[{r['status']}] {r['time']:.2f}ms: {r['from'][:80]}... -> {r['to'][:80]}...")

    # 4. SAML Specifics
    print(f"\n--- SAML SPECIFICS ---")
    saml_requests = [e for e in entries if "SAML" in e['request']['url'] or "SAML" in str(e['request'].get('postData', ''))]
    if saml_requests:
        print(f"Found {len(saml_requests)} SAML-related requests.")
        for req in saml_requests:
            print(f" - {req['request']['url'][:100]}")
    else:
        print("No explicit SAML requests found (might be hidden in redirect params or encrypted).")

# List of files to analyze
files_to_analyze = [
    r"reports\har\108_20251124_082717.har",
    r"reports\har\10_20251118_163547.har",
    r"reports\har\105_20251120_092624.har"
]

base_path = r"c:\Users\45485456N\Downloads\Gicloud\Automatització proves\code\gicar_login_tester - còpia"

for rel_path in files_to_analyze:
    full_path = os.path.join(base_path, rel_path)
    if os.path.exists(full_path):
        analyze_har(full_path)
    else:
        print(f"File not found: {full_path}")
