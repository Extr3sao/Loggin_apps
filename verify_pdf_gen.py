
from pathlib import Path
from report_generator import PDFReportGenerator
from playwright_automation import LoginTestResult
from datetime import datetime

# Create dummy result with node coverage
result = LoginTestResult("TEST_001", "App Test", "https://example.com")
result.login_status = "OK"
result.processing_time = 5.5
result.detected_nodes = ["NodeA", "NodeB"]
result.node_coverage_info = {
    "expected": 3,
    "seen": 2,
    "ratio": 0.66,
    "status": "PARTIAL_COVERAGE",
    "attempts": 5
}
result.node_attempts = [
    {"attempt_number": 1, "node_id": "NodeA", "status_code": 200, "response_time_ms": 150, "detection_method": "header"},
    {"attempt_number": 2, "node_id": "NodeB", "status_code": 200, "response_time_ms": 160, "detection_method": "cookie"},
    {"attempt_number": 3, "node_id": "NodeA", "status_code": 200, "response_time_ms": 140, "detection_method": "header"},
    {"attempt_number": 4, "node_id": "Unknown", "status_code": 500, "response_time_ms": 500, "detection_method": "unknown"},
    {"attempt_number": 5, "node_id": "NodeB", "status_code": 200, "response_time_ms": 155, "detection_method": "cookie"}
]

generator = PDFReportGenerator()
output_path = Path("test_report_coverage.pdf")
metadata = {
    "build_id": "TEST", 
    "app_version": "1.0", 
    "executor_user": "User", 
    "start_time": datetime.now().isoformat(),
    "end_time": datetime.now().isoformat()
}

print("Generating report...")
success = generator.generate_report([result], output_path, metadata)

if success and output_path.exists():
    print("PDF generated successfully.")
    import os
    print(f"File size: {os.path.getsize(output_path)} bytes")
else:
    print("Failed to generate PDF.")
    exit(1)
