import sys
import os

# Add parent directory to path to find layout
sys.path.append(os.path.abspath("c:/Users/45485456N/OneDrive - Generalitat de Catalunya/projectes/Gicloud/Automatització proves/code/gicar_login_tester - còpia"))

from playwright_automation import LoginTestResult

def verify_structure():
    print("Verifying LoginTestResult structure...")
    res = LoginTestResult("test_id")
    
    # Check new fields
    assert hasattr(res, "detected_nodes"), "detected_nodes field missing"
    assert hasattr(res, "node_coverage_info"), "node_coverage_info field missing"
    assert isinstance(res.detected_nodes, list), "detected_nodes should be a list"
    assert isinstance(res.node_coverage_info, dict), "node_coverage_info should be a dict"
    
    # Check to_dict output
    data = res.to_dict()
    assert "nodes" in data, "'nodes' key missing in to_dict()"
    assert "node_coverage" in data, "'node_coverage' key missing in to_dict()"
    
    print("Verification passed!")

if __name__ == "__main__":
    verify_structure()
