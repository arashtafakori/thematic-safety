import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from services.ollama_service import OllamaService


class SettingsFrame(tk.Frame):
    """Settings UI that lets the user configure Deepseek and Ollama."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff")

        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "configuration" / "settings.json"

        # In-memory settings dictionary
        self.settings = self._load_settings()

        # Per-provider widgets, e.g. {"deepseek": {"api_key_var":..., "listbox":...}}
        self.provider_widgets = {}

        self.notebook: ttk.Notebook | None = None

        self._create_widgets()
        self._populate_all_tabs_from_settings()

    # ------------------------------------------------------------------ #
    # Settings load/save helpers
    # ------------------------------------------------------------------ #
    def _default_settings(self):
        """Return default settings structure for all providers."""
        return {
            "selected_provider": "deepseek",
            "providers": {
                "deepseek": {
                    "api_key": "",
                    "models": ["deepseek-chat"],
                    "selected_model": "deepseek-chat",
                },
                "ollama": {
                    "host": "http://localhost:11434",
                    "models": [],
                    "selected_model": "",
                },
                "gemini": {
                    "api_key": "",
                    "models": [
                        "gemini-1.5-flash", 
                        "gemini-1.5-pro", 
                        "gemini-2.0-flash-exp",
                        "gemini-3-flash",
                        "gemini-3-pro"
                    ],
                    "selected_model": "gemini-1.5-flash",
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

        # Merge with defaults to ensure all keys exist
        merged = self._default_settings()
        providers_in = data.get("providers", {})

        for key, cfg in merged["providers"].items():
            incoming = providers_in.get(key, {})
            if isinstance(incoming, dict):
                # Common fields
                if "api_key" in cfg:
                    cfg["api_key"] = incoming.get("api_key", cfg.get("api_key", ""))

                if "host" in cfg:
                    cfg["host"] = incoming.get("host", cfg.get("host", ""))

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
        ).pack(pady=(10, 5))

        # Create the tab container
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # Create a tab for Deepseek
        deepseek_tab = tk.Frame(self.notebook, bg="#ffffff", padx=15, pady=15)
        self.notebook.add(deepseek_tab, text="Deepseek", sticky="nsew")
        self._create_deepseek_widgets(deepseek_tab)

        # Create a tab for Ollama
        ollama_tab = tk.Frame(self.notebook, bg="#ffffff", padx=15, pady=15)
        self.notebook.add(ollama_tab, text="Ollama", sticky="nsew")
        self._create_ollama_widgets(ollama_tab)

        # Create a tab for Gemini
        gemini_tab = tk.Frame(self.notebook, bg="#ffffff", padx=15, pady=15)
        self.notebook.add(gemini_tab, text="Gemini", sticky="nsew")
        self._create_gemini_widgets(gemini_tab)

        # Set initial tab
        self.notebook.select(0)

        # Save button is outside the tabs
        tk.Button(
            self,
            text="Save Settings",
            command=self.save_settings,
            bg="#2196F3",
            fg="white",
            font=("Arial", 11),
        ).pack(pady=(0, 20))

    def _create_deepseek_widgets(self, parent: tk.Frame):
        """Create configuration widgets for Deepseek provider."""
        provider_key = "deepseek"
        widgets: dict[str, object] = {}

        # API key
        api_frame = tk.Frame(parent, bg="#ffffff")
        api_frame.pack(fill="x")

        tk.Label(api_frame, text="API key", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        api_key_var = tk.StringVar()
        api_entry = tk.Entry(api_frame, textvariable=api_key_var, show="*")
        api_entry.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        api_frame.columnconfigure(1, weight=1)

        widgets["api_key_var"] = api_key_var

        # Models list
        models_frame = tk.Frame(parent, bg="#ffffff")
        models_frame.pack(fill="both", expand=True, pady=(20, 10))

        tk.Label(models_frame, text="Models", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )

        list_frame = tk.Frame(models_frame, bg="#ffffff")
        list_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(5, 0))

        listbox = tk.Listbox(list_frame, height=6)
        listbox.pack(side="left", fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=listbox.yview)
        scrollbar.pack(side="right", fill="y")
        listbox.configure(yscrollcommand=scrollbar.set)

        # Model list buttons - Only for Deepseek
        if provider_key == "deepseek":
            buttons_frame = tk.Frame(models_frame, bg="#ffffff")
            buttons_frame.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))

            tk.Button(
                buttons_frame,
                text="Add model",
                command=lambda: self._add_model(provider_key),
                bg="#4CAF50",
                fg="white",
            ).pack(side="left")

            tk.Button(
                buttons_frame,
                text="Edit model",
                command=lambda: self._edit_model(provider_key),
                bg="#FFC107",
                fg="black",
            ).pack(side="left", padx=(10, 0))

            tk.Button(
                buttons_frame,
                text="Delete model",
                command=lambda: self._delete_model(provider_key),
                bg="#F44336",
                fg="white",
            ).pack(side="left", padx=(10, 0))

        models_frame.columnconfigure(0, weight=1)
        models_frame.rowconfigure(1, weight=1)

        # Store widgets for later access
        widgets["listbox"] = listbox
        self.provider_widgets[provider_key] = widgets

    def _create_ollama_widgets(self, parent: tk.Frame):
        """Create configuration widgets for Ollama provider."""
        provider_key = "ollama"
        widgets: dict[str, object] = {}

        # Host URL
        host_frame = tk.Frame(parent, bg="#ffffff")
        host_frame.pack(fill="x")

        tk.Label(host_frame, text="Host URL", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        host_var = tk.StringVar(value="http://localhost:11434")
        host_entry = tk.Entry(host_frame, textvariable=host_var)
        host_entry.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        host_frame.columnconfigure(1, weight=1)

        widgets["host_var"] = host_var

        # Status indicator
        status_frame = tk.Frame(parent, bg="#ffffff")
        status_frame.pack(fill="x", pady=(10, 0))

        status_var = tk.StringVar(value="Status: Unknown")
        status_label = tk.Label(status_frame, textvariable=status_var, bg="#ffffff", fg="#666666")
        status_label.pack(side="left")

        tk.Button(
            status_frame,
            text="Check Connection",
            command=lambda: self._check_ollama_connection(host_var, status_var),
            bg="#9E9E9E",
            fg="white",
        ).pack(side="right")

        widgets["status_var"] = status_var

        # Running models section
        models_frame = tk.Frame(parent, bg="#ffffff")
        models_frame.pack(fill="both", expand=True, pady=(20, 10))

        models_header_frame = tk.Frame(models_frame, bg="#ffffff")
        models_header_frame.grid(row=0, column=0, columnspan=2, sticky="ew")

        tk.Label(models_header_frame, text="Running Models", bg="#ffffff", anchor="w", font=("Arial", 10, "bold")).pack(side="left")

        tk.Button(
            models_header_frame,
            text="🔄 Refresh",
            command=lambda: self._refresh_ollama_models(host_var),
            bg="#2196F3",
            fg="white",
        ).pack(side="right")

        list_frame = tk.Frame(models_frame, bg="#ffffff")
        list_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(5, 0))

        listbox = tk.Listbox(list_frame, height=6)
        listbox.pack(side="left", fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=listbox.yview)
        scrollbar.pack(side="right", fill="y")
        listbox.configure(yscrollcommand=scrollbar.set)

        models_frame.columnconfigure(0, weight=1)
        models_frame.rowconfigure(1, weight=1)

        # Info label
        tk.Label(
            parent,
            text="Tip: Run 'ollama ps' in terminal to see running models.\nRun 'ollama run <model>' to start a model.",
            bg="#ffffff",
            fg="#888888",
            font=("Arial", 9),
            justify="left",
        ).pack(anchor="w", pady=(10, 0))

        # Store widgets for later access
        widgets["listbox"] = listbox
        self.provider_widgets[provider_key] = widgets

    def _create_gemini_widgets(self, parent: tk.Frame):
        """Create configuration widgets for Gemini provider."""
        provider_key = "gemini"
        widgets: dict[str, object] = {}

        # API key
        api_frame = tk.Frame(parent, bg="#ffffff")
        api_frame.pack(fill="x")

        tk.Label(api_frame, text="API key", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        api_key_var = tk.StringVar()
        api_entry = tk.Entry(api_frame, textvariable=api_key_var, show="*")
        api_entry.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        api_frame.columnconfigure(1, weight=1)

        widgets["api_key_var"] = api_key_var

        # Models list
        models_frame = tk.Frame(parent, bg="#ffffff")
        models_frame.pack(fill="both", expand=True, pady=(20, 10))

        tk.Label(models_frame, text="Models", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )

        list_frame = tk.Frame(models_frame, bg="#ffffff")
        list_frame.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(5, 0))

        listbox = tk.Listbox(list_frame, height=6)
        listbox.pack(side="left", fill="both", expand=True)

        scrollbar = tk.Scrollbar(list_frame, orient="vertical", command=listbox.yview)
        scrollbar.pack(side="right", fill="y")
        listbox.configure(yscrollcommand=scrollbar.set)

        buttons_frame = tk.Frame(models_frame, bg="#ffffff")
        buttons_frame.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))

        tk.Button(
            buttons_frame,
            text="Add model",
            command=lambda: self._add_model(provider_key),
            bg="#4CAF50",
            fg="white",
        ).pack(side="left")

        tk.Button(
            buttons_frame,
            text="Edit model",
            command=lambda: self._edit_model(provider_key),
            bg="#FFC107",
            fg="black",
        ).pack(side="left", padx=(10, 0))

        tk.Button(
            buttons_frame,
            text="Delete model",
            command=lambda: self._delete_model(provider_key),
            bg="#F44336",
            fg="white",
        ).pack(side="left", padx=(10, 0))

        models_frame.columnconfigure(0, weight=1)
        models_frame.rowconfigure(1, weight=1)

        # Store widgets for later access
        widgets["listbox"] = listbox
        self.provider_widgets[provider_key] = widgets

    def _check_ollama_connection(self, host_var: tk.StringVar, status_var: tk.StringVar):
        """Check if Ollama is running and update status."""
        host = host_var.get().strip()
        if OllamaService.is_available(host):
            status_var.set("Status: ✓ Connected")
        else:
            status_var.set("Status: ✗ Not connected")

    def _refresh_ollama_models(self, host_var: tk.StringVar):
        """Refresh the list of running models from Ollama."""
        host = host_var.get().strip()
        listbox = self.provider_widgets.get("ollama", {}).get("listbox")

        if listbox is None:
            return

        try:
            running_models = OllamaService.get_running_models(host)
            listbox.delete(0, "end")

            if not running_models:
                # If no running models, try to get local models instead
                local_models = OllamaService.get_local_models(host)
                for model_info in local_models:
                    model_name = model_info.get("name", "")
                    if model_name:
                        listbox.insert("end", model_name)

                if not local_models:
                    messagebox.showinfo(
                        "Ollama",
                        "No models found. Run 'ollama pull <model>' to download a model."
                    )
            else:
                for model_info in running_models:
                    model_name = model_info.get("name", "")
                    if model_name:
                        listbox.insert("end", model_name)

            # Update settings with discovered models (in memory only for the listbox)
            # We don't save these to settings.json permanently as a hardcoded list
            pass

        except RuntimeError as e:
            messagebox.showerror("Ollama", str(e))

    def _populate_all_tabs_from_settings(self):
        """Load data from self.settings into the widgets of all tabs."""
        for provider_key, widgets in self.provider_widgets.items():
            provider_cfg = self.settings.get("providers", {}).get(provider_key, {})

            # Deepseek: API key
            api_var = widgets.get("api_key_var")
            if isinstance(api_var, tk.StringVar):
                api_var.set(provider_cfg.get("api_key", ""))

            # Ollama: Host
            host_var = widgets.get("host_var")
            if isinstance(host_var, tk.StringVar):
                host_var.set(provider_cfg.get("host", "http://localhost:11434"))

            # Populate models list
            listbox = widgets.get("listbox")
            if listbox:
                models = provider_cfg.get("models", [])
                listbox.delete(0, "end")
                for model in models:
                    listbox.insert("end", model)

                # Set selection
                selected_model = provider_cfg.get("selected_model")
                if selected_model and selected_model in models:
                    index = models.index(selected_model)
                    listbox.selection_clear(0, "end")
                    listbox.selection_set(index)
                    listbox.see(index)

    # ------------------------------------------------------------------ #
    # Model list operations
    # ------------------------------------------------------------------ #
    def _add_model(self, provider_key: str):
        """Add a new model name to the specified provider."""
        listbox = self.provider_widgets[provider_key]["listbox"]

        new_model = simpledialog.askstring("Add model", "Enter model name:", parent=self)
        if not new_model or not new_model.strip():
            return

        new_model = new_model.strip()
        if new_model in listbox.get(0, "end"):
            messagebox.showinfo("Models", "This model is already in the list.")
            return

        listbox.insert("end", new_model)

    def _edit_model(self, provider_key: str):
        """Edit the selected model name for the specified provider."""
        listbox = self.provider_widgets[provider_key]["listbox"]
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning("Models", "Please select a model to edit.")
            return

        index = selection[0]
        current_value = listbox.get(index)
        new_value = simpledialog.askstring(
            "Edit model",
            "Edit model name:",
            initialvalue=current_value,
            parent=self,
        )
        if not new_value or not new_value.strip():
            return

        new_value = new_value.strip()
        listbox.delete(index)
        listbox.insert(index, new_value)
        listbox.selection_set(index)

    def _delete_model(self, provider_key: str):
        """Delete the selected model for the specified provider."""
        listbox = self.provider_widgets[provider_key]["listbox"]
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning("Models", "Please select a model to delete.")
            return

        listbox.delete(selection[0])

    # ------------------------------------------------------------------ #
    # Save
    # ------------------------------------------------------------------ #
    def save_settings(self):
        """Read widget values for all tabs and persist to settings.json."""
        if self.notebook is None:
            return

        # Determine selected provider from current tab
        current_tab = self.notebook.index(self.notebook.select())
        if current_tab == 0:
            self.settings["selected_provider"] = "deepseek"
        elif current_tab == 1:
            self.settings["selected_provider"] = "ollama"
        else:
            self.settings["selected_provider"] = "gemini"

        # Ensure providers container exists
        providers = self.settings.setdefault("providers", {})

        # Update self.settings from the widgets of all tabs
        for provider_key, widgets in self.provider_widgets.items():
            provider_cfg = providers.get(provider_key)
            if provider_cfg is None or not isinstance(provider_cfg, dict):
                provider_cfg = {}
                providers[provider_key] = provider_cfg

            listbox = widgets.get("listbox")

            # Get models and selected model
            if listbox:
                # For Ollama, we don't save the full model list back to settings.json
                # because it's dynamic. We only save the selected model.
                if provider_key == "ollama":
                    models = []  # Don't persist dynamic models list
                else:
                    models = list(listbox.get(0, "end"))
                
                selected_indices = listbox.curselection()
                selected_model = ""
                if selected_indices:
                    # Get the actual model name from the listbox
                    selected_model = listbox.get(selected_indices[0])
                elif provider_key != "ollama" and models:
                    selected_model = models[0]

                provider_cfg["models"] = models
                provider_cfg["selected_model"] = selected_model

            # Update provider-specific settings
            api_var = widgets.get("api_key_var")
            if isinstance(api_var, tk.StringVar):
                provider_cfg["api_key"] = api_var.get().strip()

            host_var = widgets.get("host_var")
            if isinstance(host_var, tk.StringVar):
                provider_cfg["host"] = host_var.get().strip()

        # Write to file
        try:
            with self.settings_path.open("w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
            messagebox.showinfo("Settings", "Settings saved successfully.")
        except OSError as exc:
            messagebox.showerror("Settings", f"Unable to save settings:\n{exc}")
