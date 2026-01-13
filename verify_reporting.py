import sys
from pathlib import Path
import pandas as pd

# Add root to sys.path
sys.path.append(str(Path(__file__).parent))

from playwright_automation import LoginTestResult
from report_generator import PDFReportGenerator
from utils import update_excel_with_results
from repositories.models import NodeCoverageResult

def verify_reporting():
    print("Iniciant verificació de reporting...")
    
    # 1. Crear resultats simulats
    result = LoginTestResult("TEST-001")
    result.nom_aplicacio = "Test App"
    result.url = "http://test.com"
    result.login_status = "OK"
    result.processing_time = 1.5
    
    # Afegir dades de cobertura
    result.detected_nodes = ["node1", "node2"]
    result.node_coverage_info = {
        "expected": 2,
        "seen": 2,
        "ratio": 1.0,
        "attempts": 2,
        "status": "FULL_COVERAGE"
    }
    
    results = [result]
    
    # 2. Verificar Excel Update (via utils)
    print("Verificant Excel...")
    dummy_excel = Path("dummy_tests.xlsx")
    output_excel = Path("dummy_results.xlsx")
    
    # Crear excel dummy inicial
    df = pd.DataFrame([{"id": "TEST-001", "url": "http://test.com"}])
    df.to_excel(dummy_excel, index=False)
    
    try:
        success = update_excel_with_results(dummy_excel, results, output_excel)
        if success:
            print("✅ Excel generat correctament.")
            # Verificar contingut
            df_out = pd.read_excel(output_excel)
            # Normalitzar noms columnes per verificar
            df_out.columns = [c.lower() for c in df_out.columns]
            
            if 'node_coverage_status' in df_out.columns:
                 print(f"✅ Columna node_coverage_status trobada. Valor: {df_out['node_coverage_status'][0]}")
            else:
                 print("❌ Columna node_coverage_status NO trobada!")
                 
            if 'nodes_detected' in df_out.columns:
                 print(f"✅ Columna nodes_detected trobada. Valor: {df_out['nodes_detected'][0]}")
        else:
            print("❌ Error generant Excel.")
    except Exception as e:
        print(f"❌ Excepció Excel: {e}")
        
    # 3. Verificar PDF Generation
    print("Verificant PDF...")
    pdf_out = Path("dummy_report.pdf")
    try:
        gen = PDFReportGenerator()
        metadata = {"start_time": "2023-10-27 10:00:00"}
        gen.generate_report(results, pdf_out, metadata)
        
        if pdf_out.exists():
            print(f"✅ PDF generat correctament: {pdf_out}")
            pdf_size = pdf_out.stat().st_size
            if pdf_size > 1000:
                print(f"✅ Mida del PDF sembla correcta ({pdf_size} bytes)")
            else:
                print("⚠️ PDF massa petit, potser està buit.")
        else:
            print("❌ El PDF no s'ha creat.")
            
    except Exception as e:
        print(f"❌ Excepció PDF: {e}")
        import traceback
        traceback.print_exc()

    # Neteja
    if dummy_excel.exists(): dummy_excel.unlink()
    # Deixem els outputs per inspecció manual si cal
    print("Fi de la verificació.")

if __name__ == "__main__":
    verify_reporting()
