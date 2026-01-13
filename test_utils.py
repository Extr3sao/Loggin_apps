"""
Tests unitàris per GICAR Login Tester
"""

import pytest
import pandas as pd
from pathlib import Path
import tempfile
import os
import sys

# Afegir directori pare al path per importar mòduls
sys.path.insert(0, str(Path(__file__).parent))

from utils import (
    normalize_column_name, validate_excel_columns, normalize_auth_type, 
    is_gicar_auth_required, generate_timestamp, validate_url,
    clean_html_for_ai, create_test_summary,
    update_excel_with_results, get_domain_from_url, safe_filename,
    cleanup_old_files
)

class TestUtils:
    """Tests per les utilitats generals"""
    
    def test_normalize_column_name(self):
        """Test normalització de noms de columnes"""
        # Test columnes vàlides
        assert normalize_column_name("ID") == "id"
        assert normalize_column_name("nom aplicació") == "nom_aplicacio"
        assert normalize_column_name("autentificacio") == "autenticacio"
        assert normalize_column_name("URL") == "url"
        
        # Test columnes amb variants
        assert normalize_column_name("testid") == "id"
        assert normalize_column_name("aplication") == "nom_aplicacio"
        
        # Test columnes desconegudes
        assert normalize_column_name("columna_desconeguda") == "columna_desconeguda"
    
    def test_validate_excel_columns(self):
        """Test validació de columnes Excel"""
        # Excel vàlid
        df_valid = pd.DataFrame({
            'id': ['TEST_001'],
            'nom aplicació': ['Test App'],
            'url': ['https://example.com/login'],
            'autentificació': ['gicar']
        })
        
        is_valid, warnings = validate_excel_columns(df_valid)
        assert is_valid == True
        
        # Excel invàlid (manca columnes obligatòries)
        df_invalid = pd.DataFrame({
            'nom aplicació': ['Test App'],
            'autentificació': ['gicar']
        })
        
        is_valid, warnings = validate_excel_columns(df_invalid)
        assert is_valid == False
        assert "Columnes obligatòries mancants" in str(warnings)
    
    def test_normalize_auth_type(self):
        """Test normalització de tipus d'autenticació"""
        assert normalize_auth_type("gicar") == "gicar"
        assert normalize_auth_type("GICAR") == "gicar"
        assert normalize_auth_type("Gicar") == "gicar"
        assert normalize_auth_type("local") == "local"
        assert normalize_auth_type("certificat") == "certificat"
        assert normalize_auth_type("none") == "none"
        assert normalize_auth_type("") == "none"
        assert normalize_auth_type(None) == "none"
    
    def test_is_gicar_auth_required(self):
        """Test detecció si es requereix autenticació GICAR"""
        assert is_gicar_auth_required("gicar") == True
        assert is_gicar_auth_required("GICAR") == True
        assert is_gicar_auth_required("local") == False
        assert is_gicar_auth_required("none") == False
        assert is_gicar_auth_required("") == False
    
    def test_generate_timestamp(self):
        """Test generació de timestamp"""
        timestamp = generate_timestamp()
        assert isinstance(timestamp, str)
        assert len(timestamp) == 15  # YYYYMMDD_HHMMSS
        assert timestamp[8] == "_"   # Separador
        assert timestamp.count("_") == 1
    
    def test_validate_url(self):
        """Test validació d'URLs"""
        # URLs vàlides
        assert validate_url("https://example.com") == True
        assert validate_url("http://localhost:8080") == True
        assert validate_url("https://portal.gicar.cat/login") == True
        
        # URLs invàlides
        assert validate_url("not_a_url") == False
        assert validate_url("") == False
        assert validate_url("ftp://example.com") == False # FTP no hauria de ser vàlid
    
    def test_clean_html_for_ai(self):
        """Test neteja d'HTML per IA"""
        html_with_scripts = """
        <html>
        <head><script>alert('malicious');</script></head>
        <body>Hello World</body>
        <style>p { color: red; }</style>
        </html>
        """
        
        cleaned = clean_html_for_ai(html_with_scripts)
        
        assert "<script>" not in cleaned
        assert "<style>" not in cleaned
        assert "Hello World" in cleaned
    
    def test_clean_html_truncation(self):
        """Test truncament d'HTML llarg"""
        long_html = "<html>" + "<p>content</p>" * 1000 + "</html>"
        cleaned = clean_html_for_ai(long_html, max_chars=100)
        
        assert len(cleaned) == 100
        # El missatge de truncament ha estat eliminat, només comprovem la longitud
    
    def test_create_test_summary(self):
        """Test creació de resum de tests"""
        # Crear fitxer Excel temporal
        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
            tmp_path = Path(tmp.name)
            df = pd.DataFrame({
                'id': ['TEST_001', 'TEST_002', 'TEST_003'],
                'nom aplicació': ['App1', 'App2', 'App3'],
                'url': ['https://app1.com', 'https://app2.com', 'https://app3.com'],
                'autenticació': ['gicar', 'local', 'gicar']
            })
            df.to_excel(tmp_path, index=False)

        try:
            summary = create_test_summary(tmp_path)
            
            assert summary['total_tests'] == 3
            assert summary['gicar_tests'] == 2
            assert summary['other_tests'] == 1
            assert 'gicar' in summary['auth_distribution'] and summary['auth_distribution']['gicar'] == 2
            assert 'local' in summary['auth_distribution'] and summary['auth_distribution']['local'] == 1
        finally:
            if tmp_path.exists():
                os.unlink(tmp_path)  # Netejar fitxer temporal

    def test_update_excel_with_no_results(self):
        """Test que l'actualització de l'Excel no falli amb resultats buits."""
        tmp_input_path, tmp_output_path = None, None
        try:
            with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp_input, \
                 tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp_output:
                tmp_input_path = Path(tmp_input.name)
                tmp_output_path = Path(tmp_output.name)

            # Crear un Excel d'entrada
            df_input = pd.DataFrame({'id': ['TEST_001'], 'url': ['http://a.com']})
            df_input.to_excel(tmp_input_path, index=False)

            # Executar la funció amb una llista de resultats buida
            results = []
            success = update_excel_with_results(tmp_input_path, results, tmp_output_path)

            # La funció hauria de retornar True i no llançar cap excepció
            assert success is True
        finally:
            if tmp_input_path and tmp_input_path.exists():
                os.unlink(tmp_input_path)
            if tmp_output_path and tmp_output_path.exists():
                os.unlink(tmp_output_path)

    def test_get_domain_from_url(self):
        """Test extracció de domini"""
        assert get_domain_from_url("https://www.google.com") == "www.google.com"
        assert get_domain_from_url("http://localhost:8080") == "localhost"
        assert get_domain_from_url("invalid_url") is None
        assert get_domain_from_url(None) is None

    def test_safe_filename(self):
        """Test noms de fitxer segurs"""
        assert safe_filename("test.txt") == "test.txt"
        assert safe_filename("test/file.txt") == "test_file.txt"
        assert safe_filename("test:file.txt") == "test_file.txt"
        assert safe_filename("a" * 200) == ("a" * 100) # Truncament

    def test_cleanup_old_files(self):
        """Test neteja de fitxers antics"""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            
            # Fitxer recent
            recent_file = tmp_path / "recent.txt"
            recent_file.touch()
            
            # Fitxer antic (simulat)
            old_file = tmp_path / "old.txt"
            old_file.touch()
            
            # Modificar mtime per fer-lo antic (60 dies enrere)
            import time
            old_time = time.time() - (60 * 24 * 3600)
            os.utime(old_file, (old_time, old_time))
            
            # Executar neteja (max_age_days=30)
            deleted_count = cleanup_old_files(tmp_path, max_age_days=30)
            
            assert deleted_count == 1
            assert recent_file.exists()
            assert not old_file.exists()

class TestConfig:
    """Tests per la configuració"""
    
    def test_settings_import(self):
        """Test importació de configuració"""
        try:
            from settings_manager import settings_manager
            settings = settings_manager.get_settings()
            assert settings is not None
            assert hasattr(settings, 'environment')
            assert hasattr(settings, 'test_user')
            assert hasattr(settings, 'gemini')
        except Exception as e:
            pytest.skip(f"Configuració no disponible: {e}")

class TestExcelOperations:
    """Tests per operacions Excel"""
    
    def test_excel_read_write(self):
        """Test lectura i escriptura d'Excel"""
        tmp_file = None
        try:
            with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as tmp:
                tmp_file = Path(tmp.name)

            # Crear dades i guardar
            df_original = pd.DataFrame({
                'id': ['TEST_001'],
                'nom aplicació': ['Test App'],
                'autentificació': ['gicar']
            })
            df_original.to_excel(tmp_file, index=False)

            # Llegir
            df_read = pd.read_excel(tmp_file)
            assert len(df_read) == 1
            assert df_read.iloc[0]['id'] == 'TEST_001'
        finally:
            if tmp_file and tmp_file.exists():
                os.unlink(tmp_file)

if __name__ == "__main__":
    # Executar tests
    pytest.main([__file__, "-v"])
