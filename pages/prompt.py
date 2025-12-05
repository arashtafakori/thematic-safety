import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk


class PromptEditor(tk.Toplevel):
    """Simple editor window for editing the Step 1 prompt, with model selection."""

    def __init__(self, parent, config_path: Path):
        super().__init__(parent)
        self.title("Prompt Editor")

        # Keep a reference to the parent so we can trigger reset/run actions
        self.parent_frame = parent

        # Set a minimum size and make the window resizable only vertically
        self.minsize(500, 400)
        self.resizable(False, True)

        self.transient(parent)
        self.grab_set()

        self.config_path = Path(config_path)

        # Settings + provider/model selection
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "settings.json"
        self.settings = self._load_settings()

        self.provider_var = tk.StringVar(value=self.settings.get("selected_provider", "gemini"))
        self.model_var = tk.StringVar()

        self.provider_combo: ttk.Combobox | None = None
        self.model_combo: ttk.Combobox | None = None

        self._build_header_controls()

        # Main prompt editor text area
        self.prompt_text = tk.Text(self, wrap="word")
        self.prompt_text.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        button_frame = tk.Frame(self)
        button_frame.pack(fill="x", padx=10, pady=10)

        tk.Button(
            button_frame,
            text="Save the prompt",
            command=self._save_prompt,
            bg="#4CAF50",
            fg="white",
        ).pack(side="right", padx=(0, 8))

        tk.Button(
            button_frame,
            text="Close",
            command=self.destroy,
        ).pack(side="right")

        self._load_prompt()

        # Center the window on the main application window
        self.update_idletasks()
        width = 500
        height = self.winfo_height()
        if height < 400:
            height = 400

        main_app_window = self.winfo_toplevel()
        x = main_app_window.winfo_x() + (main_app_window.winfo_width() // 2) - (width // 2)
        y = main_app_window.winfo_y() + (main_app_window.winfo_height() // 2) - (height // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    # ------------------------------------------------------------------ #
    # Settings helpers
    # ------------------------------------------------------------------ #
    def _load_settings(self):
        """Load provider/model settings from settings.json with safe defaults."""
        default = {"selected_provider": "gemini", "providers": {}}

        if not self.settings_path.exists():
            return default

        try:
            with self.settings_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("Settings", "Unable to read settings.json. Using defaults.")
            return default

        if not isinstance(data, dict):
            return default

        providers = data.get("providers")
        if not isinstance(providers, dict):
            data["providers"] = {}

        if "selected_provider" not in data or not isinstance(data["selected_provider"], str):
            data["selected_provider"] = "gemini"

        return data

    def _save_selection_to_settings(self, provider_key: str, model_name: str):
        """Persist the currently selected provider and model back to settings.json."""
        if not provider_key:
            return

        if "providers" not in self.settings or not isinstance(self.settings["providers"], dict):
            self.settings["providers"] = {}

        providers = self.settings["providers"]
        cfg = providers.get(provider_key)
        if not isinstance(cfg, dict):
            cfg = {}

        if model_name:
            models = cfg.get("models")
            if not isinstance(models, list):
                models = []
            if model_name not in models:
                models.append(model_name)
            cfg["models"] = models
            cfg["selected_model"] = model_name

        providers[provider_key] = cfg
        self.settings["selected_provider"] = provider_key

        try:
            with self.settings_path.open("w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
        except OSError:
            # Do not interrupt the editor flow if persisting settings fails.
            pass

    # ------------------------------------------------------------------ #
    # UI helpers
    # ------------------------------------------------------------------ #
    def _build_header_controls(self):
        """Build provider/model dropdowns and the Reset+Run button at the top."""
        selection_frame = tk.Frame(self)
        selection_frame.pack(fill="x", padx=10, pady=(10, 0))

        tk.Label(selection_frame, text="Provider", anchor="w").grid(row=0, column=0, sticky="w")
        self.provider_combo = ttk.Combobox(
            selection_frame,
            textvariable=self.provider_var,
            state="readonly",
            width=15,
        )
        self.provider_combo.grid(row=0, column=1, sticky="ew", padx=(8, 8))
        self.provider_combo.bind("<<ComboboxSelected>>", self._on_provider_change)

        tk.Label(selection_frame, text="Model", anchor="w").grid(row=0, column=2, sticky="w", padx=(8, 0))
        self.model_combo = ttk.Combobox(
            selection_frame,
            textvariable=self.model_var,
            state="readonly",
            width=28,
        )
        self.model_combo.grid(row=0, column=3, sticky="ew", padx=(8, 8))

        reset_run_button = tk.Button(
            selection_frame,
            text="Reset + Run the prompt",
            command=self._on_reset_and_run,
            bg="#4CAF50",
            fg="white",
        )
        reset_run_button.grid(row=0, column=4, sticky="e")

        selection_frame.columnconfigure(1, weight=1)
        selection_frame.columnconfigure(3, weight=2)

        self._init_provider_controls()

    def _init_provider_controls(self):
        providers = self.settings.get("providers", {})
        provider_keys = list(providers.keys())

        if not provider_keys:
            provider_keys = ["gemini"]

        if self.provider_combo is not None:
            self.provider_combo["values"] = provider_keys

        selected_provider = self.settings.get("selected_provider")
        if selected_provider not in provider_keys:
            selected_provider = provider_keys[0]
        self.provider_var.set(selected_provider)

        self._refresh_models_for_provider()

    def _refresh_models_for_provider(self):
        providers = self.settings.get("providers", {})
        provider_key = self.provider_var.get() or "gemini"
        cfg = providers.get(provider_key, {})

        models = cfg.get("models") or []

        if self.model_combo is not None:
            self.model_combo["values"] = models

        selected_model = cfg.get("selected_model")
        if selected_model not in models and models:
            selected_model = models[0]

        if selected_model:
            self.model_var.set(selected_model)
        else:
            self.model_var.set("")

    def _on_provider_change(self, event=None):
        """When provider changes, refresh models list."""
        self._refresh_models_for_provider()

    def _on_reset_and_run(self):
        """
        Reset the processed data and run the processing again on the parent page,
        while also saving the current provider/model selection.
        """
        provider_key = self.provider_var.get() or "gemini"
        model_name = (self.model_var.get() or "").strip()
        self._save_selection_to_settings(provider_key, model_name)

        # If the parent has the reset/run methods (RawDataFrame), call them.
        try:
            if hasattr(self.parent_frame, "_reset_processed_data"):
                self.parent_frame._reset_processed_data()
            if hasattr(self.parent_frame, "_run_processing"):
                self.parent_frame._run_processing()
        except Exception:
            # Do not crash the editor if parent actions fail.
            pass

    # ------------------------------------------------------------------ #
    # Prompt load/save
    # ------------------------------------------------------------------ #
    def _load_prompt(self):
        prompt = ""
        if self.config_path.exists():
            try:
                with self.config_path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                    prompt = data.get("prompt", "")
            except (json.JSONDecodeError, OSError):
                prompt = ""

        self.prompt_text.delete("1.0", "end")
        self.prompt_text.insert("1.0", prompt)

    def _save_prompt(self):
        prompt = self.prompt_text.get("1.0", "end-1c")
        data = {"prompt": prompt}

        try:
            with self.config_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            messagebox.showinfo("Prompt Editor", "Prompt saved successfully.")
        except OSError as exc:
            messagebox.showerror("Prompt Editor", f"Unable to save prompt:\n{exc}")


class PromptTab(tk.Frame):
    """Frame-based prompt editor for embedding in a Notebook tab."""

    def __init__(self, parent, config_path: Path, parent_frame=None):
        super().__init__(parent)

        # Parent frame is typically the RawDataFrame so we can trigger reset/run
        self.parent_frame = parent_frame or parent
        self.config_path = Path(config_path)

        # Settings + provider/model selection
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "settings.json"
        self.settings = self._load_settings()

        self.provider_var = tk.StringVar(value=self.settings.get("selected_provider", "gemini"))
        self.model_var = tk.StringVar()

        self.provider_combo: ttk.Combobox | None = None
        self.model_combo: ttk.Combobox | None = None

        self._build_header_controls()

        # Main prompt editor text area
        self.prompt_text = tk.Text(self, wrap="word")
        self.prompt_text.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        button_frame = tk.Frame(self)
        button_frame.pack(fill="x", padx=10, pady=10)

        tk.Button(
            button_frame,
            text="Save the prompt",
            command=self._save_prompt,
            bg="#4CAF50",
            fg="white",
        ).pack(side="right", padx=(0, 8))

        self._load_prompt()

    # ------------------------------------------------------------------ #
    # Settings helpers
    # ------------------------------------------------------------------ #
    def _load_settings(self):
        """Load provider/model settings from settings.json with safe defaults."""
        default = {"selected_provider": "gemini", "providers": {}}

        if not self.settings_path.exists():
            return default

        try:
            with self.settings_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("Settings", "Unable to read settings.json. Using defaults.")
            return default

        if not isinstance(data, dict):
            return default

        providers = data.get("providers")
        if not isinstance(providers, dict):
            data["providers"] = {}

        if "selected_provider" not in data or not isinstance(data["selected_provider"], str):
            data["selected_provider"] = "gemini"

        return data

    def _save_selection_to_settings(self, provider_key: str, model_name: str):
        """Persist the currently selected provider and model back to settings.json."""
        if not provider_key:
            return

        if "providers" not in self.settings or not isinstance(self.settings["providers"], dict):
            self.settings["providers"] = {}

        providers = self.settings["providers"]
        cfg = providers.get(provider_key)
        if not isinstance(cfg, dict):
            cfg = {}

        if model_name:
            models = cfg.get("models")
            if not isinstance(models, list):
                models = []
            if model_name not in models:
                models.append(model_name)
            cfg["models"] = models
            cfg["selected_model"] = model_name

        providers[provider_key] = cfg
        self.settings["selected_provider"] = provider_key

        try:
            with self.settings_path.open("w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
        except OSError:
            # Do not interrupt the editor flow if persisting settings fails.
            pass

    # ------------------------------------------------------------------ #
    # UI helpers
    # ------------------------------------------------------------------ #
    def _build_header_controls(self):
        """Build provider/model dropdowns and the Reset+Run button at the top."""
        selection_frame = tk.Frame(self)
        selection_frame.pack(fill="x", padx=10, pady=(10, 0))

        tk.Label(selection_frame, text="Provider", anchor="w").grid(row=0, column=0, sticky="w")
        self.provider_combo = ttk.Combobox(
            selection_frame,
            textvariable=self.provider_var,
            state="readonly",
            width=15,
        )
        self.provider_combo.grid(row=0, column=1, sticky="ew", padx=(8, 8))
        self.provider_combo.bind("<<ComboboxSelected>>", self._on_provider_change)

        tk.Label(selection_frame, text="Model", anchor="w").grid(row=0, column=2, sticky="w", padx=(8, 0))
        self.model_combo = ttk.Combobox(
            selection_frame,
            textvariable=self.model_var,
            state="readonly",
            width=28,
        )
        self.model_combo.grid(row=0, column=3, sticky="ew", padx=(8, 8))

        reset_run_button = tk.Button(
            selection_frame,
            text="Reset + Run the prompt",
            command=self._on_reset_and_run,
            bg="#4CAF50",
            fg="white",
        )
        reset_run_button.grid(row=0, column=4, sticky="e")

        selection_frame.columnconfigure(1, weight=1)
        selection_frame.columnconfigure(3, weight=2)

        self._init_provider_controls()

    def _init_provider_controls(self):
        providers = self.settings.get("providers", {})
        provider_keys = list(providers.keys())

        if not provider_keys:
            provider_keys = ["gemini"]

        if self.provider_combo is not None:
            self.provider_combo["values"] = provider_keys

        selected_provider = self.settings.get("selected_provider")
        if selected_provider not in provider_keys:
            selected_provider = provider_keys[0]
        self.provider_var.set(selected_provider)

        self._refresh_models_for_provider()

    def _refresh_models_for_provider(self):
        providers = self.settings.get("providers", {})
        provider_key = self.provider_var.get() or "gemini"
        cfg = providers.get(provider_key, {})

        models = cfg.get("models") or []

        if self.model_combo is not None:
            self.model_combo["values"] = models

        selected_model = cfg.get("selected_model")
        if selected_model not in models and models:
            selected_model = models[0]

        if selected_model:
            self.model_var.set(selected_model)
        else:
            self.model_var.set("")

    def _on_provider_change(self, event=None):
        """When provider changes, refresh models list."""
        self._refresh_models_for_provider()

    def _on_reset_and_run(self):
        """
        Reset the processed data and run the processing again on the parent page,
        while also saving the current provider/model selection.
        """
        provider_key = self.provider_var.get() or "gemini"
        model_name = (self.model_var.get() or "").strip()
        self._save_selection_to_settings(provider_key, model_name)

        # If the parent has the reset/run methods (RawDataFrame), call them.
        try:
            if hasattr(self.parent_frame, "_reset_processed_data"):
                self.parent_frame._reset_processed_data()
            if hasattr(self.parent_frame, "_run_processing"):
                self.parent_frame._run_processing()
        except Exception:
            # Do not crash the editor if parent actions fail.
            pass

    # ------------------------------------------------------------------ #
    # Prompt load/save
    # ------------------------------------------------------------------ #
    def _load_prompt(self):
        prompt = ""
        if self.config_path.exists():
            try:
                with self.config_path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                    prompt = data.get("prompt", "")
            except (json.JSONDecodeError, OSError):
                prompt = ""

        self.prompt_text.delete("1.0", "end")
        self.prompt_text.insert("1.0", prompt)

    def _save_prompt(self):
        prompt = self.prompt_text.get("1.0", "end-1c")
        data = {"prompt": prompt}

        try:
            with self.config_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            messagebox.showinfo("Prompt Editor", "Prompt saved successfully.")
        except OSError as exc:
            messagebox.showerror("Prompt Editor", f"Unable to save prompt:\n{exc}")
