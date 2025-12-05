import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, simpledialog


class SettingsFrame(tk.Frame):
    """Settings UI that lets the user configure Gemini/Deepseek via API keys and models."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff")

        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "settings.json"

        # In-memory settings dictionary
        self.settings = self._load_settings()

        # UI state
        self.provider_var = tk.StringVar(value=self.settings.get("selected_provider", "gemini"))
        self.api_key_var = tk.StringVar()

        # Will be created in _create_widgets
        self.models_listbox: tk.Listbox | None = None
        self._current_provider_key = self.provider_var.get()

        self._create_widgets()
        self._refresh_provider_fields()

    # ------------------------------------------------------------------ #
    # Settings load/save helpers
    # ------------------------------------------------------------------ #
    def _default_settings(self):
        """Return default settings structure for both providers."""
        return {
            "selected_provider": "gemini",
            "providers": {
                "gemini": {
                    "api_key": "",
                    "models": ["gemini-3-pro-preview"],
                    "selected_model": "gemini-3-pro-preview",
                },
                "deepseek": {
                    "api_key": "",
                    "models": ["deepseek-chat"],
                    "selected_model": "deepseek-chat",
                },
            },
        }

    def _load_settings(self):
        """Return settings.json content or defaults if the file does not exist yet."""
        default_settings = self._default_settings()

        if not self.settings_path.exists():
            return default_settings

        try:
            with self.settings_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("Settings", "Unable to read settings.json. Using defaults.")
            return default_settings

        # If this is the legacy structure (projectId, geminiModel, serviceAccount, ...)
        if "providers" not in data:
            migrated = self._default_settings()
            gemini_model = data.get("geminiModel", "gemini-3-pro-preview")
            migrated["providers"]["gemini"]["models"] = [gemini_model]
            migrated["providers"]["gemini"]["selected_model"] = gemini_model
            return migrated

        # Merge with defaults to ensure all keys exist
        merged = self._default_settings()
        providers_in = data.get("providers", {})

        for key, cfg in merged["providers"].items():
            incoming = providers_in.get(key, {})
            if isinstance(incoming, dict):
                cfg["api_key"] = incoming.get("api_key", cfg["api_key"])

                models = incoming.get("models")
                if isinstance(models, list) and models:
                    cfg["models"] = [str(m).strip() for m in models if str(m).strip()]

                selected_model = incoming.get("selected_model")
                if isinstance(selected_model, str) and selected_model.strip():
                    cfg["selected_model"] = selected_model.strip()
                    if cfg["selected_model"] not in cfg["models"]:
                        cfg["models"].append(cfg["selected_model"])

        selected_provider = data.get("selected_provider", merged["selected_provider"])
        if selected_provider in merged["providers"]:
            merged["selected_provider"] = selected_provider

        return merged

    def _save_current_provider_state_to_settings(self):
        """Capture the current UI fields into self.settings for the active provider."""
        if self.models_listbox is None:
            return

        provider_key = self._current_provider_key
        if provider_key not in self.settings.get("providers", {}):
            return

        models = list(self.models_listbox.get(0, "end"))
        selected_indices = self.models_listbox.curselection()
        selected_model = ""
        if selected_indices:
            selected_model = models[selected_indices[0]]
        elif models:
            selected_model = models[0]

        provider_cfg = self.settings["providers"][provider_key]
        provider_cfg["api_key"] = self.api_key_var.get().strip()
        provider_cfg["models"] = models
        provider_cfg["selected_model"] = selected_model

    # ------------------------------------------------------------------ #
    # UI building and interaction
    # ------------------------------------------------------------------ #
    def _create_widgets(self):
        """Create and arrange widgets in the settings frame."""
        tk.Label(
            self,
            text="LLM Provider Settings",
            font=("Arial", 14, "bold"),
            bg="#ffffff",
        ).pack(pady=(10, 20))

        # Provider selection
        provider_frame = tk.Frame(self, bg="#ffffff")
        provider_frame.pack(fill="x", padx=20)

        tk.Label(provider_frame, text="Provider", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )

        gemini_radio = tk.Radiobutton(
            provider_frame,
            text="Gemini",
            variable=self.provider_var,
            value="gemini",
            bg="#ffffff",
            anchor="w",
            command=self._on_provider_change,
        )
        gemini_radio.grid(row=0, column=1, sticky="w", padx=(10, 0))

        deepseek_radio = tk.Radiobutton(
            provider_frame,
            text="Deepseek",
            variable=self.provider_var,
            value="deepseek",
            bg="#ffffff",
            anchor="w",
            command=self._on_provider_change,
        )
        deepseek_radio.grid(row=0, column=2, sticky="w", padx=(10, 0))

        # API key input
        api_frame = tk.Frame(self, bg="#ffffff")
        api_frame.pack(fill="x", padx=20, pady=(15, 0))

        tk.Label(api_frame, text="API key", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        api_entry = tk.Entry(api_frame, textvariable=self.api_key_var, show="*")
        api_entry.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        api_frame.columnconfigure(1, weight=1)

        # Models list
        models_frame = tk.Frame(self, bg="#ffffff")
        models_frame.pack(fill="both", expand=True, padx=20, pady=(20, 10))

        tk.Label(models_frame, text="Models", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )

        list_frame = tk.Frame(models_frame, bg="#ffffff")
        list_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(5, 0))

        self.models_listbox = tk.Listbox(list_frame, height=6)
        self.models_listbox.pack(side="left", fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=self.models_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.models_listbox.configure(yscrollcommand=scrollbar.set)

        # Model list buttons
        buttons_frame = tk.Frame(models_frame, bg="#ffffff")
        buttons_frame.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))

        tk.Button(
            buttons_frame,
            text="Add model",
            command=self._add_model,
            bg="#4CAF50",
            fg="white",
        ).pack(side="left")

        tk.Button(
            buttons_frame,
            text="Edit model",
            command=self._edit_model,
            bg="#FFC107",
            fg="black",
        ).pack(side="left", padx=(10, 0))

        tk.Button(
            buttons_frame,
            text="Delete model",
            command=self._delete_model,
            bg="#F44336",
            fg="white",
        ).pack(side="left", padx=(10, 0))

        models_frame.columnconfigure(0, weight=1)

        # Save button
        tk.Button(
            self,
            text="Save Settings",
            command=self.save_settings,
            bg="#2196F3",
            fg="white",
            font=("Arial", 11),
        ).pack(pady=20)

    def _on_provider_change(self):
        """Handle switching between Gemini and Deepseek."""
        # Persist current provider values before switching
        self._save_current_provider_state_to_settings()
        self._current_provider_key = self.provider_var.get()
        self._refresh_provider_fields()

    def _refresh_provider_fields(self):
        """Update API key and models list for the active provider."""
        provider_key = self.provider_var.get()
        providers = self.settings.get("providers", {})
        provider_cfg = providers.get(provider_key, {})

        self.api_key_var.set(provider_cfg.get("api_key", ""))

        if self.models_listbox is None:
            return

        models = provider_cfg.get("models", [])
        self.models_listbox.delete(0, "end")
        for model in models:
            self.models_listbox.insert("end", model)

        selected_model = provider_cfg.get("selected_model")
        if selected_model and selected_model in models:
            index = models.index(selected_model)
            self.models_listbox.selection_clear(0, "end")
            self.models_listbox.selection_set(index)
            self.models_listbox.see(index)

    # ------------------------------------------------------------------ #
    # Model list operations
    # ------------------------------------------------------------------ #
    def _add_model(self):
        """Add a new model name to the current provider."""
        new_model = simpledialog.askstring("Add model", "Enter model name:", parent=self)
        if not new_model:
            return

        new_model = new_model.strip()
        if not new_model:
            return

        if self.models_listbox is None:
            return

        existing = list(self.models_listbox.get(0, "end"))
        if new_model in existing:
            messagebox.showinfo("Models", "This model is already in the list.")
            return

        self.models_listbox.insert("end", new_model)

    def _edit_model(self):
        """Edit the selected model name."""
        if self.models_listbox is None:
            return

        selection = self.models_listbox.curselection()
        if not selection:
            messagebox.showwarning("Models", "Please select a model to edit.")
            return

        index = selection[0]
        current_value = self.models_listbox.get(index)
        new_value = simpledialog.askstring(
            "Edit model",
            "Edit model name:",
            initialvalue=current_value,
            parent=self,
        )
        if not new_value:
            return

        new_value = new_value.strip()
        if not new_value:
            return

        self.models_listbox.delete(index)
        self.models_listbox.insert(index, new_value)
        self.models_listbox.selection_set(index)

    def _delete_model(self):
        """Delete the selected model from the list."""
        if self.models_listbox is None:
            return

        selection = self.models_listbox.curselection()
        if not selection:
            messagebox.showwarning("Models", "Please select a model to delete.")
            return

        index = selection[0]
        self.models_listbox.delete(index)

    # ------------------------------------------------------------------ #
    # Save
    # ------------------------------------------------------------------ #
    def save_settings(self):
        """Persist the current settings to settings.json."""
        # Save currently active provider state
        self._save_current_provider_state_to_settings()

        # Remember which provider user has selected
        provider_key = self.provider_var.get()
        if provider_key in self.settings.get("providers", {}):
            self.settings["selected_provider"] = provider_key

        try:
            with self.settings_path.open("w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
            messagebox.showinfo("Settings", "Settings saved successfully.")
        except OSError as exc:
            messagebox.showerror("Settings", f"Unable to save settings:\n{exc}")
