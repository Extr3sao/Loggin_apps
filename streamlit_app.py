import streamlit as st
import sys
from pathlib import Path

# Add current directory to path to allow imports
sys.path.append(str(Path(__file__).parent))

from services.analytics_service import AnalyticsService
from views.dashboard_view import show_dashboard
# Intentaré importar les altres vistes encara que no estiguin creades, gestionant l'error o creant fitxers buits després
from views.execution_view import show_execution
from views.config_view import show_config
from views.reports_view import show_reports
from logging_config import setup_logging

# Inicialitzar Logging
setup_logging()

# Page Configuration
st.set_page_config(
    page_title="Test accés a les aplicacions",
    page_icon="logo/logo.png",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for styling
st.markdown("""
<style>
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    h1 {
        color: #2E86C1;
    }
    .stButton>button {
        width: 100%;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar Navigation
with st.sidebar:
    # Utilitzem el logo en lloc de l'emoji del candau
    if Path("logo/logo.png").exists():
        st.image("logo/logo.png", use_container_width=True)
    else:
        st.markdown("<h1 style='text-align: center;'>🔐</h1>", unsafe_allow_html=True) 
    st.title("Test accés a les aplicacions")
    
    selected_page = st.radio(
        "Navegació",
        ["Dashboard", "Execució de Proves", "Informes", "Configuració"],
        index=0
    )
    
    st.divider()
    st.info(f"Mode: {selected_page}")

# Initialize Services
BASE_PATH = Path(__file__).parent

# Ensure database is initialized before creating services
try:
    from database_manager import DatabaseManager
    db_path = BASE_PATH / "test_coverage.db"
    db_manager = DatabaseManager(db_path)
    # st.success("✅ Base de dades inicialitzada correctament")
    pass
except Exception as e:
    st.error(f"⚠️ Error inicialitzant base de dades: {e}")
    st.info("L'aplicació continuarà però algunes funcions poden no estar disponibles")

analytics_service = AnalyticsService(BASE_PATH)

# Routing
if selected_page == "Dashboard":
    try:
        show_dashboard(analytics_service)
    except Exception as e:
        st.error(f"⚠️ Error carregant el Dashboard: {e}")
        st.info("Prova a executar algunes proves primer per generar dades.")
        st.exception(e)

elif selected_page == "Execució de Proves":
    try:
        show_execution()
    except Exception as e:
        st.error(f"⚠️ Error carregant Execució de Proves: {e}")
        st.exception(e)

elif selected_page == "Informes":
    try:
        show_reports()
    except Exception as e:
        st.error(f"⚠️ Error carregant Informes: {e}")
        st.exception(e)

elif selected_page == "Configuració":
    try:
        show_config()
    except Exception as e:
        st.error(f"⚠️ Error carregant Configuració: {e}")
        st.exception(e)

# Global Footer
st.divider()
st.markdown(
    """
    <div style='text-align: center; color: #888; font-size: 0.8rem; padding: 20px;'>
        © Gestor d’Entrega de Servei de Sistemes d’Informació. GESINS. Tots els drets reservats.
    </div>
    """, 
    unsafe_allow_html=True
)
