"""
Script per importar resultats dels fitxers Excel a la base de dades SQLite.
Això permetrà que els gràfics de tendències al dashboard mostrin dades.
"""
import pandas as pd
from pathlib import Path
from datetime import datetime
from loguru import logger
from settings_manager import settings_manager
from database_manager import DatabaseManager
from repositories.models import TestResult

def parse_timestamp_from_filename(filename: str) -> str:
    """Extreu el timestamp del nom del fitxer Excel"""
    try:
        # Format: results_20251229T213020.520698.xlsx
        # o results_20251209_103204.xlsx
        parts = filename.replace("results_", "").replace(".xlsx", "")
        
        if "T" in parts:
            # Format amb T: 20251229T213020.520698
            date_time = parts.split(".")[0]  # Eliminar microsegons
            dt = datetime.strptime(date_time, "%Y%m%dT%H%M%S")
        else:
            # Format antic: 20251209_103204
            dt = datetime.strptime(parts, "%Y%m%d_%H%M%S")
        
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception as e:
        logger.warning(f"No s'ha pogut parsejar timestamp de {filename}: {e}")
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def import_excel_results_to_db():
    """Importa tots els resultats dels fitxers Excel a la base de dades"""
    settings = settings_manager.get_settings()
    db_manager = DatabaseManager(settings.db_path)
    
    # Buscar tots els fitxers de resultats en múltiples ubicacions
    search_paths = [
        Path("."),  # Directori arrel del projecte
        settings.reports_dir,  # Directori de reports
    ]
    
    excel_files = []
    for search_path in search_paths:
        if search_path.exists():
            excel_files.extend(list(search_path.glob("results_*.xlsx")))
    
    # Eliminar duplicats (per si un fitxer està en dos llocs)
    excel_files = list(set(excel_files))
    excel_files = sorted(excel_files)
    
    logger.info(f"Trobats {len(excel_files)} fitxers de resultats Excel")
    
    imported_count = 0
    error_count = 0
    
    for excel_file in excel_files:
        try:
            logger.info(f"Processant {excel_file.name}...")
            
            # Llegir Excel
            df = pd.read_excel(excel_file)
            
            # Normalitzar noms de columnes
            df.columns = [str(col).strip().lower().replace(' ', '_') for col in df.columns]
            
            # Extreure timestamp del nom del fitxer
            execution_timestamp = parse_timestamp_from_filename(excel_file.name)
            
            # Calcular estadístiques
            total_tests = len(df)
            success_count = len(df[df['login_status'].str.upper().isin(['OK', 'COBERTURA TOTAL', 'COBERTURA PARCIAL'])])
            failure_count = len(df[~df['login_status'].str.upper().isin(['OK', 'COBERTURA TOTAL', 'COBERTURA PARCIAL', 'SKIPPED'])])
            skipped_count = len(df[df['login_status'].str.upper() == 'SKIPPED'])
            
            # Calcular durada total (si existeix la columna)
            duration = 0.0
            if 'processing_time' in df.columns:
                duration = df['processing_time'].sum()
            
            # Detectar entorn (si existeix la columna)
            environment = 'UNKNOWN'
            if 'environment' in df.columns and len(df) > 0:
                environment = str(df['environment'].iloc[0]).upper()
            
            # Metadata
            metadata = {
                'source': 'Excel Import',
                'original_file': excel_file.name,
                'import_date': datetime.now().isoformat()
            }
            
            # Guardar execució
            execution_id = db_manager.save_execution(
                timestamp=execution_timestamp,
                total_tests=total_tests,
                success_count=success_count,
                failure_count=failure_count,
                skipped_count=skipped_count,
                duration=duration,
                environment=environment,
                metadata=metadata
            )
            
            if execution_id > 0:
                # Convertir files a TestResult objects
                test_results = []
                for _, row in df.iterrows():
                    test_result = TestResult(
                        test_id=str(row.get('id', '')),
                        nom_aplicacio=str(row.get('nom_aplicacio', row.get('nom_aplicació', ''))),
                        url=str(row.get('url', '')),
                        login_status=str(row.get('login_status', 'UNKNOWN')),
                        error_message=str(row.get('error_message', '')),
                        processing_time=float(row.get('processing_time', 0.0)),
                        duration=float(row.get('processing_time', 0.0)),  # Utilitzar processing_time com duration
                        environment=environment,
                        autenticacio=str(row.get('autenticacio', '')),
                        lot=str(row.get('lot', '')),
                        gestor=str(row.get('gestor', ''))
                    )
                    
                    test_results.append(test_result)
                
                # Guardar resultats individuals
                db_manager.save_test_results(execution_id, test_results)
                
                logger.success(f"✅ Importat {excel_file.name} - Execution ID: {execution_id}")
                imported_count += 1
            else:
                logger.error(f"❌ Error creant execució per {excel_file.name}")
                error_count += 1
                
        except Exception as e:
            logger.error(f"❌ Error processant {excel_file.name}: {e}")
            error_count += 1
    
    logger.info(f"\n📊 Resum de la importació:")
    logger.info(f"  ✅ Fitxers importats: {imported_count}")
    logger.info(f"  ❌ Errors: {error_count}")
    logger.info(f"  📁 Base de dades: {settings.db_path}")
    
    # Verificar les dades importades
    try:
        import sqlite3
        conn = sqlite3.connect(settings.db_path)
        cursor = conn.cursor()
        
        # Comptar execucions
        cursor.execute("SELECT COUNT(*) FROM executions")
        exec_count = cursor.fetchone()[0]
        
        # Comptar resultats
        cursor.execute("SELECT COUNT(*) FROM test_results")
        result_count = cursor.fetchone()[0]
        
        conn.close()
        
        logger.info(f"\n📈 Dades a la base de dades:")
        logger.info(f"  📊 Execucions totals: {exec_count}")
        logger.info(f"  📋 Resultats totals: {result_count}")
        
    except Exception as e:
        logger.error(f"Error verificant la base de dades: {e}")

if __name__ == "__main__":
    logger.info("🚀 Iniciant importació de resultats Excel a la base de dades SQLite")
    import_excel_results_to_db()
    logger.success("✅ Importació completada!")
