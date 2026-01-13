import sqlite3
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
from loguru import logger
import json

class DatabaseManager:
    """Gestiona la base de dades SQLite per a l'històric d'execucions."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._initialize_db()

    def _get_connection(self):
        """Retorna una connexió a la base de dades amb row_factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        # Activar Foreign Keys
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _initialize_db(self):
        """Crea les taules necessàries si no existeixen."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Taula d'execucions (resum de la tirada)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS executions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp TEXT NOT NULL,
                        total_tests INTEGER DEFAULT 0,
                        success_count INTEGER DEFAULT 0,
                        failure_count INTEGER DEFAULT 0,
                        skipped_count INTEGER DEFAULT 0,
                        duration REAL DEFAULT 0.0,
                        environment TEXT,
                        metadata TEXT -- JSON per a dades extra
                    )
                """)

                # Taula de resultats individuals
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS test_results (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        execution_id INTEGER NOT NULL,
                        test_id TEXT,
                        app_name TEXT,
                        url TEXT,
                        status TEXT, -- OK, NOK, SKIPPED
                        error_message TEXT,
                        duration REAL,
                        screenshot_path TEXT,
                        final_url TEXT,
                        page_title TEXT,
                        auth_detected TEXT,
                        timestamp TEXT,
                        FOREIGN KEY(execution_id) REFERENCES executions(id) ON DELETE CASCADE
                    )
                """)

                # Taula de cobertura de nodes
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS node_coverage (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        test_id TEXT, -- Link lògic amb resultats
                        execution_id INTEGER, -- Link amb execució global
                        url TEXT,
                        environment TEXT,
                        expected_nodes INTEGER,
                        nodes_seen TEXT, -- Llista JSON o CSV
                        coverage_ratio REAL,
                        coverage_status TEXT,
                        attempts_count INTEGER,
                        duration REAL,
                        timestamp TEXT,
                        FOREIGN KEY(execution_id) REFERENCES executions(id) ON DELETE CASCADE
                    )
                """)

                # Taula d'intents individuals
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS node_attempts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        coverage_id INTEGER NOT NULL,
                        attempt_number INTEGER,
                        node_id TEXT,
                        detection_method TEXT,
                        status_code INTEGER,
                        response_time_ms REAL,
                        FOREIGN KEY(coverage_id) REFERENCES node_coverage(id) ON DELETE CASCADE
                    )
                """)
                
                # Crear índexs per millorar el rendiment de les consultes
                logger.info("Creant índexs per optimitzar consultes...")
                
                # Índex per timestamp d'execucions (usat en filtres de data)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_executions_timestamp 
                    ON executions(timestamp)
                """)
                
                # Índex per execution_id en test_results (usat en JOINs)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_test_results_execution_id 
                    ON test_results(execution_id)
                """)
                
                # Índex per status en test_results (usat en filtres d'estat)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_test_results_status 
                    ON test_results(status)
                """)
                
                # Índex per execution_id en node_coverage (usat en JOINs)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_node_coverage_execution_id 
                    ON node_coverage(execution_id)
                """)
                
                # Índex per node_id en node_attempts (usat en agrupacions)
                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_node_attempts_node_id 
                    ON node_attempts(node_id)
                """)
                
                conn.commit()
                logger.info(f"Base de dades inicialitzada amb índexs a: {self.db_path}")
        except Exception as e:
            logger.error(f"Error inicialitzant la base de dades: {e}")

    def save_execution(self, 
                       timestamp: str, 
                       total_tests: int, 
                       success_count: int, 
                       failure_count: int, 
                       skipped_count: int, 
                       duration: float, 
                       environment: str,
                       metadata: Dict[str, Any] = None) -> int:
        """
        Guarda una nova execució i retorna el seu ID.
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO executions (timestamp, total_tests, success_count, failure_count, skipped_count, duration, environment, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    timestamp, 
                    total_tests, 
                    success_count, 
                    failure_count, 
                    skipped_count, 
                    duration, 
                    environment,
                    json.dumps(metadata) if metadata else "{}"
                ))
                conn.commit()
                logger.info(f"Execució guardada a DB amb ID: {cursor.lastrowid}")
                return cursor.lastrowid
        except Exception as e:
            logger.error(f"Error guardant execució a DB: {e}")
            return -1

    def save_test_results(self, execution_id: int, results: List[Any]):
        """
        Guarda una llista de resultats de test vinculats a una execució.
        Accepta objectes LoginTestResult.
        """
        if execution_id < 0:
            logger.warning("ID d'execució invàlid, no es guarden els resultats.")
            return

        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                data_to_insert = []
                for r in results:
                    # Assumim que 'r' és una instància de LoginTestResult
                    # Extraiem les dades necessàries
                    
                    # Calcular durada total si existeix performance
                    duration = 0.0
                    if hasattr(r, 'performance') and r.performance:
                         # Sumar valors numèrics del diccionari de performance
                         duration = sum(v for v in r.performance.values() if isinstance(v, (int, float)))
                    elif hasattr(r, 'processing_time'):
                         duration = r.processing_time

                    data_to_insert.append((
                        execution_id,
                        r.test_id,
                        r.nom_aplicacio,
                        r.url,
                        r.login_status,
                        r.error_message,
                        duration,
                        str(r.login_screenshot) if r.login_screenshot else "",
                        r.final_url,
                        r.page_title,
                        getattr(r, 'auth_detected', 'other'),
                        datetime.now().isoformat()
                    ))

                cursor.executemany("""
                    INSERT INTO test_results (
                        execution_id, test_id, app_name, url, status, error_message, 
                        duration, screenshot_path, final_url, page_title, auth_detected, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, data_to_insert)
                
                conn.commit()
                logger.info(f"Guardats {len(data_to_insert)} resultats de test a la DB.")
        except Exception as e:
            logger.error(f"Error guardant resultats de test a DB: {e}")

    def get_recent_executions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retorna les últimes execucions. Si el límit és 0, les retorna totes."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                if limit > 0:
                    cursor.execute("""
                        SELECT * FROM executions ORDER BY id DESC LIMIT ?
                    """, (limit,))
                else:
                    cursor.execute("""
                        SELECT * FROM executions ORDER BY id DESC
                    """)
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error recuperant execucions: {e}")
            return []

    def clear_all_history(self) -> bool:
        """Elimina tot l'historial de la base de dades."""
        try:
            with self._get_connection() as conn:
                # Com que tenim ON DELETE CASCADE, esborrar executions esborrarà la resta
                conn.execute("DELETE FROM executions")
                conn.commit()
                logger.info("Historial de la base de dades esborrat correctament.")
                return True
        except Exception as e:
            logger.error(f"Error esborrant historial: {e}")
            return False

    def get_test_results_by_execution(self, execution_id: int) -> List[Dict[str, Any]]:
        """
        Retorna els resultats d'una execució específica.
        Alias per a get_test_results per compatibilitat.
        """
        return self.get_test_results(execution_id)

    def get_test_results(self, execution_id: int) -> List[Dict[str, Any]]:
        """Retorna els resultats d'una execució específica."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM test_results WHERE execution_id = ?
                """, (execution_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error recuperant resultats de test: {e}")
            return []

    def save_node_coverage(self, 
                          execution_id: int, 
                          test_id: str,
                          result: Any # Espera objecte amb node_coverage_info i node_attempts
                          ) -> int:
        """Guarda la cobertura de nodes i els seus intents."""
        try:
            info = getattr(result, 'node_coverage_info', {})
            attempts = getattr(result, 'node_attempts', [])
            
            if not info:
                return -1

            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Insertar cobertura principal
                # Convertir llista de nodes a string
                nodes_seen_str = ", ".join(getattr(result, 'detected_nodes', []))
                
                cursor.execute("""
                    INSERT INTO node_coverage (
                        test_id, execution_id, url, environment, expected_nodes, nodes_seen, 
                        coverage_ratio, coverage_status, attempts_count, duration, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    test_id,
                    execution_id,
                    result.url,
                    getattr(result, 'environment', 'UNKNOWN'), # Might vary depending on result object
                    info.get('expected', 0),
                    nodes_seen_str,
                    info.get('ratio', 0.0),
                    info.get('status', 'N/A'),
                    info.get('attempts', 0),
                    getattr(result, 'duration', 0.0), # Assuming result has duration
                    datetime.now().isoformat()
                ))
                
                coverage_id = cursor.lastrowid
                
                # Insertar intents
                attempts_data = []
                for att in attempts:
                    attempts_data.append((
                        coverage_id,
                        att.get('attempt_number'),
                        att.get('node_id'),
                        att.get('detection_method', 'unknown'),
                        att.get('status_code'),
                        att.get('response_time_ms')
                    ))
                
                if attempts_data:
                    cursor.executemany("""
                        INSERT INTO node_attempts (
                            coverage_id, attempt_number, node_id, detection_method, status_code, response_time_ms
                        ) VALUES (?, ?, ?, ?, ?, ?)
                    """, attempts_data)
                
                conn.commit()
                return coverage_id
                
        except Exception as e:
            logger.error(f"Error guardant node coverage: {e}")
            return -1

    def get_node_coverage_history(self, url: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Recupera l'històric de cobertura per una URL."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM node_coverage 
                    WHERE url LIKE ? 
                    ORDER BY id DESC 
                    LIMIT ?
                """, (f"%{url}%", limit))
                
                rows = [dict(row) for row in cursor.fetchall()]
                
                # Per cada fila, obtenir intents (opcional, potser car per llista)
                # De moment retornem només resum
                return rows
        except Exception as e:
            logger.error(f"Error recuperant històric cobertura: {e}")
            return []
