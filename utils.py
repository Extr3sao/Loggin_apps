"""
Utilitats generals per GICAR Login Tester
Conté funcions comunes, helpers i validadors
"""

import json
import ssl
import socket
import importlib.metadata
from urllib.parse import urlparse
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
from loguru import logger

from config import EXCEL_COLUMNS, VALID_AUTH_TYPES
from settings_manager import settings_manager
import subprocess
import sys

def open_file_dialog_subprocess() -> Optional[str]:
    """
    Obre un diàleg de selecció de fitxers en un subprocés separat.
    Això evita conflictes de threads (main thread loop) entre Streamlit i Tkinter.
    """
    try:
        # Determinar què executar:
        # Si estem congelats (exe), sys.executable és el propi exe.
        # Si estem en script, sys.executable és python.exe, cal passar el script.
        args = [sys.executable]
        if not getattr(sys, 'frozen', False):
             # Assumim que el script principal és 'run_app.py' o 'streamlit_app.py' a l'arrel
             # Per seguretat, usem 'run_app.py' que té la lògica implementada
             script_path = Path("run_app.py").resolve()
             if script_path.exists():
                 args.append(str(script_path))
             else:
                 # Fallback si no troba run_app.py (rar)
                 logger.error("No s'ha trobat run_app.py per executar el selector")
                 return None
        
        args.append("--file-selector")
        
        # Executar i capturar output
        # creationflags=0x08000000 (CREATE_NO_WINDOW) evita parpelleig de consola en Windows si es volgués
        process = subprocess.run(
            args, 
            capture_output=True, 
            text=True, 
            check=False
        )
        
        if process.returncode == 0:
            # Capturar només l'última línia no buida (per evitar logs previs si n'hi hagués)
            lines = [line.strip() for line in process.stdout.splitlines() if line.strip()]
            if lines:
                path = lines[-1]
                return path
        else:
            logger.error(f"Error subprocés selector: {process.stderr}")
            
    except Exception as e:
        logger.error(f"Excepció obrint selector subprocés: {e}")
    
    return None

def normalize_column_name(column_name: str) -> str:
    """Normalitza noms de columnes per mapejar-los amb les columnes esperades"""
    if not column_name:
        return ""
    
    # Convertir a minúscules i eliminar espais
    normalized = column_name.strip().lower()
    
    # Comprovar si coincideix amb alguna de les columnes esperades
    for excel_key, possible_names in EXCEL_COLUMNS.items():
        for name in possible_names:
            if normalized == name.lower():
                return excel_key
    
    # Si no troba coincidència, retornar original normalitzat
    return normalized

def validate_excel_columns(df: pd.DataFrame) -> Tuple[bool, List[str]]:
    """Valida que l'Excel tingui les columnes necessàries"""
    required_columns = ['id', 'url']
    optional_columns = ['nom_aplicacio', 'autenticacio', 'resultat']
    
    df_columns = list(df.columns)
    missing_required = []
    warnings = []
    
    # Comprovar columnes obligatòries
    for col in required_columns:
        if col not in df_columns:
            missing_required.append(col)
    
    # Comprovar si hi ha columnes similars (amb noms diferents)
    existing_columns = [normalize_column_name(col) for col in df_columns]
    for col in optional_columns:
        if col not in existing_columns:
            # Buscar columnes amb noms similars
            similar_cols = find_similar_columns(col, df_columns)
            if similar_cols:
                warnings.append(f"Columna similar trobada per '{col}': {similar_cols}")
    
    return len(missing_required) == 0, warnings + [f"Columnes obligatòries mancants: {missing_required}"]

def find_similar_columns(target: str, columns: List[str]) -> List[str]:
    """Troba columnes amb noms similars"""
    similar = []
    for col in columns:
        normalized_col = normalize_column_name(col)
        # Comprovar similitud per paraules clau
        if any(word in normalized_col for word in target.split('_')):
            similar.append(col)
    return similar

def normalize_auth_type(auth_value: str) -> str:
    """Normalitza el tipus d'autenticació"""
    if not auth_value:
        return "none"
    
    normalized = auth_value.strip().lower()
    
    # Mapear variants comunes
    auth_mapping = {
        'gicar': 'gicar',
        'gICAR': 'gicar',
        'GICAR': 'gicar',
        'local': 'local',
        'certificat': 'certificat',
        'certificate': 'certificat',
        'cert': 'certificat',
        'none': 'none',
        'no': 'none',
        'false': 'none',
        '': 'none'
    }
    
    return auth_mapping.get(normalized, normalized)

def is_gicar_auth_required(auth_value: str) -> bool:
    """Comprova si una URL requereix autenticació GICAR"""
    normalized_auth = normalize_auth_type(auth_value)
    return normalized_auth == 'gicar'

def generate_timestamp() -> str:
    """Genera timestamp format YYYYMMDD_HHMMSS"""
    return datetime.now().strftime("%Y%m%d_%H%M%S")

def validate_url(url: str) -> bool:
    """Valida que una URL sigui vàlida"""
    url_pattern = re.compile(
        r'^https?://'  # protocol
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE
    )
    return url_pattern.match(url) is not None

def clean_html_for_ai(html_content: str, max_chars: int = 15000) -> str:
    """Neteja i prepara l'HTML per enviar a l'IA"""
    if not html_content:
        return ""
    
    # Utilitzar BeautifulSoup per una neteja més robusta
    from bs4 import BeautifulSoup, Comment, PageElement, NavigableString
    soup: BeautifulSoup = BeautifulSoup(html_content, 'html.parser')

    # Eliminar atributs dinàmics que canvien en cada càrrega
    for tag in soup.find_all(True):  # type: ignore[assignment]
        for attribute in ["nonce", "data-request-id", "data-session-id", "id", "for", "value"]:
            if attribute in tag.attrs:
                del tag[attribute]
    # Eliminar scripts, styles, i comentaris
    for element in soup(["script", "style", "link", "meta"]):
        element.decompose()
    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()
    
    # Retornar l'HTML netejat com a string, mantenint l'estructura
    html_cleaned = str(soup)
    
    # Limitar mida
    if len(html_cleaned) > max_chars:
        html_cleaned = html_cleaned[:max_chars]
    
    return html_cleaned.strip()

def save_json_data(data: Dict[str, Any], file_path: Path) -> bool:
    """Guarda dades en format JSON"""
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"Error guardant JSON a {file_path}: {e}")
        return False

def load_json_data(file_path: Path) -> Optional[Dict[str, Any]]:
    """Carrega dades des d'un fitxer JSON"""
    try:
        if not file_path.exists():
            return None
        
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error carregant JSON de {file_path}: {e}")
        return None

def get_file_size_mb(file_path: Path) -> float:
    """Obté la mida d'un fitxer en MB"""
    if not file_path.exists():
        return 0.0
    return file_path.stat().st_size / (1024 * 1024)

def format_file_size(size_bytes: int) -> str:
    """Formata la mida d'un fitxer en format llegible"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} TB"

def create_summary_from_df(df: pd.DataFrame) -> Dict[str, Any]:
    """Crea un resum a partir d'un DataFrame"""
    try:
        total_tests = len(df)
        
        # Comptar tests per tipus d'autenticació
        auth_counts = {'gicar': 0, 'xtec': 0, 'valid': 0, 'local': 0, 'certificat': 0, 'none': 0}
        
        # Normalitzar noms de columnes per si de cas
        df.columns = [normalize_column_name(col) for col in df.columns]
        
        if 'autenticacio' in df.columns: # normalize_column_name retorna 'autenticacio' per 'autenticació'
            for auth in df['autenticacio']:
                normalized = normalize_auth_type(str(auth))
                if 'xtec' in normalized: auth_counts['xtec'] = auth_counts.get('xtec', 0) + 1
                elif 'valid' in normalized: auth_counts['valid'] = auth_counts.get('valid', 0) + 1
                auth_counts[normalized] = auth_counts.get(normalized, 0) + 1
        # Fallback si no troba la columna normalitzada però hi ha l'original (per compatibilitat)
        elif 'autenticació' in df.columns:
             for auth in df['autenticació']:
                normalized = normalize_auth_type(str(auth))
                if 'xtec' in normalized: auth_counts['xtec'] = auth_counts.get('xtec', 0) + 1
                elif 'valid' in normalized: auth_counts['valid'] = auth_counts.get('valid', 0) + 1
                auth_counts[normalized] = auth_counts.get(normalized, 0) + 1
        
        gicar_tests = auth_counts.get('gicar', 0)
        
        return {
            'total_tests': total_tests,
            'gicar_tests': gicar_tests,
            'other_tests': total_tests - gicar_tests,
            'auth_distribution': auth_counts,
            'columns': list(df.columns),
            'has_valid_columns': validate_excel_columns(df)[0]
        }
    except Exception as e:
        logger.error(f"Error creant resum del DataFrame: {e}")
        return {'error': str(e)}

def create_test_summary(excel_path: Path) -> Dict[str, Any]:
    """Crea un resum de l'Excel de tests"""
    try:
        df = pd.read_excel(excel_path)
        return create_summary_from_df(df)
    except Exception as e:
        logger.error(f"Error creant resum de {excel_path}: {e}")
        return {'error': str(e)}

def get_screenshot_info(screenshot_path: Path) -> Dict[str, Any]:
    """Obté informació d'una captura de pantalla"""
    if not screenshot_path.exists():
        return {'exists': False}
    
    stat = screenshot_path.stat()
    return {
        'exists': True,
        'size_mb': get_file_size_mb(screenshot_path),
        'size_bytes': stat.st_size,
        'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
        'path': str(screenshot_path)
    }

def safe_filename(filename: str) -> str:
    """Converteix un nom de fitxer a un format segur per al sistema de fitxers"""
    # Eliminar caràcters no vàlids
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Limitar longitud
    safe_name = safe_name[:100]
    return safe_name

def get_environment_display_info() -> Dict[str, Any]:
    """Obté informació sobre l'entorn actual"""
    settings = settings_manager.get_settings()
    return {
        'name': settings.environment_display_name,
        'timeout_login': settings.login_timeout,
        'timeout_page': settings.page_timeout,
        'retries': settings.env_config.retries,
        'browser_type': settings.browser_type,
        'headless': settings.headless
    }

def cleanup_old_files(directory: Path, max_age_days: int = 30) -> int:
    """Neteja fitxers antics d'un directori"""
    if not directory.exists():
        return 0
    
    current_time = datetime.now()
    deleted_count = 0
    
    for file_path in directory.rglob('*'):
        if file_path.is_file():
            file_time = datetime.fromtimestamp(file_path.stat().st_mtime)
            age_days = (current_time - file_time).days
            
            if age_days > max_age_days:
                try:
                    file_path.unlink()
                    deleted_count += 1
                except Exception as e:
                    logger.warning(f"No s'ha pogut eliminar {file_path}: {e}")
    
    return deleted_count

def get_directory_size(directory: Path) -> int:
    """Calcula la mida total d'un directori en bytes"""
    if not directory.exists():
        return 0
    return sum(f.stat().st_size for f in directory.rglob('*') if f.is_file())

def cleanup_specific_files(directory: Path, extensions: List[str] = None, max_age_days: int = 0) -> int:
    """
    Neteja fitxers d'un directori basat en extensions i antiguitat.
    Si max_age_days és 0, elimina tots els fitxers que coincideixin amb l'extensió.
    """
    if not directory.exists():
        return 0
    
    current_time = datetime.now()
    deleted_count = 0
    
    # Normalitzar extensions a minúscules i amb punt
    if extensions:
        exts = [e.lower() if e.startswith('.') else f".{e.lower()}" for e in extensions]
    else:
        exts = []

    for file_path in directory.rglob('*'):
        if file_path.is_file():
            # Filtrar per extensió si n'hi ha
            if exts and file_path.suffix.lower() not in exts:
                continue
                
            # Filtrar per antiguitat si cal
            if max_age_days > 0:
                file_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                age_days = (current_time - file_time).days
                if age_days <= max_age_days:
                    continue
            
            try:
                file_path.unlink()
                deleted_count += 1
            except Exception as e:
                logger.warning(f"No s'ha pogut eliminar {file_path}: {e}")
    
    return deleted_count

def find_latest_results_excel(exclude_current: Optional[Path] = None) -> Optional[Path]:
    """Troba l'últim fitxer Excel de resultats generat, excloent el fitxer actual."""
    settings = settings_manager.get_settings()
    reports_dir = settings.base_dir
    # Busca fitxers que comencin amb "results_" i acabin amb ".xlsx"
    report_files = list(reports_dir.glob("results_*.xlsx"))
    
    if exclude_current:
        report_files = [f for f in report_files if f.resolve() != exclude_current.resolve()]

    if not report_files:
        return None
        
    report_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return report_files[0]

def update_excel_with_results(excel_path: Path, results: List[Any], output_path: Path) -> bool:
    """Actualitza l'Excel original amb els resultats dels tests"""
    try:
        # Convertir resultats a diccionaris
        result_dicts = [result.to_dict() for result in results]

        # Afegir columnes de resultats
        result_columns = {
            'login_status': 'No provat',
            'login_timestamp': '',
            'login_screenshot': '',
            'logout_status': 'N/A',
            'logout_screenshot': '',
            'certificate_status': 'N/A',
            'error_message': '',
            'page_summary': '',
            'auth_detected': 'other',
            'final_url': '',
            'page_title': '',
            'processing_time': 0.0,
            'node_expected': 0,
            'node_seen_count': 0,
            'nodes_seen': '',
            'coverage_ratio': 0.0,
            'coverage_status': 'N/A',
            'attempts': 0
        }
        
        # Crear DataFrame amb resultats
        df_results = pd.DataFrame(result_dicts)
        
        # Llegir Excel original
        df_original = pd.read_excel(excel_path)
        
        # Normalitzar noms de columnes
        df_original.columns = [col.strip().lower() for col in df_original.columns]
        if not df_results.empty:
            df_results.columns = [col.strip().lower() for col in df_results.columns]
        
        # Assegurar que totes les columnes de resultats existeixen a df_original
        for col, default_value in result_columns.items():
            if col not in df_original.columns:
                df_original[col] = default_value

        # Si hi ha resultats, fusionar-los
        if result_dicts:
            # Actualitzar les files de df_original amb els valors de df_results
            for result_row in result_dicts:
                test_id = str(result_row.get('test_id', '')).strip().lower()
                mask = df_original['id'].astype(str).str.strip().str.lower() == test_id
                if mask.any():
                    idx = df_original.index[mask].tolist()[0]
                    for col, value in result_row.items():
                        if col in df_original.columns:
                            val = value
                            # Traduir estats a català per a l'Excel
                            if col == 'login_status':
                                if val == 'OK': val = 'Correcte'
                                elif val == 'NOK': val = 'Error'
                                elif val == 'SKIPPED': val = 'Omès'
                            elif col == 'logout_status':
                                if val == 'OK': val = 'Correcte'
                            
                            df_original.loc[idx, col] = val
        
        df_original.to_excel(output_path, index=False)
        
        logger.info(f"Excel actualitzat guardat: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Error actualitzant Excel: {e}")
        return False

def get_domain_from_url(url: str) -> Optional[str]:
    """Extreu el domini principal (e.g., 'gencat.cat') d'una URL."""
    if not url:
        return None
    try:
        hostname = urlparse(url).hostname
        if not hostname:
            return None
        
        # Retorna el domini complet per a una millor precisió
        return hostname.lower()
    except Exception as e:
        logger.warning(f"No s'ha pogut parsejar la URL '{url}' per obtenir el domini: {e}")
        return None

def get_certificate_details(url: str) -> Optional[Dict[str, Any]]:
    """
    Obté els detalls del certificat SSL d'una URL.
    Retorna un diccionari amb la informació o None si no es pot obtenir.
    """
    try:
        hostname = url.split('//')[1].split('/')[0].split(':')[0]
        port = 443
        if ':' in url.split('//')[1].split('/')[0]:
            port = int(url.split('//')[1].split('/')[0].split(':')[1])

        context = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=5) as sock:
            with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
        
        if not cert:
            return None

        # Formatar dates
        not_before = datetime.strptime(cert['notBefore'], '%b %d %H:%M:%S %Y %Z')
        not_after = datetime.strptime(cert['notAfter'], '%b %d %H:%M:%S %Y %Z')

        return {
            "subject": dict(x[0] for x in cert.get('subject', [])),
            "issuer": dict(x[0] for x in cert.get('issuer', [])),
            "version": cert.get('version'),
            "serial_number": cert.get('serialNumber'),
            "valid_from": not_before.isoformat(),
            "valid_until": not_after.isoformat(),
            "is_expired": datetime.now() > not_after,
        }
    except Exception as e:
        logger.error(f"No s'han pogut obtenir els detalls del certificat per a '{url}': {e}")
        return None

def get_dependency_versions() -> Dict[str, str]:
    """Obté les versions de les dependències clau del projecte."""
    versions = {}
    deps_to_check = [
        "playwright",
        "pandas",
        "reportlab",
        "google-generativeai",
        "loguru"
    ]
    for dep in deps_to_check:
        try:
            versions[dep] = importlib.metadata.version(dep)
        except importlib.metadata.PackageNotFoundError:
            versions[dep] = "No trobat"
    return versions

def apply_filter(df: pd.DataFrame, filter_column: Optional[str], filter_value: Optional[str], exact_match: bool = False) -> pd.DataFrame:
    """Aplica el filtre al DataFrame de tests"""
    if not filter_value:
        return df
        
    keywords = [k.strip().lower() for k in filter_value.split(',') if k.strip()]
    if not keywords:
        return df
        
    df_filtered = df.copy()
    
    if filter_column and filter_column != "Qualsevol":
        col_name = filter_column.lower()
        if col_name in df_filtered.columns:
            if exact_match:
                mask = df_filtered[col_name].astype(str).str.lower().isin(keywords)
            else:
                mask = df_filtered[col_name].astype(str).str.lower().apply(lambda x: any(k in x for k in keywords))
            df_filtered = df_filtered[mask]
    else:
        # Comportament per defecte: filtrar per ID o nom d'aplicació
        if exact_match:
             mask_id = df_filtered['id'].astype(str).str.lower().isin(keywords)
             mask_name = df_filtered['nom aplicació'].astype(str).str.lower().isin(keywords)
        else:
            mask_id = df_filtered['id'].astype(str).str.lower().apply(lambda x: any(k in x for k in keywords))
            mask_name = df_filtered['nom aplicació'].astype(str).str.lower().apply(lambda x: any(k in x for k in keywords))
        
        df_filtered = df_filtered[mask_id | mask_name]
        
    return df_filtered
