import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
from loguru import logger

# Afegir directori actual al path
sys.path.append(str(Path.cwd()))

from repositories.models import TestResult
from repositories.excel_repository import ExcelRepository
from repositories.sqlite_repository import SQLiteRepository
from database_manager import DatabaseManager

def verify_repositories():
    logger.info("Iniciant verificació de repositoris...")
    
    # 1. Setup
    test_db = Path("test_repo.db")
    test_excel = Path("test_repo.xlsx")
    
    if test_db.exists(): test_db.unlink()
    
    # Crear Excel de prova
    df = pd.DataFrame([
        {'id': 'TEST_001', 'nom_aplicacio': 'App Test', 'url': 'https://google.com', 'autenticacio': 'none'}
    ])
    df.to_excel(test_excel, index=False)
    
    try:
        # 2. Verificar ExcelRepository
        logger.info("Verificant ExcelRepository...")
        excel_repo = ExcelRepository(test_excel)
        tests = excel_repo.load_tests()
        
        assert len(tests) == 1
        assert tests[0].id == 'TEST_001'
        logger.info("✅ ExcelRepository.load_tests OK")
        
        # 3. Verificar SQLiteRepository
        logger.info("Verificant SQLiteRepository...")
        sqlite_repo = SQLiteRepository(test_db)
        
        # Crear resultats de prova
        results = [
            TestResult(
                test_id="TEST_001",
                nom_aplicacio="App Test",
                url="https://google.com",
                login_status="OK",
                duration=1.5
            )
        ]
        
        metadata = {
            'start_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'end_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'environment': 'TEST'
        }
        
        sqlite_repo.save_results(results, metadata)
        
        # Verificar que s'ha guardat
        history = sqlite_repo.get_history()
        assert len(history) == 1
        assert history[0].total_tests == 1
        assert history[0].success_count == 1
        logger.info("✅ SQLiteRepository.save_results & get_history OK")
        
        logger.success("Totes les verificacions han passat correctament!")
        
    except Exception as e:
        logger.error(f"❌ Error durant la verificació: {e}")
        raise
    finally:
        # Cleanup
        if test_db.exists(): test_db.unlink()
        if test_excel.exists(): test_excel.unlink()
        # Netejar fitxers resultats generats per ExcelRepository si n'hi ha
        for f in Path.cwd().glob("results_*_test_repo.xlsx"):
            f.unlink()

if __name__ == "__main__":
    verify_repositories()
