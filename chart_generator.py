"""
Generador de gràfics per als reports de GICAR Login Tester.
"""

from pathlib import Path
from typing import List, Dict, Any
import io
import pandas as pd
from loguru import logger
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

def create_summary_chart(results: List[Dict[str, Any]]) -> io.BytesIO | None:
    """
    Crea un gràfic PNG en memòria amb un resum dels resultats.
    Inclou un gràfic de pastís per a la distribució d'estats i un gràfic de barres
    per al temps mitjà d'execució per aplicació.
    """
    try:
        if not results:
            logger.warning("No hi ha resultats per generar el gràfic.")
            return None

        df = pd.DataFrame(results)

        # --- Dades per al gràfic de pastís ---
        status_counts = df['login_status'].value_counts()
        # Ignorem 'No provat' explícitament
        if 'No provat' in status_counts:
            status_counts = status_counts.drop('No provat')
            
        ok_tests = status_counts.get("OK", 0) + status_counts.get("Correcte", 0)
        nok_tests = status_counts.get("NOK", 0) + status_counts.get("Error", 0)
        skipped_tests = status_counts.get("SKIPPED", 0) + status_counts.get("Omès", 0)

        labels = []
        sizes = []
        colors = []

        if ok_tests > 0:
            labels.append('OK')
            sizes.append(ok_tests)
            colors.append('#4CAF50') # Verd
        if nok_tests > 0:
            labels.append('NOK')
            sizes.append(nok_tests)
            colors.append('#F44336') # Vermell
        if skipped_tests > 0:
            labels.append('Omesos')
            sizes.append(skipped_tests)
            colors.append('#FFC107') # Taronja

        # --- Dades per al gràfic de barres ---
        avg_times = df.groupby('nom_aplicacio')['processing_time'].mean().sort_values(ascending=True)

        # --- Creació del gràfic (OO API) ---
        # Utilitzem Figure directament per no afectar el backend global (pyplot)
        fig = Figure(figsize=(15, 6))
        ax1 = fig.add_subplot(121)
        ax2 = fig.add_subplot(122)
        
        fig.suptitle('Resum Visual de l\'Execució', fontsize=16, weight='bold')

        # Gràfic de pastís
        ax1.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=140,
                wedgeprops={'edgecolor': 'white'})
        ax1.set_title('Distribució de Resultats', fontsize=12)
        ax1.axis('equal')  # Assegura que el pastís sigui un cercle.

        # Gràfic de barres
        # Assegurar que els noms de les aplicacions siguin strings per evitar errors
        app_names = [str(name) for name in avg_times.index]
        y_pos = range(len(app_names))
        ax2.barh(y_pos, avg_times.values, color='skyblue')
        ax2.set_yticks(y_pos)
        ax2.set_yticklabels(app_names)
        ax2.invert_yaxis()  # Les aplicacions amb temps més baix a dalt
        ax2.set_xlabel('Temps mitjà (segons)', fontsize=10)
        ax2.set_title('Temps Mitjà per Aplicació', fontsize=12)
        ax2.tick_params(axis='y', labelsize=8)

        fig.tight_layout(rect=[0, 0, 1, 0.96])
        
        # Guardar el gràfic en un buffer de memòria usant FigureCanvasAgg
        buf = io.BytesIO()
        canvas = FigureCanvasAgg(fig)
        canvas.print_png(buf)
        buf.seek(0)
        
        logger.info("Gràfic de resum generat en memòria correctament.")
        return buf
    except Exception as e:
        logger.error(f"Error generant el gràfic de resum: {e}")
        return None

def create_node_coverage_chart(node_info: Dict[str, Any]) -> io.BytesIO | None:
    """
    Crea un gràfic de pastís per la cobertura de nodes.
    Mostra 'Vistos' vs 'Pendents'.
    """
    try:
        if not node_info:
            return None
        
        expected = node_info.get('expected', 0)
        seen_count = node_info.get('seen', 0)
        
        if expected == 0:
            return None
            
        missing = max(0, expected - seen_count)
        
        sizes = [seen_count, missing]
        labels = [f'Vistos ({seen_count})', f'Pendents ({missing})']
        colors = ['#4CAF50', '#FFC107'] # Verd i Taronja
        
        if seen_count == 0:
            colors = ['#E0E0E0', '#FFC107'] # Gris si no n'hi ha cap
            
        fig = Figure(figsize=(4, 3))
        ax = fig.add_subplot(111)
        
        ax.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90,
               wedgeprops={'edgecolor': 'white'})
        ax.set_title('Cobertura de Nodes', fontsize=10)
        ax.axis('equal')
        
        fig.tight_layout()
        
        buf = io.BytesIO()
        canvas = FigureCanvasAgg(fig)
        canvas.print_png(buf)
        buf.seek(0)
        
        return buf
    except Exception as e:
        logger.error(f"Error generant gràfic cobertura nodes: {e}")
        return None