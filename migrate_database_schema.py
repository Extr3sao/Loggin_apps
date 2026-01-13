"""
Script per actualitzar l'esquema de la base de dades SQLite.
Afegeix columnes que falten a la taula test_results.
"""
import sqlite3
from pathlib import Path
from loguru import logger
from settings_manager import settings_manager

def migrate_database():
    """Actualitza l'esquema de la base de dades afegint columnes que falten"""
    settings = settings_manager.get_settings()
    db_path = settings.db_path
    
    if not Path(db_path).exists():
        logger.warning(f"La base de dades no existeix a {db_path}")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Obtenir columnes actuals de test_results
        cursor.execute("PRAGMA table_info(test_results)")
        existing_columns = {row[1] for row in cursor.fetchall()}
        
        logger.info(f"Columnes existents a test_results: {existing_columns}")
        
        # Definir columnes que necessitem
        columns_to_add = {
            'login_status': 'TEXT',
            'processing_time': 'REAL DEFAULT 0.0',
            'environment': 'TEXT DEFAULT "UNKNOWN"',
            'autenticacio': 'TEXT DEFAULT ""',
            'lot': 'TEXT DEFAULT ""',
            'gestor': 'TEXT DEFAULT ""'
        }
        
        # Afegir columnes que falten
        added_count = 0
        for col_name, col_type in columns_to_add.items():
            if col_name not in existing_columns:
                try:
                    logger.info(f"Afegint columna: {col_name} {col_type}")
                    cursor.execute(f"ALTER TABLE test_results ADD COLUMN {col_name} {col_type}")
                    conn.commit()
                    added_count += 1
                    logger.success(f"✅ Columna {col_name} afegida correctament")
                except Exception as e:
                    logger.error(f"❌ Error afegint columna {col_name}: {e}")
            else:
                logger.info(f"⏭️  Columna {col_name} ja existeix")
        
        # Migrar dades de 'status' a 'login_status' si login_status està buida
        if 'status' in existing_columns and 'login_status' in columns_to_add:
            try:
                logger.info("Migrant dades de 'status' a 'login_status'...")
                cursor.execute("""
                    UPDATE test_results 
                    SET login_status = status 
                    WHERE login_status IS NULL OR login_status = ''
                """)
                conn.commit()
                logger.success("✅ Dades migrades de 'status' a 'login_status'")
            except Exception as e:
                logger.warning(f"Error migrant dades: {e}")
        
        # Migrar dades de 'duration' a 'processing_time' si processing_time està buida
        if 'duration' in existing_columns and 'processing_time' in columns_to_add:
            try:
                logger.info("Migrant dades de 'duration' a 'processing_time'...")
                cursor.execute("""
                    UPDATE test_results 
                    SET processing_time = duration 
                    WHERE processing_time IS NULL OR processing_time = 0.0
                """)
                conn.commit()
                logger.success("✅ Dades migrades de 'duration' a 'processing_time'")
            except Exception as e:
                logger.warning(f"Error migrant dades: {e}")
        
        conn.close()
        
        logger.info(f"\n📊 Resum de la migració:")
        logger.info(f"  ✅ Columnes afegides: {added_count}")
        logger.info(f"  📁 Base de dades: {db_path}")
        
        # Verificar l'esquema actualitzat
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(test_results)")
        all_columns = cursor.fetchall()
        conn.close()
        
        logger.info(f"\n📋 Columnes finals de test_results:")
        for col in all_columns:
            logger.info(f"  - {col[1]} ({col[2]})")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error durant la migració: {e}")
        return False

if __name__ == "__main__":
    logger.info("🚀 Iniciant migració de l'esquema de la base de dades")
    if migrate_database():
        logger.success("✅ Migració completada!")
    else:
        logger.error("❌ Migració fallida!")
