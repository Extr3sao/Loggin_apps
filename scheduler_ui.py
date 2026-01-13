import customtkinter as ctk
import subprocess
import sys
import os
from pathlib import Path
from tkinter import messagebox
import re
import ctypes

class SchedulerDialog(ctk.CTkToplevel):
    """Diàleg per programar l'execució automàtica de proves"""
    
    def __init__(self, parent, current_excel_path="", current_env="PRO"):
        super().__init__(parent)
        
        self.title("Programar Tasca Automàtica")
        self.geometry("500x550")
        self.resizable(True, True)
        
        self.parent = parent
        self.current_excel_path = current_excel_path
        self.current_env = current_env
        
        # Fer la finestra modal
        self.transient(parent)
        self.grab_set()
        
        self.setup_ui()
        
    def setup_ui(self):
        # Títol
        ctk.CTkLabel(self, text="Programació de Tasques (Windows Task Scheduler)", 
                    font=ctk.CTkFont(size=16, weight="bold")).pack(pady=15)
        
        # Form
        form_frame = ctk.CTkFrame(self)
        form_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        # Excel
        ctk.CTkLabel(form_frame, text="Fitxer Excel:").pack(anchor="w", padx=10, pady=(10, 0))
        self.excel_entry = ctk.CTkEntry(form_frame, width=350)
        self.excel_entry.insert(0, self.current_excel_path)
        self.excel_entry.pack(fill="x", padx=10, pady=(0, 10))
        
        # Entorn
        ctk.CTkLabel(form_frame, text="Entorn:").pack(anchor="w", padx=10)
        self.env_combo = ctk.CTkComboBox(form_frame, values=["PRE", "INT", "PRO", "FOR"])
        self.env_combo.set(self.current_env)
        self.env_combo.pack(fill="x", padx=10, pady=(0, 10))
        
        # Hora
        ctk.CTkLabel(form_frame, text="Hora d'execució (HH:MM):").pack(anchor="w", padx=10)
        self.time_entry = ctk.CTkEntry(form_frame, placeholder_text="08:00")
        self.time_entry.insert(0, "08:00")
        self.time_entry.pack(fill="x", padx=10, pady=(0, 10))
        
        # Freqüència (per ara només diària)
        ctk.CTkLabel(form_frame, text="Freqüència:").pack(anchor="w", padx=10)
        self.freq_combo = ctk.CTkComboBox(form_frame, values=["DAILY", "WEEKLY", "MONTHLY"])
        self.freq_combo.set("DAILY")
        self.freq_combo.pack(fill="x", padx=10, pady=(0, 10))
        
        # Opcions extra
        # Opcions extra
        self.parallel_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(form_frame, text="Execució en Paral·lel (Recomanat)", variable=self.parallel_var).pack(anchor="w", padx=10, pady=(10, 5))
        
        self.headless_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(form_frame, text="Mode Headless (Sense finestres)", variable=self.headless_var).pack(anchor="w", padx=10, pady=(0, 10))
        
        # Botons acció
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=20)
        
        ctk.CTkButton(btn_frame, text="Cancel·lar", fg_color="transparent", border_width=1, 
                     text_color=("gray10", "gray90"), command=self.destroy).pack(side="left", expand=True, padx=5)
                     
        ctk.CTkButton(btn_frame, text="Programar Tasca", command=self.schedule_task).pack(side="left", expand=True, padx=5)
        
        ctk.CTkButton(btn_frame, text="Eliminar Tasca", fg_color="#dc3545", hover_color="#c82333", 
                     command=self.delete_task).pack(side="left", expand=True, padx=5)

    def get_short_path(self, path):
        """Obté la ruta curta (8.3) de Windows per evitar problemes amb accents"""
        if not os.path.exists(path):
            return path
        
        # Buffer per emmagatzemar la ruta curta
        buffer = ctypes.create_unicode_buffer(1024)
        # Crida a l'API de Windows
        ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, 1024)
        return buffer.value

    def schedule_task(self):
        excel_path = self.excel_entry.get()
        env = self.env_combo.get()
        time_str = self.time_entry.get()
        freq = self.freq_combo.get()
        
        task_name = "GICAR_Login_Tester_Auto"
        
        # Validacions
        if not os.path.exists(excel_path):
            messagebox.showerror("Error", "El fitxer Excel no existeix.")
            return
            
        if not re.match(r"^\d{2}:\d{2}$", time_str):
            messagebox.showerror("Error", "Format d'hora invàlid. Utilitza HH:MM (ex: 08:00).")
            return
            
        # --- SOLUCIÓ ROBUSTA PER RUTES AMB ACCENTS ---
        # Utilitzem rutes curtes (8.3) de Windows (e.g. AUTOM~1) que no tenen accents
        try:
            python_exe = self.get_short_path(sys.executable)
            script_path = self.get_short_path(Path(__file__).parent / "main.py")
            excel_path_short = self.get_short_path(excel_path)
            
            # Directori de treball també en format curt
            work_dir = self.get_short_path(Path(__file__).parent)
        except Exception as e:
            messagebox.showerror("Error", f"Error obtenint rutes curtes: {e}")
            return
        
        bat_filename = "gicar_auto_launcher.bat"
        bat_path = Path(__file__).parent / bat_filename
        
        # Construïm la comanda amb rutes curtes absolutes (més segur que relatives en aquest cas)
        cmd_in_bat = f'"{python_exe}" "{script_path}" --mode cli --input "{excel_path_short}" --env {env} --headless {str(self.headless_var.get()).lower()}'
        
        if self.parallel_var.get():
            cmd_in_bat += " --parallel --concurrency 3"
            
        try:
            # Escrivim el batch file
            # Ara que usem rutes curtes (ASCII), l'encoding no hauria de ser problema, però usem mbcs per seguretat
            with open(bat_path, "w", encoding="mbcs") as f:
                f.write("@echo off\n")
                f.write(f'cd /d "{work_dir}"\n') 
                f.write(cmd_in_bat + "\n")
        except Exception as e:
            messagebox.showerror("Error", f"No s'ha pogut crear el fitxer launcher.\n{e}")
            return

        # Comanda schtasks apuntant al .bat
        # /F força la creació (sobreescriu si existeix)
        schtasks_cmd = [
            "schtasks", "/Create", 
            "/SC", freq, 
            "/TN", task_name, 
            "/TR", f'"{bat_path}"', 
            "/ST", time_str, 
            "/F"
        ]
        
        try:
            # Executar schtasks
            # capture_output=True per amagar la consola que s'obre momentàniament
            result = subprocess.run(schtasks_cmd, capture_output=True, text=True, check=True)
            
            messagebox.showinfo("Èxit", f"Tasca programada correctament!\n\nNom: {task_name}\nHora: {time_str}\nFreqüència: {freq}")
            self.destroy()
            
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr if e.stderr else str(e)
            messagebox.showerror("Error", f"No s'ha pogut programar la tasca.\n\nDetalls: {error_msg}\n\nPotser necessites executar l'aplicació com a Administrador.")

    def delete_task(self):
        task_name = "GICAR_Login_Tester_Auto"
        
        if not messagebox.askyesno("Confirmar", f"Segur que vols eliminar la tasca programada '{task_name}'?"):
            return
            
        schtasks_cmd = ["schtasks", "/Delete", "/TN", task_name, "/F"]
        
        try:
            subprocess.run(schtasks_cmd, capture_output=True, text=True, check=True)
            messagebox.showinfo("Èxit", "Tasca eliminada correctament.")
            self.destroy()
        except subprocess.CalledProcessError as e:
            # Si l'error és que no existeix, no passa res greu
            if "The specified task name was not found" in e.stderr:
                messagebox.showinfo("Informació", "La tasca no existia.")
            else:
                messagebox.showerror("Error", f"No s'ha pogut eliminar la tasca.\n{e.stderr}")
