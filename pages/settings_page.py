import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk


class SettingsFrame(tk.Frame):
    """Settings UI that lets the user configure Gemini (Vertex via service account) and Deepseek."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff")

        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "settings.json"

        # In-memory settings dictionary
        self.settings = self._load_settings()

        # Per-provider widgets, e.g. {"gemini": {"api_key_var":..., "listbox":...}}
        self.provider_widgets = {}

        self.notebook: ttk.Notebook | None = None

        self._create_widgets()
        self._populate_all_tabs_from_settings()

    # ------------------------------------------------------------------ #
    # Settings load/save helpers
    # ------------------------------------------------------------------ #
    def _default_settings(self):
        """Return default settings structure for both providers."""
        return {
            "selected_provider": "gemini",
            "providers": {
                "gemini": {
                    # Vertex AI configuration for Gemini
                    "service_account_file": "",
                    "vertex_project_id": "",
                    "vertex_location": "us-central1",
                    # Model IDs usable with Vertex Gemini, e.g.:
                    #   gemini-1.5-flash, gemini-1.5-pro, gemini-2.0-flash, gemini-3.0-pro-preview, ...
                    "models": ["gemini-1.5-flash"],
                    "selected_model": "gemini-1.5-flash",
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
            gemini_model = data.get("geminiModel", "gemini-1.0-pro")
            migrated["providers"]["gemini"]["models"] = [gemini_model]
            migrated["providers"]["gemini"]["selected_model"] = gemini_model
            return migrated

        # Merge with defaults to ensure all keys exist
        merged = self._default_settings()
        providers_in = data.get("providers", {})

        for key, cfg in merged["providers"].items():
            incoming = providers_in.get(key, {})
            if isinstance(incoming, dict):
                # Common fields
                cfg["api_key"] = incoming.get("api_key", cfg.get("api_key", ""))

                models = incoming.get("models")
                if isinstance(models, list) and models:
                    cfg["models"] = [str(m).strip() for m in models if str(m).strip()]

                selected_model = incoming.get("selected_model")
                if isinstance(selected_model, str) and selected_model.strip():
                    cfg["selected_model"] = selected_model.strip()
                    if cfg["selected_model"] not in cfg["models"]:
                        cfg["models"].append(cfg["selected_model"])

                # Extra fields for Gemini Vertex configuration
                if key == "gemini":
                    cfg["service_account_file"] = incoming.get(
                        "service_account_file",
                        cfg.get("service_account_file", ""),
                    )
                    cfg["vertex_project_id"] = incoming.get(
                        "vertex_project_id",
                        cfg.get("vertex_project_id", ""),
                    )
                    cfg["vertex_location"] = incoming.get(
                        "vertex_location",
                        cfg.get("vertex_location", "us-central1"),
                    )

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

        # Create a tab for each provider
        for provider_key in ["gemini", "deepseek"]:
            tab_frame = tk.Frame(self.notebook, bg="#ffffff", padx=15, pady=15)
            self.notebook.add(tab_frame, text=provider_key.capitalize(), sticky="nsew")
            self._create_widgets_for_provider(provider_key, tab_frame)

        # Set initial tab
        initial_provider = self.settings.get("selected_provider", "gemini")
        tab_index = 0 if initial_provider == "gemini" else 1
        self.notebook.select(tab_index)

        # Save button is outside the tabs
        tk.Button(
            self,
            text="Save Settings",
            command=self.save_settings,
            bg="#2196F3",
            fg="white",
            font=("Arial", 11),
        ).pack(pady=(0, 20))

    def _create_widgets_for_provider(self, provider_key: str, parent: tk.Frame):
        """Create configuration widgets for a single provider tab."""

        widgets: dict[str, object] = {}

        if provider_key == "gemini":
            # Gemini uses Vertex AI with a service account instead of a simple API key.
            sa_frame = tk.Frame(parent, bg="#ffffff")
            sa_frame.pack(fill="x")

            tk.Label(
                sa_frame,
                text="Service account JSON file",
                bg="#ffffff",
                anchor="w",
            ).grid(row=0, column=0, sticky="w")

            service_account_var = tk.StringVar()
            sa_entry = tk.Entry(sa_frame, textvariable=service_account_var)
            sa_entry.grid(row=0, column=1, sticky="ew", padx=(10, 5))

            def browse_service_account():
                path = filedialog.askopenfilename(
                    title="Select service account JSON file",
                    filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                )
                if path:
                    service_account_var.set(path)

            tk.Button(
                sa_frame,
                text="Browse",
                command=browse_service_account,
                bg="#EEEEEE",
            ).grid(row=0, column=2, padx=(0, 0))

            sa_frame.columnconfigure(1, weight=1)

            # Project + location row
            proj_loc_frame = tk.Frame(parent, bg="#ffffff")
            proj_loc_frame.pack(fill="x", pady=(10, 0))

            tk.Label(
                proj_loc_frame,
                text="Project ID",
                bg="#ffffff",
                anchor="w",
            ).grid(row=0, column=0, sticky="w")
            project_id_var = tk.StringVar()
            project_entry = tk.Entry(proj_loc_frame, textvariable=project_id_var)
            project_entry.grid(row=0, column=1, sticky="ew", padx=(10, 20))

            tk.Label(
                proj_loc_frame,
                text="Location",
                bg="#ffffff",
                anchor="w",
            ).grid(row=0, column=2, sticky="w")
            location_var = tk.StringVar()
            location_entry = tk.Entry(proj_loc_frame, textvariable=location_var, width=12)
            location_entry.grid(row=0, column=3, sticky="w", padx=(10, 0))

            proj_loc_frame.columnconfigure(1, weight=1)

            widgets["service_account_var"] = service_account_var
            widgets["project_id_var"] = project_id_var
            widgets["location_var"] = location_var

        else:
            # Deepseek: keep using API key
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

        # Model list buttons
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

    def _populate_all_tabs_from_settings(self):
        """Load data from self.settings into the widgets of all tabs."""
        for provider_key, widgets in self.provider_widgets.items():
            provider_cfg = self.settings.get("providers", {}).get(provider_key, {})

            if provider_key == "gemini":
                # Vertex Gemini: service account + project/location
                sa_var = widgets.get("service_account_var")
                proj_var = widgets.get("project_id_var")
                loc_var = widgets.get("location_var")
                if isinstance(sa_var, tk.StringVar):
                    sa_var.set(provider_cfg.get("service_account_file", ""))
                if isinstance(proj_var, tk.StringVar):
                    proj_var.set(provider_cfg.get("vertex_project_id", ""))
                if isinstance(loc_var, tk.StringVar):
                    loc_var.set(provider_cfg.get("vertex_location", "us-central1"))
            else:
                # Deepseek: API key
                api_var = widgets.get("api_key_var")
                if isinstance(api_var, tk.StringVar):
                    api_var.set(provider_cfg.get("api_key", ""))

            # Populate models list
            listbox = widgets["listbox"]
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

        # Get the key of the currently selected tab
        selected_index = self.notebook.index(self.notebook.select())
        selected_provider = "gemini" if selected_index == 0 else "deepseek"
        self.settings["selected_provider"] = selected_provider

        # Ensure providers container exists
        providers = self.settings.setdefault("providers", {})

        # Update self.settings from the widgets of all tabs
        for provider_key, widgets in self.provider_widgets.items():
            provider_cfg = providers.get(provider_key)
            if provider_cfg is None or not isinstance(provider_cfg, dict):
                provider_cfg = {}
                providers[provider_key] = provider_cfg
            listbox = widgets["listbox"]

            # Get models and selected model
            models = list(listbox.get(0, "end"))
            selected_indices = listbox.curselection()
            selected_model = ""
            if selected_indices:
                selected_model = models[selected_indices[0]]
            elif models:
                selected_model = models[0]

            # Update settings dict
            api_var = widgets.get("api_key_var")
            if isinstance(api_var, tk.StringVar):
                provider_cfg["api_key"] = api_var.get().strip()

            if provider_key == "gemini":
                sa_var = widgets.get("service_account_var")
                proj_var = widgets.get("project_id_var")
                loc_var = widgets.get("location_var")
                if isinstance(sa_var, tk.StringVar):
                    provider_cfg["service_account_file"] = sa_var.get().strip()
                if isinstance(proj_var, tk.StringVar):
                    provider_cfg["vertex_project_id"] = proj_var.get().strip()
                if isinstance(loc_var, tk.StringVar):
                    provider_cfg["vertex_location"] = (loc_var.get().strip() or "us-central1")

            provider_cfg["models"] = models
            provider_cfg["selected_model"] = selected_model

        # Write to file
        try:
            with self.settings_path.open("w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
            messagebox.showinfo("Settings", "Settings saved successfully.")
        except OSError as exc:
            messagebox.showerror("Settings", f"Unable to save settings:\n{exc}")
