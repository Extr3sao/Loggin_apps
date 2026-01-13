
from repositories.excel_repository import ExcelRepository
from pathlib import Path
import logging

# Configure basic logging to see the output
logging.basicConfig(level=logging.INFO)

def verify_sorting():
    repo = ExcelRepository(Path("reproduce_input.xlsx"))
    tests = repo.load_tests()
    
    print("\n--- Loaded Test IDs ---")
    ids = [t.id for t in tests]
    print(ids)
    
    # Check if sorted
    sorted_ids = sorted(ids, key=lambda x: int(x) if x.isdigit() else 999999)
    if ids == sorted_ids:
        print("\n✅ SUCCESS: Tests are sorted by ID.")
    else:
        print("\n❌ FAILURE: Tests are NOT sorted.")
        print(f"Expected: {sorted_ids}")

if __name__ == "__main__":
    verify_sorting()
