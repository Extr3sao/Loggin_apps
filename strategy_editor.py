import customtkinter as ctk
from tkinter import messagebox
import yaml
from pathlib import Path
import copy

class StrategyEditorDialog(ctk.CTkToplevel):
    """
    Diàleg per editar visualment les estratègies de test definides a app_definitions.yaml.
    """
    def __init__(self, parent, yaml_path="app_definitions.yaml"):
        super().__init__(parent)
        
        self.title("Editor d'Estratègies de Test")
        self.geometry("900x700")
        self.resizable(True, True)
        
        self.parent = parent
        self.yaml_path = Path(yaml_path)
        self.strategies = []
        self.current_strategy_index = None
        
        # Fer la finestra modal
        self.transient(parent)
        self.grab_set()
        
        self.load_strategies()
        self.setup_ui()
        
    def load_strategies(self):
        if not self.yaml_path.exists():
            self.strategies = []
            return

        try:
            with open(self.yaml_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
                self.strategies = data.get("strategies", []) if data else []
        except Exception as e:
            messagebox.showerror("Error", f"No s'ha pogut carregar el fitxer YAML:\n{e}")
            self.strategies = []

    def save_strategies(self):
        data = {"strategies": self.strategies}
        try:
            with open(self.yaml_path, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, allow_unicode=True, sort_keys=False)
            messagebox.showinfo("Èxit", "Estratègies guardades correctament.")
        except Exception as e:
            messagebox.showerror("Error", f"No s'ha pogut guardar el fitxer YAML:\n{e}")

    def setup_ui(self):
        # Layout principal: Panell esquerre (Llista) i Panell dret (Detalls)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # --- PANELL ESQUERRE (Llista) ---
        left_panel = ctk.CTkFrame(self, width=250, corner_radius=0)
        left_panel.grid(row=0, column=0, sticky="nsew")
        left_panel.grid_rowconfigure(1, weight=1)
        
        ctk.CTkLabel(left_panel, text="Estratègies", font=ctk.CTkFont(size=16, weight="bold")).grid(row=0, column=0, padx=10, pady=10, sticky="w")
        
        self.strategy_list_frame = ctk.CTkScrollableFrame(left_panel, width=230)
        self.strategy_list_frame.grid(row=1, column=0, padx=10, pady=5, sticky="nsew")
        
        # Botons llista
        list_btns_frame = ctk.CTkFrame(left_panel, fg_color="transparent")
        list_btns_frame.grid(row=2, column=0, padx=10, pady=10, sticky="ew")
        
        ctk.CTkButton(list_btns_frame, text="+ Nova", width=80, command=self.add_new_strategy).pack(side="left", padx=5)
        ctk.CTkButton(list_btns_frame, text="Eliminar", width=80, fg_color="#dc3545", hover_color="#c82333", command=self.delete_strategy).pack(side="right", padx=5)

        # --- PANELL DRET (Detalls) ---
        self.right_panel = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        
        # Contingut dinàmic del panell dret
        self.details_frame = ctk.CTkScrollableFrame(self.right_panel)
        self.details_frame.pack(fill="both", expand=True)
        
        # Botons acció global
        action_frame = ctk.CTkFrame(self.right_panel, fg_color="transparent")
        action_frame.pack(fill="x", pady=(10, 0))
        
        ctk.CTkButton(action_frame, text="Guardar Canvis al Fitxer", command=self.save_strategies, fg_color="#28a745", hover_color="#218838").pack(side="right")
        ctk.CTkButton(action_frame, text="Tancar", command=self.destroy, fg_color="transparent", border_width=1, text_color=("gray10", "gray90")).pack(side="right", padx=10)

        self.refresh_strategy_list()

    def refresh_strategy_list(self):
        # Netejar llista
        for widget in self.strategy_list_frame.winfo_children():
            widget.destroy()
            
        for i, strategy in enumerate(self.strategies):
            name = strategy.get("name", "Sense nom")
            btn = ctk.CTkButton(self.strategy_list_frame, text=name, anchor="w", 
                                fg_color="transparent", text_color=("gray10", "gray90"),
                                command=lambda idx=i: self.select_strategy(idx))
            btn.pack(fill="x", pady=2)
            
    def select_strategy(self, index):
        self.current_strategy_index = index
        strategy = self.strategies[index]
        
        # Netejar panell detalls
        for widget in self.details_frame.winfo_children():
            widget.destroy()
            
        # --- Construir formulari detalls ---
        
        # Nom
        ctk.CTkLabel(self.details_frame, text="Nom de l'Estratègia:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(0, 5))
        name_entry = ctk.CTkEntry(self.details_frame)
        name_entry.insert(0, strategy.get("name", ""))
        name_entry.pack(fill="x", pady=(0, 15))
        name_entry.bind("<FocusOut>", lambda e: self.update_strategy_field(index, "name", name_entry.get()))
        
        # Lògica de Match
        ctk.CTkLabel(self.details_frame, text="Lògica de Coincidència:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(0, 5))
        logic_combo = ctk.CTkComboBox(self.details_frame, values=["OR", "AND"])
        logic_combo.set(strategy.get("match_logic", "OR"))
        logic_combo.pack(fill="x", pady=(0, 15))
        logic_combo.configure(command=lambda val: self.update_strategy_field(index, "match_logic", val))
        
        # Condicions
        ctk.CTkLabel(self.details_frame, text="Condicions (Match Conditions):", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", pady=(10, 5))
        
        conditions_frame = ctk.CTkFrame(self.details_frame)
        conditions_frame.pack(fill="x", pady=(0, 10))
        
        for j, cond in enumerate(strategy.get("match_conditions", [])):
            self.render_condition_row(conditions_frame, index, j, cond)
            
        ctk.CTkButton(self.details_frame, text="+ Afegir Condició", width=120, height=24, 
                     command=lambda: self.add_condition(index)).pack(anchor="w", pady=(0, 20))

        # Accions
        ctk.CTkLabel(self.details_frame, text="Accions:", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", pady=(10, 5))
        
        actions_frame = ctk.CTkFrame(self.details_frame)
        actions_frame.pack(fill="x", pady=(0, 10))
        
        for k, action in enumerate(strategy.get("actions", [])):
            self.render_action_row(actions_frame, index, k, action)
            
        ctk.CTkButton(self.details_frame, text="+ Afegir Acció", width=120, height=24,
                     command=lambda: self.add_action(index)).pack(anchor="w", pady=(0, 20))

    def render_condition_row(self, parent, strat_idx, cond_idx, cond_data):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=2)
        
        type_combo = ctk.CTkComboBox(row, values=["url_contains", "content_contains"], width=150)
        type_combo.set(cond_data.get("type", "url_contains"))
        type_combo.pack(side="left", padx=2)
        type_combo.configure(command=lambda val: self.update_condition(strat_idx, cond_idx, "type", val))
        
        val_entry = ctk.CTkEntry(row, placeholder_text="Valor a buscar")
        val_entry.insert(0, cond_data.get("value", ""))
        val_entry.pack(side="left", fill="x", expand=True, padx=2)
        val_entry.bind("<FocusOut>", lambda e: self.update_condition(strat_idx, cond_idx, "value", val_entry.get()))
        
        ctk.CTkButton(row, text="X", width=30, fg_color="#dc3545", 
                     command=lambda: self.delete_condition(strat_idx, cond_idx)).pack(side="right", padx=2)

    def render_action_row(self, parent, strat_idx, action_idx, action_data):
        row = ctk.CTkFrame(parent, fg_color=("gray90", "gray16")) # Lleuger fons per distingir accions
        row.pack(fill="x", pady=4, padx=2)
        
        # Capçalera de l'acció (Tipus i botó eliminar)
        header = ctk.CTkFrame(row, fg_color="transparent")
        header.pack(fill="x", padx=5, pady=2)
        
        type_combo = ctk.CTkComboBox(header, values=["fill", "click", "click_if_visible", "wait_for_selector", "wait_for_navigation", "wait_for_popup", "validate_login", "skip"], width=150)
        type_combo.set(action_data.get("type", "fill"))
        type_combo.pack(side="left")
        type_combo.configure(command=lambda val: self.update_action_type(strat_idx, action_idx, val))
        
        ctk.CTkButton(header, text="X", width=30, height=24, fg_color="#dc3545",
                     command=lambda: self.delete_action(strat_idx, action_idx)).pack(side="right")
        
        # Camps específics segons el tipus
        act_type = action_data.get("type")
        fields_frame = ctk.CTkFrame(row, fg_color="transparent")
        fields_frame.pack(fill="x", padx=5, pady=2)
        
        if act_type in ["fill", "click", "click_if_visible", "wait_for_selector"]:
            ctk.CTkLabel(fields_frame, text="Selector:").pack(side="left", padx=2)
            sel_entry = ctk.CTkEntry(fields_frame, width=200)
            sel_entry.insert(0, action_data.get("selector", ""))
            sel_entry.pack(side="left", fill="x", expand=True, padx=2)
            sel_entry.bind("<FocusOut>", lambda e: self.update_action_field(strat_idx, action_idx, "selector", sel_entry.get()))
            
        if act_type == "fill":
            ctk.CTkLabel(fields_frame, text="Valor:").pack(side="left", padx=2)
            val_entry = ctk.CTkEntry(fields_frame, width=150)
            val_entry.insert(0, action_data.get("value", ""))
            val_entry.pack(side="left", padx=2)
            val_entry.bind("<FocusOut>", lambda e: self.update_action_field(strat_idx, action_idx, "value", val_entry.get()))
            
        if act_type in ["click_if_visible", "wait_for_selector", "wait_for_popup"]:
            ctk.CTkLabel(fields_frame, text="Timeout (ms):").pack(side="left", padx=2)
            to_entry = ctk.CTkEntry(fields_frame, width=60)
            to_entry.insert(0, str(action_data.get("timeout", 2000)))
            to_entry.pack(side="left", padx=2)
            to_entry.bind("<FocusOut>", lambda e: self.update_action_field(strat_idx, action_idx, "timeout", int(to_entry.get()) if to_entry.get().isdigit() else 2000))

        if act_type == "skip":
            ctk.CTkLabel(fields_frame, text="Missatge:").pack(side="left", padx=2)
            msg_entry = ctk.CTkEntry(fields_frame)
            msg_entry.insert(0, action_data.get("message", ""))
            msg_entry.pack(side="left", fill="x", expand=True, padx=2)
            msg_entry.bind("<FocusOut>", lambda e: self.update_action_field(strat_idx, action_idx, "message", msg_entry.get()))

    # --- Mètodes d'actualització de dades ---
    
    def update_strategy_field(self, index, field, value):
        self.strategies[index][field] = value
        if field == "name":
            self.refresh_strategy_list() # Actualitzar llista si canvia el nom

    def update_condition(self, strat_idx, cond_idx, field, value):
        self.strategies[strat_idx]["match_conditions"][cond_idx][field] = value

    def update_action_field(self, strat_idx, action_idx, field, value):
        self.strategies[strat_idx]["actions"][action_idx][field] = value

    def update_action_type(self, strat_idx, action_idx, new_type):
        # Preservar dades comuns si és possible, o reiniciar
        old_action = self.strategies[strat_idx]["actions"][action_idx]
        new_action = {"type": new_type}
        
        if "selector" in old_action: new_action["selector"] = old_action["selector"]
        
        self.strategies[strat_idx]["actions"][action_idx] = new_action
        self.select_strategy(strat_idx) # Refrescar UI

    def add_new_strategy(self):
        new_strat = {
            "name": "Nova Estratègia",
            "match_logic": "OR",
            "match_conditions": [],
            "actions": []
        }
        self.strategies.append(new_strat)
        self.refresh_strategy_list()
        self.select_strategy(len(self.strategies) - 1)

    def delete_strategy(self):
        if self.current_strategy_index is None:
            return
        if not messagebox.askyesno("Confirmar", "Segur que vols eliminar aquesta estratègia?"):
            return
        
        self.strategies.pop(self.current_strategy_index)
        self.current_strategy_index = None
        self.refresh_strategy_list()
        # Netejar panell dret
        for widget in self.details_frame.winfo_children():
            widget.destroy()

    def add_condition(self, index):
        self.strategies[index]["match_conditions"].append({"type": "url_contains", "value": ""})
        self.select_strategy(index)

    def delete_condition(self, strat_idx, cond_idx):
        self.strategies[strat_idx]["match_conditions"].pop(cond_idx)
        self.select_strategy(strat_idx)

    def add_action(self, index):
        self.strategies[index]["actions"].append({"type": "fill", "selector": "", "value": ""})
        self.select_strategy(index)

    def delete_action(self, strat_idx, action_idx):
        self.strategies[strat_idx]["actions"].pop(action_idx)
        self.select_strategy(strat_idx)
