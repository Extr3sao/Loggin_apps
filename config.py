"""
Configuració centralitzada per GICAR Login Tester
Gestiona totes les variables d'entorn, configuracions d'entorns i constants
"""

import os
import sys
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass
from dotenv import load_dotenv

# Carregar variables d'entorn
load_dotenv()

@dataclass
class EnvironmentConfig:
    """Configuració específica per cada entorn"""
    name: str
    url_prefix: str
    timeout_login: int
    timeout_page: int
    retries: int
    retry_backoff_factor: float  # Segons base per a l'espera
    retry_max_backoff: float     # Espera màxima en segons

# Configuracions per entorn
ENVIRONMENTS = {
    "PRE": EnvironmentConfig(
        name="Preproducció",
        url_prefix="",
        timeout_login=20,
        timeout_page=15,
        retries=2,
        retry_backoff_factor=1.0,
        retry_max_backoff=5.0
    ),
    "INT": EnvironmentConfig(
        name="Integració",
        url_prefix="",
        timeout_login=25,
        timeout_page=18,
        retries=3,
        retry_backoff_factor=1.5,
        retry_max_backoff=8.0
    ),
    "PRO": EnvironmentConfig(
        name="Producció",
        url_prefix="",
        timeout_login=30,
        timeout_page=20,
        retries=1,
        retry_backoff_factor=2.0,
        retry_max_backoff=10.0
    ),
    "formacion": EnvironmentConfig(
        name="Formació",
        url_prefix="",
        timeout_login=35,
        timeout_page=25,
        retries=2,
        retry_backoff_factor=1.5,
        retry_max_backoff=8.0
    )
}

# Configuració de nodes per entorn (per validació de cobertura de frontals)
# Aquesta configuració permet que el sistema sàpiga quants i quins nodes esperar de cada clúster.
@dataclass
class NodeConfig:
    """Configuració de nodes per un entorn específic"""
    expected_nodes: int                    # Nombre de nodes que formen el clúster
    node_identifiers: List[str]            # Llista de noms/IDs dels nodes (per validació visual)
    diagnostic_url: str                    # URL interna (ex: webapps.html) que identifica el frontal
    max_attempts: int                      # Límit d'intents per intentar "caçar" tots els nodes
    timeout: int                           # Temps màxim (segons) per tota l'operació de cobertura
    consecutive_same_node_limit: int = 10  # Si respon el mateix node X cops, es considera sticky session

NODE_CONFIG = {
    "PRO": NodeConfig(
        expected_nodes=4,
        node_identifiers=["lp02wax3", "lp02wax4", "lp02wax7", "lp02wax8"],
        diagnostic_url="https://aplicacions.gestioeducativa.gencat.cat/webapps.html",
        max_attempts=20, # En PRO necessitem més intents per la càrrega del LB
        timeout=120,
        consecutive_same_node_limit=10 # Límit més alt per PRO
    ),
    "PRE": NodeConfig(
        expected_nodes=2,
        node_identifiers=["lp02wat3", "lp02wat4"],
        diagnostic_url="https://preproduccio.aplicacions.gestioeducativa.gencat.cat/webapps.html",
        max_attempts=10,
        timeout=60,
        consecutive_same_node_limit=8
    ),
    "INT": NodeConfig(
        expected_nodes=1,
        node_identifiers=["lp02wai0"],
        diagnostic_url="https://integracio.aplicacions.gestioeducativa.intranet.gencat.cat/webapps.html",
        max_attempts=3,
        timeout=30,
        consecutive_same_node_limit=3
    ),
    "formacion": NodeConfig(
        expected_nodes=1,
        node_identifiers=["for-node1"],
        diagnostic_url="https://formacio.aplicacions.gestioeducativa.intranet.gencat.cat/webapps.html",
        max_attempts=3,
        timeout=30,
        consecutive_same_node_limit=3
    )
}

@dataclass
class LoggingConfig:
    """Configuració de logging"""
    level: str
    to_file: bool
    console: bool
    max_size: int
    backup_count: int

@dataclass
class GeminiConfig:
    """Configuració per Gemini AI"""
    api_key: str
    model: str
    max_tokens: int
    temperature: float
    confidence_threshold: float

@dataclass
class SMTPConfig:
    host: str
    port: int
    use_tls: bool
    user: str
    password: str
    sender_email: str
    recipient_list: List[str]

@dataclass
class EmailConfig:
    smtp: SMTPConfig

@dataclass
class NotificationsConfig:
    enabled: bool
    provider: str

class Settings:
    """Configuració central de l'aplicació"""
    
    def __init__(self):
        # Directoris base
        if getattr(sys, 'frozen', False):
             # Si és un executable (PyInstaller), usem el directori de l'executable
             self.base_dir = Path(sys.executable).parent
        else:
             # Si és script, usem el directori del fitxer font
             self.base_dir = Path(__file__).parent
             
        self.logs_dir = self.base_dir / "logs"
        self.reports_dir = self.base_dir / "reports"
        self.screenshots_dir = self.reports_dir / "screenshots"
        self.json_dir = self.reports_dir / "json"
        self.har_dir = self.reports_dir / "har"
        
        # Crear directoris si no existeixen
        for dir_path in [self.logs_dir, self.reports_dir, self.screenshots_dir, self.json_dir, self.har_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

        # Configurar el path de navegadors local de Playwright
        # NOTA: Comentat temporalment per utilitzar la ubicació per defecte de Playwright
        # self.browsers_dir = self.base_dir / "browsers"
        # if self.browsers_dir.exists():
        #      os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(self.browsers_dir.absolute())
        #      # No imprimim aquí per no embrutar la consola de Streamlit, 
        #      # però quedarà configurat per al procés actual.
        
        # Configuració d'entorn
        self.environment = self._get_env_setting("GICAR_ENVIRONMENT", "PRO")
        if self.environment not in ENVIRONMENTS:
            raise ValueError(f"Entorn '{self.environment}' no suportat. Utilitza: {list(ENVIRONMENTS.keys())}")
        
        self.env_config = ENVIRONMENTS[self.environment]
        
        # Credencials de test
        self.test_user = self._get_env_setting("TEST_USER", "test_user")
        self.test_password = self._get_env_setting("TEST_PASSWORD", "test_password")
        
        # Configuració de logging
        self.logging = LoggingConfig(
            level=self._get_env_setting("LOG_LEVEL", "INFO").upper(),
            to_file=self._get_env_setting("LOG_TO_FILE", "true").lower() == "true",
            console=True,
            max_size=int(self._get_env_setting("LOG_MAX_SIZE", "10")),  # MB
            backup_count=int(self._get_env_setting("LOG_BACKUP_COUNT", "5"))
        )
        
        # Configuració Gemini AI (opcional - funciona sense si no s'utilitza la IA)
        self.gemini = GeminiConfig(
            api_key=self._get_env_setting("GEMINI_API_KEY", ""),
            model="models/gemini-2.5-pro",
            max_tokens=1000,
            temperature=0.1,
            confidence_threshold=0.6
        )

        self.notifications = NotificationsConfig(
            enabled=self._get_env_setting("NOTIFICATIONS_ENABLED", "false").lower() == "true",
            provider=self._get_env_setting("NOTIFICATIONS_PROVIDER", "email")
        )
        self.email = EmailConfig(
            smtp=SMTPConfig(
                host=self._get_env_setting("SMTP_HOST", ""),
                port=int(self._get_env_setting("SMTP_PORT", "587")),
                use_tls=self._get_env_setting("SMTP_USE_TLS", "true").lower() == "true",
                user=self._get_env_setting("SMTP_USER", ""),
                password=self._get_env_setting("SMTP_PASSWORD", ""),
                sender_email=self._get_env_setting("SMTP_SENDER_EMAIL", ""),
                recipient_list=[
                    email.strip()
                    for email in self._get_env_setting("SMTP_RECIPIENTS", "").split(",")
                    if email.strip()
                ]
            )
        )

        # Timeouts
        self.login_timeout = self._get_env_setting("LOGIN_TIMEOUT", str(self.env_config.timeout_login))
        self.page_timeout = self._get_env_setting("PAGE_TIMEOUT", str(self.env_config.timeout_page))
        self._login_timeout_overridden = os.getenv("LOGIN_TIMEOUT") is not None
        self._page_timeout_overridden = os.getenv("PAGE_TIMEOUT") is not None
        
        # Configuració Playwright
        self.browser_type = self._get_env_setting("BROWSER_TYPE", "chromium")
        self.headless = self._get_env_setting("HEADLESS", "true").lower() == "true"
        self.viewport_width = self._get_env_setting("VIEWPORT_WIDTH", "1280")
        self.viewport_height = self._get_env_setting("VIEWPORT_HEIGHT", "720")
        self.ignore_https_errors = self._get_env_setting("IGNORE_HTTPS_ERRORS", "true").lower() == "true"
        
        # Configuració de cache
        self.enable_cache = self._get_env_setting("ENABLE_SELECTOR_CACHE", "true").lower() == "true"
        self.selector_cache_file = self.base_dir / "selector_cache.json"
        self.summary_cache_file = self.base_dir / "summary_cache.json"
        
        # Configuració de screenshots
        self.screenshot_format = self._get_env_setting("SCREENSHOT_FORMAT", "jpeg")
        self.screenshot_quality = int(self._get_env_setting("SCREENSHOT_QUALITY", "80"))
        
        # Configuració de reports
        self.report_format = self._get_env_setting("REPORT_FORMAT", "pdf")  # pdf, html, both

        # Control d'estat de la IA
        self.ai_enabled = self._get_env_setting("AI_ENABLED_BY_DEFAULT", "false").lower() == "true"
        self.ai_enable_password = self._get_env_setting("AI_ENABLE_PASSWORD", "Larios26")
        
        # Configuració Auto-Healing amb IA
        self.auto_healing_enabled = self._get_env_setting("AUTO_HEALING_ENABLED", "true").lower() == "true"
        self.auto_healing_max_retries = int(self._get_env_setting("AUTO_HEALING_MAX_RETRIES", "2"))
        self.auto_healing_confidence_threshold = float(self._get_env_setting("AUTO_HEALING_CONFIDENCE_THRESHOLD", "0.7"))
        self.healing_cache_file = self.base_dir / "healing_cache.json"
        
        # BBDD
        self.db_path = self.reports_dir / "gicar_tests.db"
        
        # Opcions d'execució (per UI)
        self.generate_pdf_report = True
        self.detailed_logging = False
        
    def _get_env_setting(self, key: str, default: str) -> str:
        """Obtenir variable d'entorn amb valor per defecte"""
        return os.getenv(key, default)
    
    def _get_required_env_setting(self, key: str) -> str:
        """Obtenir variable d'entorn requerida"""
        value = os.getenv(key)
        if not value:
            raise ValueError(f"Variable d'entorn requerida '{key}' no definida")
        return value
    
    @property
    def environment_display_name(self) -> str:
        """Nom de l'entorn per mostrar a la UI"""
        return self.env_config.name
    
    def _normalize_environment_key(self, env_key: str) -> str:
        """Normalitza claus d'entorn provinents de la UI o variables d'entorn."""
        if not env_key:
            return env_key
        key = env_key.strip()
        alias_map = {
            "FOR": "formacion",
            "FORMACION": "formacion",
            "FORMACIÓN": "formacion"
        }
        alias_key = key.upper()
        if alias_key in alias_map:
            return alias_map[alias_key]
        
        if key in ENVIRONMENTS:
            return key
        
        if alias_key in ENVIRONMENTS:
            return alias_key
        
        lower_key = key.lower()
        if lower_key in ENVIRONMENTS:
            return lower_key
        
        return key
    
    def set_environment(self, env_key: str) -> None:
        """Permet canviar l'entorn en temps d'execució i actualitzar els valors derivats."""
        normalized_key = self._normalize_environment_key(env_key)
        if normalized_key not in ENVIRONMENTS:
            raise ValueError(f"Entorn '{env_key}' no suportat. Utilitza: {list(ENVIRONMENTS.keys())}")
        
        if normalized_key == self.environment:
            return
        
        previous_config = self.env_config
        self.environment = normalized_key
        self.env_config = ENVIRONMENTS[normalized_key]
        
        # Actualitza timeouts només si no hi havia un override explícit
        if not self._login_timeout_overridden or self.login_timeout == str(previous_config.timeout_login):
            self.login_timeout = str(self.env_config.timeout_login)
            self._login_timeout_overridden = os.getenv("LOGIN_TIMEOUT") is not None
        
        if not self._page_timeout_overridden or self.page_timeout == str(previous_config.timeout_page):
            self.page_timeout = str(self.env_config.timeout_page)
            self._page_timeout_overridden = os.getenv("PAGE_TIMEOUT") is not None

    def get_selector_cache_path(self) -> Path:
        """Ruta del fitxer de cache de selectores"""
        return self.selector_cache_file

    def get_summary_cache_path(self) -> Path:
        return self.summary_cache_file
    
    def get_excel_output_path(self, timestamp: str = None) -> Path:
        """Ruta del fitxer Excel de sortida"""
        if timestamp is None:
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self.base_dir / f"results_{timestamp}.xlsx"
    
    def get_report_path(self, timestamp: str = None, format: str = "pdf") -> Path:
        """Ruta del fitxer de report"""
        if timestamp is None:
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self.reports_dir / f"test_report_{timestamp}.{format}"
    
    def get_log_file_path(self) -> Path:
        """Ruta del fitxer de log principal"""
        return self.logs_dir / "app.log"
    
    def get_screenshot_path(self, test_id: str, action: str, timestamp: str) -> Path:
        """Ruta per a captures de pantalla"""
        return self.screenshots_dir / f"{test_id}_{action}_{timestamp}.{self.screenshot_format}"
    
    def get_json_path(self, test_id: str, timestamp: str) -> Path:
        """Ruta per a fitxers JSON detallats"""
        return self.json_dir / f"{test_id}_{timestamp}.json"

    def get_har_path(self, test_id: str, timestamp: str) -> Path:
        """Ruta per a fitxers HAR de diagnòstic."""
        return self.har_dir / f"{test_id}_{timestamp}.har"

    @property
    def retries(self) -> int:
        """Nombre d'intents per defecte per a operacions com la navegació."""
        return self.env_config.retries

    @property
    def retry_backoff_factor(self) -> float:
        """Factor de backoff entre reintents."""
        return self.env_config.retry_backoff_factor

    @property
    def retry_max_backoff(self) -> float:
        """Espera màxima entre reintents."""
        return self.env_config.retry_max_backoff


# Instància global eliminada. Usar settings_manager.get_settings()
# settings = Settings()

# Constants de l'aplicació
APP_NAME = "GICAR Login Tester"
APP_VERSION = "1.0.1"
APP_DESCRIPTION = "Automatització de proves de login GICAR"

# Columnes Excel esperades
EXCEL_COLUMNS = {
    'id': ['id', 'test_id', 'testid', 'id_test'],
    'nom_aplicacio': ['nom aplicació', 'nom_aplicacio', 'aplicacio', 'aplication', 'name'],
    'url': ['url', 'url_login', 'url_login', 'link'],
    'autenticacio': ['autentificacio', 'autenticacio', 'auth', 'autenticació','authentication'],
    'resultat': ['resultat', 'result', 'status']
}

# Valors vàlids per autenticació
VALID_AUTH_TYPES = ['gicar', 'gICAR', 'GICAR']

# Patrons per detecció d'elements
SELECTOR_PATTERNS = {
    'username': [
        'input[type="text"]',
        'input[type="email"]',
        'input[name*="user"]',
        'input[name*="email"]',
        'input[name*="login"]',
        'input[id*="user"]',
        'input[id*="email"]',
        '#username',
        '#user',
        'input[name="user"]',
        '#email',
        '#user',
        'input[placeholder*="user"]',
        'input[placeholder*="email"]',
        'input[placeholder*="usuari"]'
    ],
    'password': [
        'input[type="password"]',
        'input[name*="pass"]',
        'input[id*="pass"]',
        '#password',
        'input[name="password"]',
        'input[placeholder*="pass"]',
        'input[placeholder*="contrasenya"]'
    ],
    'submit': [
        'button[type="submit"]',
        'input[type="submit"]',
        'button:has-text("Login")',
        'button:has-text("Iniciar")',
        'button:has-text("Entrar")',
        'input[value*="Login"]',
        'input[name="login"]',
        'input[value*="Entrar"]',
        '#login-button',
        '#submit-button',
        '.login-button',
        '.submit-button'
    ]
}

# Missatges de logout a buscar
LOGOUT_PATTERNS = [
    'logout',
    'log out', 
    'tancar sessió',
    'cerrar sesión',
    'surt',
    'exir',
    'sortir',
    'sign out',
    'disconnect',
    'desconexión',
    'desconectar',
    'desconnexió',
    'desconexio'
]

# Selectors CSS directes per a botons de logout
LOGOUT_BUTTON_SELECTORS = [
    '#UHM_Btn_Tanca_Sessio',
   '#B1655110709851249207',
   '#tancarsessio1'
]


# Indicadors d'èxit de login
LOGIN_SUCCESS_INDICATORS = [
    'Welcome',
    'Benvingut',
    'Bienvenido',
    'Dashboard',
    'Profile',
    'Perfil',
    'Logout',
    'Log out',
    'Mi perfil',
    'Perfil d\'usuari'
]

# Indicadors d'error de login  
LOGIN_ERROR_INDICATORS = [
    'error',
    'Error',
    'incorrecto',
    'incorrecte',
    'failed',
    'ha fallat'
]

# Dominis permesos per a redireccions per evitar falsos positius de seguretat
ALLOWED_REDIRECT_DOMAINS = [
    "gencat.cat",
    "intranet.gencat.cat",
    "preproduccio.gencat.cat",
    "integracio.gencat.cat",
    "formacio.gencat.cat",
    # Afegir aquí altres dominis de SSO coneguts si cal (ex: google.com, microsoftonline.com)
]
