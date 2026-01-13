import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from pathlib import Path
from datetime import datetime
import re
import os
from typing import Dict, Any, List, Optional

from settings_manager import settings_manager

class DashboardView(ctk.CTkFrame):
    """
    Vista del Dashboard Interactiu que mostra KPIs i gràfics
    basats en l'històric d'execucions.
    """
    def __init__(self, parent, main_app):
        super().__init__(parent)
        self.main_app = main_app # Referència a l'app principal per callbacks
        
        # Dades
        self.all_results_df = pd.DataFrame()
        
        # Configurar UI
        self.setup_ui()
        
        # Carregar dades inicials
        self.refresh_data()

    def setup_ui(self):
        """Configura la disposició dels elements del dashboard"""
        
        # 1. Barra superior de controls
        controls_frame = ctk.CTkFrame(self, fg_color="transparent")
        controls_frame.pack(fill="x", padx=10, pady=10)
        
        title = ctk.CTkLabel(controls_frame, text="Panell de Control", font=ctk.CTkFont(size=20, weight="bold"))
        title.pack(side="left")
        
        # Botó de neteja d'històric
        cleanup_btn = ctk.CTkButton(controls_frame, text="Netejar Històric", command=self.cleanup_history, width=130, fg_color="#d32f2f")
        cleanup_btn.pack(side="right", padx=(0, 5))
        
        refresh_btn = ctk.CTkButton(controls_frame, text="Refrescar Dades", command=self.refresh_data, width=120)
        refresh_btn.pack(side="right")

        # 2. Panell de KPIs (Targetes)
        self.kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        # Crearem 4 targetes: Total Tests, Èxits Avui, Errors Avui, Temps Mitjà
        self.kpi_labels = {}
        kpi_configs = [
            ("Total Tests Avui", "total_tests"),
            ("Èxits Avui", "success_today"),
            ("Errors Avui", "errors_today"),
            ("Temps Mitjà (s)", "avg_time")
        ]
        
        for title, key in kpi_configs:
            card = ctk.CTkFrame(self.kpi_frame)
            card.pack(side="left", fill="x", expand=True, padx=5)
            
            lbl_title = ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=12))
            lbl_title.pack(pady=(10, 0))
            
            lbl_value = ctk.CTkLabel(card, text="-", font=ctk.CTkFont(size=24, weight="bold"))
            lbl_value.pack(pady=(0, 10))
            
            self.kpi_labels[key] = lbl_value

        # 3. Panell de Gràfics
        charts_frame = ctk.CTkFrame(self, fg_color="transparent")
        charts_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # Gràfic de Sectors (Esquerra)
        self.pie_frame = ctk.CTkFrame(charts_frame)
        self.pie_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        ctk.CTkLabel(self.pie_frame, text="Ràtio Global Èxit/Error", font=ctk.CTkFont(weight="bold")).pack(pady=5)
        
        # Gràfic de Línies (Dreta)
        self.line_frame = ctk.CTkFrame(charts_frame)
        self.line_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))
        ctk.CTkLabel(self.line_frame, text="Evolució Temps de Resposta (Últims 10 dies)", font=ctk.CTkFont(weight="bold")).pack(pady=5)

        # 4. Panell d'Històric (Taula)
        history_frame = ctk.CTkFrame(self)
        history_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        ctk.CTkLabel(history_frame, text="Històric d'Execucions", font=ctk.CTkFont(weight="bold")).pack(pady=5, anchor="w", padx=10)
        
        # Botons d'acció per la taula
        table_actions = ctk.CTkFrame(history_frame, fg_color="transparent")
        table_actions.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkButton(table_actions, text="Obrir PDF", command=lambda: self.open_selected_report('pdf'), width=100).pack(side="left", padx=(0, 5))
        ctk.CTkButton(table_actions, text="Obrir Excel", command=lambda: self.open_selected_report('excel'), width=100).pack(side="left")

        # Treeview
        tree_container = ctk.CTkFrame(history_frame)
        tree_container.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#2b2b2b", foreground="white", fieldbackground="#2b2b2b", borderwidth=0)
        style.map('Treeview', background=[('selected', '#1f538d')])
        style.configure("Treeview.Heading", background="#333333", foreground="white", relief="flat")
        style.map("Treeview.Heading", background=[('active', '#1f538d')])

        self.history_tree = ttk.Treeview(tree_container, columns=("Data", "PDF", "Excel", "Resultat"), show="headings")
        self.history_tree.heading("Data", text="Data d'Execució")
        self.history_tree.heading("PDF", text="Report PDF")
        self.history_tree.heading("Excel", text="Resultats Excel")
        self.history_tree.heading("Resultat", text="Resum (OK/NOK)")
        
        self.history_tree.column("Data", width=150)
        self.history_tree.column("PDF", width=200)
        self.history_tree.column("Excel", width=200)
        self.history_tree.column("Resultat", width=150)
        
        self.history_tree.pack(side="left", fill="both", expand=True)
        
        scrollbar = ttk.Scrollbar(tree_container, orient="vertical", command=self.history_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.history_tree.configure(yscrollcommand=scrollbar.set)
        
        self.history_tree.bind("<Double-1>", lambda event: self.open_selected_report('pdf'))

    def load_data(self):
        """Llegeix tots els fitxers de resultats i consolida les dades"""
        base_dir = settings_manager.get_settings().base_dir
        result_files = list(base_dir.glob("results_*.xlsx"))
        
        all_data = []
        
        for file_path in result_files:
            try:
                # Extreure timestamp del nom del fitxer
                match = re.search(r"(\d{8}_\d{6})", file_path.name)
                timestamp_str = match.group(1) if match else ""
                
                df = pd.read_excel(file_path)
                # Normalitzar columnes
                df.columns = [col.strip().lower() for col in df.columns]
                
                # Afegir timestamp si no existeix
                if timestamp_str:
                     try:
                        dt = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                        df['execution_date'] = dt
                     except:
                        df['execution_date'] = datetime.now()
                
                all_data.append(df)
            except Exception as e:
                print(f"Error carregant {file_path}: {e}")
        
        # Consolidar totes les dades
        if all_data:
            self.all_results_df = pd.concat(all_data, ignore_index=True)
        else:
            self.all_results_df = pd.DataFrame()
    
    def refresh_data(self):
        """Refresca totes les dades del dashboard"""
        self.load_data()
        self.update_kpis()
        self.update_charts()
        self.populate_history_tree()
    
    def update_kpis(self):
        """Actualitza els valors dels KPIs"""
        if self.all_results_df.empty:
            for key in self.kpi_labels:
                self.kpi_labels[key].configure(text="-")
            return
        
        # Obtenir dades d'avui
        today = datetime.now().date()
        if 'execution_date' in self.all_results_df.columns:
            # Assegurar que és datetime
            if not pd.api.types.is_datetime64_any_dtype(self.all_results_df['execution_date']):
                 self.all_results_df['execution_date'] = pd.to_datetime(self.all_results_df['execution_date'])
            
            today_df = self.all_results_df[
                self.all_results_df['execution_date'].dt.date == today
            ]
        else:
            today_df = pd.DataFrame()
        
        # Total de tests (Avui)
        total_tests_today = len(today_df)
        self.kpi_labels['total_tests'].configure(text=str(total_tests_today))
        
        # Èxits avui (les columnes de l'Excel són 'login_status' amb valors variables OK/Correcte)
        if not today_df.empty and 'login_status' in today_df.columns:
            # Normalitzar a minúscules i str
            status_series = today_df['login_status'].astype(str).str.strip().str.lower()
            success_today = len(today_df[status_series.isin(['correcte', 'ok', 'success'])])
            errors_today = len(today_df[status_series.isin(['error', 'nok', 'failed'])])
        else:
            success_today = 0
            errors_today = 0
        
        self.kpi_labels['success_today'].configure(text=str(success_today))
        self.kpi_labels['errors_today'].configure(text=str(errors_today))
        
        # Temps mitjà (la columna és 'processing_time') - GLOBAL o AVUI? L'usuari no ho ha especificat, però sol ser global o d'avui.
        # Mantindrem global per consistència amb el títol "Temps Mitjà", o millor d'avui si tot és d'avui?
        # L'usuari ha dit "Total tests avui", però no ha dit res del temps mitjà. El deixaré global com estava, o millor, d'avui per coherència?
        # Deixem-ho global com estava, ja que no ho ha demanat canviar explícitament.
        if 'processing_time' in self.all_results_df.columns:
            avg_time = self.all_results_df['processing_time'].mean()
            self.kpi_labels['avg_time'].configure(text=f"{avg_time:.2f}")
        else:
            self.kpi_labels['avg_time'].configure(text="-")
    
    def update_charts(self):
        """Actualitza els gràfics del dashboard"""
        # Netejar gràfics anteriors
        for widget in self.pie_frame.winfo_children()[1:]:  # Mantenir títol
            widget.destroy()
        for widget in self.line_frame.winfo_children()[1:]:  # Mantenir títol
            widget.destroy()
        
        if self.all_results_df.empty:
            return
        
        # Gràfic de sectors (Èxit/Error) - utilitzar 'login_status'
        if 'login_status' in self.all_results_df.columns:
            # Filtrar només els tests provats (excloure "No provat")
            df_tested = self.all_results_df[
                self.all_results_df['login_status'].str.strip().str.lower() != 'no provat'
            ].copy()
            
            if not df_tested.empty:
                # Normalitzar valors per evitar duplicats (OK/Correcte, NOK/Error, SKIPPED/Omès)
                def normalize_status(status):
                    status_lower = str(status).strip().lower()
                    if status_lower in ['ok', 'correcte', 'success']:
                        return 'Correcte'
                    elif status_lower in ['nok', 'error', 'failed']:
                        return 'Error'
                    elif status_lower in ['skipped', 'omès', 'omes']:
                        return 'Omès'
                    else:
                        return status.strip()
                
                df_tested['status_normalized'] = df_tested['login_status'].apply(normalize_status)
                status_counts = df_tested['status_normalized'].value_counts()
                
                fig1, ax1 = plt.subplots(figsize=(5, 4), facecolor='black')
                ax1.set_facecolor('black')
                
                # Colors per al gràfic de sectors (ordre: Correcte, Error, Omès)
                color_map = {
                    'Correcte': '#4CAF50',  # Verd
                    'Error': '#F44336',      # Vermell
                    'Omès': '#FFC107'        # Groc
                }
                colors = [color_map.get(status, '#9E9E9E') for status in status_counts.index]
                
                wedges, texts, autotexts = ax1.pie(
                    status_counts.values, 
                    labels=status_counts.index, 
                    autopct='%1.1f%%', 
                    startangle=90,
                    colors=colors
                )
                
                # Text blanc per a les etiquetes
                for text in texts:
                    text.set_color('white')
                    text.set_fontsize(10)
                for autotext in autotexts:
                    autotext.set_color('white')
                    autotext.set_fontsize(9)
                    autotext.set_weight('bold')
                
                ax1.axis('equal')
                
                canvas1 = FigureCanvasTkAgg(fig1, master=self.pie_frame)
                canvas1.draw()
                canvas1.get_tk_widget().pack(fill="both", expand=True)
        
        # Gràfic de barres (Rendiment per Aplicació)
        # Substituim el gràfic de línies temporal per aquest ja que l'usuari l'ha demanat explícitament
        # O millor, dividim l'espai o el posem a sota. Per ara, canviem el de la dreta per "Rendiment per Aplicació"
        if 'nom_aplicacio' in self.all_results_df.columns and 'processing_time' in self.all_results_df.columns:
             # Normalitzar noms
             self.all_results_df['app_name_norm'] = self.all_results_df['nom_aplicacio'].astype(str).str.strip()
             
             # Agrupar per aplicació i calcular mitjana de temps
             app_stats = self.all_results_df.groupby('app_name_norm')['processing_time'].mean().sort_values(ascending=False).head(10) # Top 10 lents o generals
             
             if not app_stats.empty:
                fig2, ax2 = plt.subplots(figsize=(5, 4), facecolor='black')
                ax2.set_facecolor('black')
                
                # Barres horitzontals
                y_pos = range(len(app_stats))
                ax2.barh(y_pos, app_stats.values, align='center', color='#2196F3')
                ax2.set_yticks(y_pos)
                ax2.set_yticklabels(app_stats.index, color='white')
                ax2.invert_yaxis()  # labels read top-to-bottom
                
                ax2.set_xlabel('Temps Mitjà (s)', color='white')
                ax2.set_title('Rendiment per Aplicació (Top 10)', color='white')
                
                ax2.tick_params(axis='x', colors='white')
                ax2.spines['bottom'].set_color('white')
                ax2.spines['top'].set_color('white')
                ax2.spines['left'].set_color('white')
                ax2.spines['right'].set_color('white')
                
                plt.tight_layout()
                
                canvas2 = FigureCanvasTkAgg(fig2, master=self.line_frame)
                canvas2.draw()
                canvas2.get_tk_widget().pack(fill="both", expand=True)
    
    def populate_history_tree(self):
        """Omple la taula d'històric amb les execucions"""
        # Netejar taula
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        
        # Llistar fitxers de resultats
        base_dir = settings_manager.get_settings().base_dir
        result_files = sorted(list(base_dir.glob("results_*.xlsx")), reverse=True)
        
        for file_path in result_files:
            try:
                # Extreure timestamp
                match = re.search(r"(\d{8}_\d{6})", file_path.name)
                if not match:
                    continue
                    
                timestamp_str = match.group(1)
                dt = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                
                # Buscar fitxers associats
                pdf_file = next(settings_manager.get_settings().reports_dir.glob(f"*_{timestamp_str}.pdf"), None)
                excel_file = file_path
                
                # Llegir resum d'OK/NOK - utilitzar 'login_status' amb valors en català
                df = pd.read_excel(file_path)
                # Normalitzar columnes
                df.columns = [col.strip().lower() for col in df.columns]
                
                if 'login_status' in df.columns:
                    ok_count = len(df[df['login_status'].str.strip().str.lower() == 'correcte'])
                    nok_count = len(df[df['login_status'].str.strip().str.lower() == 'error'])
                    result_summary = f"{ok_count} OK / {nok_count} NOK"
                else:
                    result_summary = "N/A"
                
                # Inserir a la taula
                self.history_tree.insert(
                    "", "end",
                    values=(
                        dt.strftime("%Y-%m-%d %H:%M:%S"),
                        pdf_file.name if pdf_file else "N/A",
                        excel_file.name,
                        result_summary
                    ),
                    tags=(timestamp_str,)
                )
            except Exception as e:
                print(f"Error processant {file_path}: {e}")
    
    def open_selected_report(self, file_type='pdf'):
        """Obre el fitxer seleccionat (PDF o Excel)"""
        selected_items = self.history_tree.selection()
        if not selected_items:
            messagebox.showwarning("Avís", "Si us plau, selecciona una execució de l'històric.")
            return
        
        selected_item = selected_items[0]
        timestamp_tag = self.history_tree.item(selected_item, "tags")[0]
        
        filename_pattern = f"*_{timestamp_tag}.{ 'pdf' if file_type == 'pdf' else 'xlsx' }"
        search_dir = settings_manager.get_settings().reports_dir if file_type == 'pdf' else settings_manager.get_settings().base_dir

        try:
            file_to_open = next(search_dir.glob(filename_pattern))
            if file_to_open.exists():
                os.startfile(file_to_open)
            else:
                raise FileNotFoundError
        except (StopIteration, FileNotFoundError):
            messagebox.showerror("Error", f"No s'ha trobat el fitxer {file_type.upper()} per a aquesta execució.")
        except Exception as e:
            messagebox.showerror("Error", f"No s'ha pogut obrir el fitxer: {e}")
    
    def cleanup_history(self):
        """Neteja tot l'històric d'execucions i els seus fitxers associats"""
        # Demanar confirmació
        confirm = messagebox.askyesno(
            "Confirmació",
            "Aquesta acció eliminarà TOTS els fitxers d'històric, incloent:\n"
            "- Fitxers de resultats (Excel)\n"
            "- Reports PDF\n"
            "- Fitxers HAR\n"
            "- Captures de pantalla\n\n"
            "Estàs segur que vols continuar?",
            icon='warning'
        )
        
        if not confirm:
            return
        
        try:
            base_dir = settings_manager.get_settings().base_dir
            reports_dir = settings_manager.get_settings().reports_dir
            
            # Comptar fitxers a eliminar
            files_to_delete = []
            
            # Resultats Excel
            files_to_delete.extend(list(base_dir.glob("results_*.xlsx")))
            
            # Reports PDF
            files_to_delete.extend(list(reports_dir.glob("*.pdf")))
            
            # Fitxers HAR
            files_to_delete.extend(list(base_dir.glob("*.har")))
            
            # Captures de pantalla
            files_to_delete.extend(list(base_dir.glob("screenshot_*.png")))
            
            # Eliminar fitxers
            deleted_count = 0
            for file_path in files_to_delete:
                try:
                    file_path.unlink()
                    deleted_count += 1
                except Exception as e:
                    print(f"Error eliminant {file_path}: {e}")
            
            # Refrescar dashboard
            self.refresh_data()
            
            messagebox.showinfo(
                "Èxit",
                f"S'han eliminat {deleted_count} fitxers de l'històric."
            )
            
        except Exception as e:
            messagebox.showerror("Error", f"Error durant la neteja de l'històric: {e}")
