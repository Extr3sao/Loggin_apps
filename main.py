"""
Interfície principal de GICAR Login Tester
Conté la interfície gràfica (GUI) amb tkinter i el punt d'entrada
per a l'execució en línia de comandes (CLI).
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import argparse
import subprocess
from pathlib import Path
import threading
import os
import queue, sys
from typing import cast, Literal, Any
import pandas as pd
from datetime import datetime
import asyncio
from typing import Dict, Any

from loguru import logger
from settings_manager import settings_manager
from config import APP_NAME, APP_VERSION
from utils import (
    create_test_summary, 
    apply_filter,
    create_summary_from_df
)
from playwright_automation import run_login_tests
from logging_config import setup_logging
from credentials_manager import CredentialsManager
from report_generator import generate_final_report

# Importar nous components GUI
from gui.config_panel import ConfigPanel
from gui.execution_panel import ExecutionPanel
from gui.history_panel import HistoryPanel

# Importar Repositoris
from repositories.excel_repository import ExcelRepository
from repositories.sqlite_repository import SQLiteRepository

# Configuració inicial de CustomTkinter
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class ToastNotification(ctk.CTkFrame):
    """Notificació emergent no intrusiva (Toast)"""
    def __init__(self, master, message, kind="info", duration=3000):
        super().__init__(master, corner_radius=10)
        
        colors = {
            "info": "#1f538d",      # Blau
            "success": "#28a745",   # Verd
            "warning": "#ffc107",   # Groc/Taronja
            "error": "#dc3545"      # Vermell
        }
        bg_color = colors.get(kind, "#1f538d")
        text_color = "black" if kind == "warning" else "white"
        
        self.configure(fg_color=bg_color)
        
        self.label = ctk.CTkLabel(self, text=message, text_color=text_color, padx=20, pady=10)
        self.label.pack()
        
        self.place(relx=0.5, rely=0.9, anchor="center")
        self.after(duration, self.destroy)


class LoginTesterGUI:
    """Interfície gràfica principal de l'aplicació amb CustomTkinter"""
    
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry("900x700")
        
        self.current_df = None 
        self.is_running = False
        self.is_closing = False
        
        # Inicialitzar repositoris
        self.excel_repo = ExcelRepository()
        self.db_repo = SQLiteRepository(settings_manager.get_settings().db_path)
        
        # Queue per comunicar entre threads
        self.message_queue: queue.Queue[Any] = queue.Queue()
        
        # Configurar interfície
        self.setup_ui()
        
        # Configurar tancament
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Configurar revisió de la queue
        self.root.after(100, self.check_message_queue)

        # Carregar fitxer per defecte si existeix
        default_file = Path("input.xlsx")
        if default_file.exists():
            self.config_panel.set_excel_path(default_file)

    def on_closing(self):
        """Gestiona el tancament de l'aplicació"""
        self.is_closing = True
        
        # Netejar recursos
        if hasattr(self, 'config_panel'):
            self.config_panel.cleanup()
            
        # Aturar threads si cal (opcional, ja són daemon)
        
        # Destruir finestra
        self.root.destroy()
        self.root.quit()
    
    def setup_ui(self):
        """Configura la interfície d'usuari amb CustomTkinter"""
        
        # Frame principal
        main_frame = ctk.CTkFrame(self.root)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Tabview (Pestanyes)
        self.tabview = ctk.CTkTabview(main_frame)
        self.tabview.pack(fill="both", expand=True)
        
        self.execution_tab = self.tabview.add("Execució")
        self.history_tab = self.tabview.add("Històric")
        
        # --- PESTANYA EXECUCIÓ ---
        
        # Títol
        title_label = ctk.CTkLabel(self.execution_tab, text=APP_NAME, 
                               font=ctk.CTkFont(size=20, weight="bold"))
        title_label.pack(pady=(10, 20))
        
        # Panell de Configuració
        self.config_panel = ConfigPanel(self.execution_tab, callbacks={
            'on_excel_selected': self.on_excel_selected,
            'on_env_change': self.on_env_change,
            'on_filter_change': self.on_filter_change
        })
        
        # Panell d'Execució
        self.execution_panel = ExecutionPanel(self.execution_tab, callbacks={
            'on_start': self.start_tests,
            'on_show_logs': self.show_logs,
            'on_clear_logs': self.clear_logs,
            'on_open_reports': self.open_reports_folder,
            'on_open_config': self.open_config_window
        })
        
        # --- PESTANYA HISTÒRIC ---
        self.history_panel = HistoryPanel(self.history_tab, self)

    # --- Callbacks de ConfigPanel ---

    def on_excel_selected(self, file_path: Path):
        """Es crida quan se selecciona un nou fitxer Excel"""
        try:
            # Actualitzar repositori
            self.excel_repo.file_path = file_path
            
            # Carregar tests usant el repositori (encara que per la GUI necessitem el DF per filtrar)
            # Per mantenir compatibilitat amb la lògica de filtrat existent basada en DF,
            # seguirem usant pandas aquí, però en el futur podríem moure el filtrat al repositori.
            self.current_df = pd.read_excel(file_path)
            self.current_df.columns = [col.strip().lower() for col in self.current_df.columns]
            
            summary = create_test_summary(file_path)
            if 'error' in summary:
                self.config_panel.set_excel_info(f"❌ Error llegint fitxer: {summary['error']}", "red")
                self.execution_panel.update_stats({})
            else:
                self.config_panel.set_excel_info(f"✅ {summary['total_tests']} tests detectats ({summary['gicar_tests']} GICAR)", "green")
                self.execution_panel.update_stats(summary)
            
            # Aplicar filtre inicial (per si n'hi ha algun posat)
            self.on_filter_change(
                self.config_panel.filter_column_var.get(),
                self.config_panel.filter_var.get(),
                self.config_panel.exact_match_var.get()
            )
            
        except Exception as e:
            messagebox.showerror("Error", f"No s'ha pogut llegir el fitxer Excel: {e}")
            self.current_df = None
            self.config_panel.set_excel_info(f"❌ Error: {e}", "red")
            self.execution_panel.update_treeview(None)

    def on_env_change(self, env_name):
        """Es crida quan canvia l'entorn"""
        pass

    def on_filter_change(self, col, val, exact):
        """Es crida quan canvien els filtres"""
        if self.current_df is None:
            return

        val = val.strip()
        
        if not val:
            filtered_df = self.current_df
            if self.config_panel.excel_path.get():
                summary = create_test_summary(Path(self.config_panel.excel_path.get()))
                if 'error' not in summary:
                    self.config_panel.set_excel_info(f"✅ {summary['total_tests']} tests detectats ({summary['gicar_tests']} GICAR)", "green")
        else:
            try:
                filtered_df = apply_filter(self.current_df, col, val, exact)
                count = len(filtered_df)
                self.config_panel.set_excel_info(f"🔍 Filtre aplicat: {count} tests seleccionats de {len(self.current_df)} totals", "blue")
                
                new_summary = create_summary_from_df(filtered_df)
                self.execution_panel.update_stats(new_summary)
                
            except Exception as e:
                self.config_panel.set_excel_info(f"⚠️ Error filtrant: {str(e)}", "orange")
                filtered_df = self.current_df

        self.execution_panel.update_treeview(filtered_df)

    # --- Accions d'Execució ---

    def start_tests(self):
        """Inicia l'execució de les proves"""
        try:
            if self.is_running:
                messagebox.showwarning("En execució", "Les proves ja estan en execució")
                return
            
            excel_path_str = self.config_panel.excel_path.get()
            if not excel_path_str:
                 messagebox.showwarning("Avís", "Selecciona primer un fitxer Excel.")
                 return

            excel_file = Path(excel_path_str)
            if not excel_file.exists():
                messagebox.showerror("Error", "Selecciona un fitxer Excel vàlid")
                return
            
            # Configurar settings
            try:
                env_value = cast(Literal["PRE", "INT", "PRO", "formacion"], self.config_panel.environment.get())
                settings_manager.set_environment(env_value)
            except ValueError as exc:
                messagebox.showerror("Entorn invàlid", str(exc))
                return
                
            settings = settings_manager.get_settings()
            settings.logging.level = self.config_panel.log_level.get()
            
            # Carregar credencials
            logger.info(f"Carregant credencials per entorn: {settings.environment}")
            creds = CredentialsManager().load_credentials(settings.environment)
            settings.test_user, settings.test_password = creds
            
            if not settings.test_user or not settings.test_password:
                response = messagebox.askyesno("Credencials no trobades", 
                    f"No s'han trobat credencials per a l'entorn {settings.environment}.\nVols continuar igualment? (Els tests de login fallaran)")
                if not response:
                    return

            settings.headless = self.config_panel.headless_mode.get()
            
            # Re-configurar logging
            setup_logging(self.log_queue_sink)
            
            self.is_running = True
            self.execution_panel.set_running_state(True)
            self.execution_panel.set_status("Iniciant execució...")
            
            # Capturar valors del filtre
            filter_col = self.config_panel.filter_column_var.get()
            filter_val = self.config_panel.filter_var.get()
            exact_match = self.config_panel.exact_match_var.get()
            
            # Capturar configuració de paral·lelisme
            concurrency = self.config_panel.max_browsers.get() if self.config_panel.parallel_execution.get() else 1
            
            # Capturar configuració de reports
            gen_pdf = self.config_panel.generate_pdf.get()
            gen_excel = self.config_panel.generate_excel.get()
            gen_db = self.config_panel.generate_db.get()
            
            # Capturar mode cobertura
            node_coverage = self.config_panel.node_coverage_mode.get()

            logger.info(f"DEBUG: Configuració Reports -> PDF: {gen_pdf}, Excel: {gen_excel}, DB: {gen_db}, Cobertura: {node_coverage}")

            # Netejar logs en temps real abans de començar
            self.execution_panel.clear_logs_text()

            # Executar en fil separat
            test_thread = threading.Thread(target=self.run_tests_thread, args=(excel_file, filter_col, filter_val, exact_match, concurrency, gen_pdf, gen_excel, gen_db, node_coverage))
            test_thread.daemon = True
            test_thread.start()

        except Exception as e:
            logger.error(f"Error inesperat a start_tests: {e}")
            messagebox.showerror("Error inesperat", f"Hi ha hagut un error iniciant les proves: {e}")
            self.is_running = False
            self.execution_panel.set_running_state(False)

    def run_tests_thread(self, excel_file: Path, filter_column: str, filter_value: str, exact_match: bool, concurrency: int = 1,
                         gen_pdf: bool = True, gen_excel: bool = True, gen_db: bool = True, node_coverage_mode: bool = False):
        """Executa les proves en un fil separat"""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        start_time = datetime.now()

        try:
            setup_logging(self.log_queue_sink)
            self.message_queue.put(('status', 'Iniciant proves de login...'))
            
            # Filtrar repositoris actius segons configuració
            active_repos = []
            if gen_excel:
                active_repos.append(self.excel_repo)
            else:
                logger.info("Report Excel desactivat.")
                
            if gen_db:
                active_repos.append(self.db_repo)
            else:
                logger.info("Report DB desactivat.")
            
            logger.info(f"DEBUG: Repositoris actius: {[type(r).__name__ for r in active_repos]}")

            # Passar repositoris a run_login_tests
            results, metadata = loop.run_until_complete(
                run_login_tests(
                    excel_path=excel_file, 
                    message_queue=self.message_queue, 
                    progress_callback=self.update_progress,
                    filter_column=filter_column,
                    filter_value=filter_value,
                    exact_match=exact_match,
                    concurrency_limit=concurrency,
                    repositories=active_repos, # Passar repositoris filtrats
                    node_coverage_mode=node_coverage_mode
                )
            )
            
            end_time = datetime.now()

            run_metadata = {
                'start_time': start_time.strftime("%Y-%m-%d %H:%M:%S"),
                'end_time': end_time.strftime("%Y-%m-%d %H:%M:%S"),
                'executor_user': os.getlogin(),
                'app_version': APP_VERSION,
                'build_id': os.getenv("BUILD_ID", "N/A")
            }
            if isinstance(metadata, dict):
                run_metadata.update(metadata)

            self.message_queue.put(('status', 'Generant report final...'))
            generate_final_report(results, run_metadata, generate_pdf=gen_pdf)
            
            self.message_queue.put(('status', f'Tests completats! {len(results)} resultats generats.'))
            self.message_queue.put(('complete', results))
            
        except Exception as e:
            self.message_queue.put(('error', f"Error executant tests: {e}"))
            self.message_queue.put(('complete', []))
    
        finally:
            loop.close()

    def update_progress(self, value: float, status: str = ""):
        """Actualitza la barra de progrés"""
        self.message_queue.put(('progress', value, status))

    def log_queue_sink(self, message):
        """Sink per a Loguru que envia missatges a la queue"""
        record = message.record
        level = record["level"].name
        msg = record["message"]
        time = record["time"].strftime("%H:%M:%S")
        formatted_msg = f"[{time}] {msg}\n"
        self.message_queue.put(('log', level, formatted_msg))

    def check_message_queue(self):
        """Revisa la queue de missatges"""
        if getattr(self, 'is_closing', False):
            return

        try:
            while self.message_queue.qsize() > 0:
                msg_type: str
                data: list[Any]
                msg_type, *data = self.message_queue.get_nowait()
                
                if msg_type == 'status':
                    self.execution_panel.set_status(data[0])
                elif msg_type == 'progress':
                    progress_value = data[0] / 100.0 if data[0] > 1.0 else data[0]
                    self.execution_panel.update_progress(progress_value, data[1] if len(data) > 1 else "")
                elif msg_type == 'error':
                    error_message = data[0] if data else "Error desconegut."
                    self.execution_panel.set_status(error_message)
                    messagebox.showerror("Error durant les proves", error_message, parent=self.root)
                elif msg_type == 'complete':
                    self.is_running = False
                    self.execution_panel.set_running_state(False)
                    self.execution_panel.set_status("Completat!")
                    
                    self.history_panel.refresh_data()
                    self.reload_results()
                    self.show_completion_summary(data[0])
                    
                elif msg_type == 'log':
                    self.execution_panel.append_log(data[0], data[1])
                elif msg_type == 'screenshot':
                    self.execution_panel.update_screenshot_preview(data[0])
        
        except queue.Empty:
            pass
        
        self.root.after(100, self.check_message_queue)

    def reload_results(self):
        """Recarrega els resultats al Treeview"""
        try:
            reports_dir = settings_manager.get_settings().reports_dir
            excel_files = list(reports_dir.glob("test_results_*.xlsx"))
            if excel_files:
                latest_excel = max(excel_files, key=lambda p: p.stat().st_mtime)
                logger.info(f"Recarregant Treeview amb resultats de: {latest_excel}")
                
                self.current_df = pd.read_excel(latest_excel)
                self.current_df.columns = [col.strip().lower() for col in self.current_df.columns]
                
                # Re-aplicar filtres
                self.on_filter_change(
                    self.config_panel.filter_column_var.get(),
                    self.config_panel.filter_var.get(),
                    self.config_panel.exact_match_var.get()
                )
        except Exception as e:
            logger.warning(f"No s'ha pogut actualitzar el Treeview amb els resultats: {e}")

    def show_completion_summary(self, results):
        """Mostra el resum final"""
        # Mostrar notificació de finalització (només toast, sense messagebox modal)
        self.show_toast(f"Execució finalitzada: {len(results)} tests", "success")
        
        logger.info(f"Execució de tests finalitzada. Total: {len(results)} tests")

    def show_toast(self, message, kind="info"):
        """Mostra una notificació toast"""
        ToastNotification(self.root, message, kind)

    # --- Altres Accions ---

    def show_logs(self):
        """Mostra la finestra de logs completa"""
        log_window = ctk.CTkToplevel(self.root)
        log_window.title("Logs de l'aplicació")
        log_window.geometry("700x500")
        
        log_text = ctk.CTkTextbox(log_window)
        log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        try:
            log_file = settings_manager.get_settings().get_log_file_path()
            if log_file.exists():
                with open(log_file, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                log_text.insert(1.0, log_content)
        except Exception as e:
            log_text.insert(1.0, f"Error carregant logs: {e}")

    def clear_logs(self):
        """Neteja els fitxers de log"""
        try:
            logger.remove()
            logs_dir = settings_manager.get_settings().logs_dir
            for log_file in logs_dir.glob("*.log"):
                try:
                    os.remove(log_file)
                except PermissionError:
                    pass
            setup_logging(self.log_queue_sink)
            self.show_toast("Logs netejats correctament", "success")
        except Exception as e:
            messagebox.showerror("Error", f"No s'han pogut netejar els logs: {e}")

    def open_reports_folder(self):
        """Obre la carpeta de reports"""
        reports_dir = settings_manager.get_settings().reports_dir
        if not reports_dir.exists():
            reports_dir.mkdir(parents=True)
        os.startfile(reports_dir)

    def open_config_window(self):
        """Obre finestra de configuració avançada"""
        from gui.advanced_config import AdvancedConfigDialog
        
        # Passar les variables de control de reports per sincronitzar-les
        report_vars = {
            'pdf': self.config_panel.generate_pdf,
            'excel': self.config_panel.generate_excel,
            'db': self.config_panel.generate_db
        }
        
        AdvancedConfigDialog(self.root, report_vars)


def main():
    # Suport per a arguments de línia de comandes (CLI)
    parser = argparse.ArgumentParser(description="GICAR Login Tester")
    parser.add_argument("--input", "-i", help="Ruta al fitxer Excel d'entrada")
    parser.add_argument("--env", "-e", choices=["PRE", "INT", "PRO", "FOR"], help="Entorn d'execució")
    parser.add_argument("--headless", action="store_true", help="Executar en mode headless (sense navegador visible)")
    parser.add_argument("--log-level", choices=["INFO", "DEBUG"], help="Nivell de detall del log")
    parser.add_argument("--parallel", action="store_true", help="Activar execució paral·lela")
    parser.add_argument("--concurrency", type=int, default=3, help="Nombre màxim de navegadors simultanis (per defecte: 3)")
    parser.add_argument("--coverage", action="store_true", help="Activar mode cobertura de nodes")
    
    args = parser.parse_args()
    
    # Si es passen arguments, executar en mode CLI
    if args.input:
        print(f"Iniciant mode CLI amb fitxer: {args.input}")
        
        # Configurar entorn
        if args.env:
            settings_manager.set_environment(args.env)
            
        settings = settings_manager.get_settings()
        
        if args.log_level:
            settings.logging.level = args.log_level
        settings.headless = args.headless
        
        # Carregar credencials
        creds = CredentialsManager().load_credentials(settings.environment)
        settings.test_user, settings.test_password = creds
        
        # Configurar logging
        setup_logging()
        
        # Inicialitzar repositoris
        excel_repo = ExcelRepository(Path(args.input))
        db_repo = SQLiteRepository(settings.db_path)
        
        # Executar tests
        asyncio.run(run_login_tests(
            excel_path=Path(args.input),
            concurrency_limit=args.concurrency if args.parallel else 1,
            repositories=[excel_repo, db_repo], # Passar repositoris
            node_coverage_mode=args.coverage
        ))
        
    else:
        # Mode GUI
        root = ctk.CTk()
        app = LoginTesterGUI(root)
        root.mainloop()

if __name__ == "__main__":
    main()
