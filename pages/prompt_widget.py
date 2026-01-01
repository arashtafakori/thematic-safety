import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

import tkinter as tk

from services.deepseek_service import DeepseekService
from services.ollama_service import OllamaService
from services.gemini_service import GeminiService
from pages.step_1_standard_raw_prompt import get_step_1_prompt
from pages.step_2_phase_1_familiarization_prompt import get_step_2_prompt
from pages.step_3_phase_2_coding_prompt import get_step_3_prompt
from pages.step_4_phase_3_generating_themes_prompt import get_step_4_prompt
from pages.default_prompt import get_default_prompt


# ------------------------------------------------------------------ #
# Helper functions for prompt versioning
# ------------------------------------------------------------------ #
def load_prompt_history(file_path: Path) -> List[Dict[str, Any]]:
    if not file_path.exists():
        return []
    try:
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        
        # New format: List of dicts
        if isinstance(data, list):
            valid = []
            for item in data:
                if isinstance(item, dict) and "number" in item and "prompt" in item:
                    valid.append(item)
            return sorted(valid, key=lambda x: x["number"])
            
        # Old format: Dict
        if isinstance(data, dict):
             prompt = data.get("prompt", "")
             # If prompt is empty and file existed, treat as version 1 empty
             return [{"number": 1, "prompt": prompt}]
             
        return []
    except (json.JSONDecodeError, OSError):
        return []

def save_prompt_history(file_path: Path, prompt_text: str) -> None:
    history = load_prompt_history(file_path)
    
    if history:
        last_num = history[-1]["number"]
        new_num = last_num + 1
    else:
        new_num = 1
    
    # Check if content is identical to the latest version?
    # If identical, maybe we don't save a new version?
    # User said "every time we change the prompt and save it... save the prompts as a list"
    # We'll allow saving duplicate content as a new version if the user explicitly clicks save,
    # or we can be smart. Let's be smart and avoid duplicates if it's EXACTLY the same as the HEAD.
    if history and history[-1]["prompt"] == prompt_text:
        # Just return, or maybe update the file to ensure format?
        # If we return, we might miss converting old format to new format if no change.
        # But load_prompt_history handles read.
        # Let's force save to ensure file format update, but maybe reuse number if identical?
        # No, simpler to just append new version.
        pass

    history.append({"number": new_num, "prompt": prompt_text})
    
    with file_path.open("w", encoding="utf-8") as f:
        json.dump(history, f, indent=4)

def delete_prompt_version(file_path: Path, version_num: int) -> None:
    if not file_path.exists():
        return
    try:
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            # If it's old format, we can't really "delete" a version without deleting the whole thing,
            # but load_prompt_history converts it. So if we are here, it's likely already converted if saved before.
            return

        # Filter out the version
        new_history = [item for item in data if item.get("number") != version_num]
        
        # Re-number versions to maintain ordinality?
        # User said "ordinal number", but usually deleting version 2 leaves 1 and 3.
        # Let's keep existing numbers for now as it's safer, or re-number.
        # Re-numbering is often better for "ordinal number" feel.
        # Actually, let's just keep them as is. If user deletes 2, they have 1 and 3.
        
        with file_path.open("w", encoding="utf-8") as f:
            json.dump(new_history, f, indent=4)
    except (json.JSONDecodeError, OSError):
        pass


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
        self.history: List[Dict[str, Any]] = []

        # Settings + provider/model selection
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "configuration" / "settings.json"
        self.settings = self._load_settings()

        self.provider_var = tk.StringVar(value=self.settings.get("selected_provider", "deepseek"))
        self.model_var = tk.StringVar()
        self.version_var = tk.StringVar()

        self.provider_combo: ttk.Combobox | None = None
        self.model_combo: ttk.Combobox | None = None
        self.version_combo: ttk.Combobox | None = None

        self._build_header_controls()

        # Main prompt editor text area
        self.prompt_text = tk.Text(self, wrap="word")
        self.prompt_text.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        button_frame = tk.Frame(self)
        button_frame.pack(fill="x", padx=10, pady=10)

        # Version selection in button frame (left side)
        tk.Label(button_frame, text="Version:").pack(side="left")
        self.version_combo = ttk.Combobox(
            button_frame,
            textvariable=self.version_var,
            state="readonly",
            width=5
        )
        self.version_combo.pack(side="left", padx=(5, 0))
        self.version_combo.bind("<<ComboboxSelected>>", self._on_version_change)

        self.delete_button = tk.Button(
            button_frame,
            text="Delete version",
            command=self._delete_current_version,
            bg="#f44336",
            fg="white",
        )
        self.delete_button.pack(side="left", padx=(8, 0))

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

        self._load_initial_data()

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
        default = {"selected_provider": "deepseek", "providers": {}}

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
            data["selected_provider"] = "deepseek"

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
            provider_keys = ["deepseek", "ollama", "gemini"]

        # Ensure all providers are always available
        if "deepseek" not in provider_keys:
            provider_keys.insert(0, "deepseek")
        if "ollama" not in provider_keys:
            provider_keys.append("ollama")
        if "gemini" not in provider_keys:
            provider_keys.append("gemini")

        if self.provider_combo is not None:
            self.provider_combo["values"] = provider_keys

        selected_provider = self.settings.get("selected_provider")
        if selected_provider not in provider_keys:
            selected_provider = provider_keys[0]
        self.provider_var.set(selected_provider)

        self._refresh_models_for_provider()

    def _refresh_models_for_provider(self):
        providers = self.settings.get("providers", {})
        provider_key = self.provider_var.get() or "deepseek"
        cfg = providers.get(provider_key, {})

        if provider_key == "ollama":
            # For Ollama, fetch models dynamically
            host = cfg.get("host", "http://localhost:11434")
            try:
                models_info = OllamaService.get_running_models(host)
                if not models_info:
                    models_info = OllamaService.get_local_models(host)
                
                models = [m.get("name") for m in models_info if m.get("name")]
                if not models:
                    models = []
            except Exception:
                models = []
        else:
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
        provider_key = self.provider_var.get() or "deepseek"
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
    def _load_initial_data(self):
        self._reload_history()

    def _reload_history(self):
        self.history = load_prompt_history(self.config_path)
        
        # Populate version combo
        versions = [str(item["number"]) for item in self.history]
        if self.version_combo:
            self.version_combo["values"] = versions
        
        # Select latest
        if versions:
            latest_ver = versions[-1]
            self.version_var.set(latest_ver)
            self._display_prompt_by_version(latest_ver)
            if latest_ver == "1":
                self.delete_button.config(state="disabled")
            else:
                self.delete_button.config(state="normal")
        else:
            self.version_var.set("")
            self.prompt_text.delete("1.0", "end")
            self.delete_button.config(state="disabled")

    def _display_prompt_by_version(self, version_str: str):
        try:
            ver = int(version_str)
            item = next((i for i in self.history if i["number"] == ver), None)
            if item:
                self.prompt_text.delete("1.0", "end")
                self.prompt_text.insert("1.0", item["prompt"])
        except ValueError:
            pass

    def _on_version_change(self, event=None):
        ver_str = self.version_var.get()
        if ver_str:
            self._display_prompt_by_version(ver_str)
            if ver_str == "1":
                self.delete_button.config(state="disabled")
            else:
                self.delete_button.config(state="normal")

    def _save_prompt(self):
        prompt = self.prompt_text.get("1.0", "end-1c")
        try:
            save_prompt_history(self.config_path, prompt)
            messagebox.showinfo("Prompt Editor", "Prompt saved successfully.")
            
            # Reload to update version list
            self._reload_history()
            
        except OSError as exc:
            messagebox.showerror("Prompt Editor", f"Unable to save prompt:\n{exc}")

    def _delete_current_version(self):
        ver_str = self.version_var.get()
        if not ver_str:
            return
            
        if not messagebox.askyesno("Delete Version", f"Are you sure you want to delete version {ver_str}?"):
            return
            
        try:
            delete_prompt_version(self.config_path, int(ver_str))
            self._reload_history()
            messagebox.showinfo("Delete Version", f"Version {ver_str} deleted.")
        except Exception as exc:
            messagebox.showerror("Delete Version", f"Error deleting version:\n{exc}")


class PromptTab(tk.Frame):
    """Frame-based prompt editor for embedding in a Notebook tab."""

    def __init__(self, parent, config_path: Path, parent_frame=None, *, expect_table: bool = True):
        super().__init__(parent)

        # Parent frame is typically the RawDataFrame so we can trigger reset/run
        self.parent_frame = parent_frame or parent
        self.config_path = Path(config_path)
        self.expect_table = expect_table
        
        self.history: List[Dict[str, Any]] = []

        # Settings + provider/model selection
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "configuration" / "settings.json"
        self.settings = self._load_settings()

        self.provider_var = tk.StringVar(value=self.settings.get("selected_provider", "deepseek"))
        self.model_var = tk.StringVar()
        self.version_var = tk.StringVar()

        self.provider_combo: ttk.Combobox | None = None
        self.model_combo: ttk.Combobox | None = None
        self.version_combo: ttk.Combobox | None = None
        self.run_button: tk.Button | None = None
        self.log_text: tk.Text | None = None

        # Timer for tracking request duration
        self.timer_var: tk.StringVar | None = None
        self._timer_after_id: Optional[str] = None
        self._timer_start_time: float = 0.0

        # Request management
        self.request_in_progress = False
        self._request_thread: Optional[threading.Thread] = None
        self._request_counter = 0
        self._active_request_id: Optional[int] = None
        self._cancelled_requests: set[int] = set()

        self.final_prompt: str = ""

        self._build_header_controls()

        # Main prompt editor + logger areas
        content_frame = tk.Frame(self)
        content_frame.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        prompt_title_frame = tk.Frame(content_frame, bg="#ffffff")
        prompt_title_frame.pack(fill="x", pady=(0, 4))

        tk.Label(
            prompt_title_frame,
            text="Prompt",
            anchor="w",
            font=("Arial", 10, "bold"),
            bg="#ffffff",
        ).pack(side="left")

        # Version selection
        tk.Label(
            prompt_title_frame,
            text="Version:",
            bg="#ffffff",
        ).pack(side="left", padx=(15, 0))
        
        self.version_combo = ttk.Combobox(
            prompt_title_frame,
            textvariable=self.version_var,
            state="readonly",
            width=5
        )
        self.version_combo.pack(side="left", padx=(5, 0))
        self.version_combo.bind("<<ComboboxSelected>>", self._on_version_change)

        self.delete_button = tk.Button(
            prompt_title_frame,
            text="Delete",
            command=self._delete_current_version,
            bg="#f44336",
            fg="white",
        )
        self.delete_button.pack(side="left", padx=(8, 0))

        # Buttons are packed right-to-left
        tk.Button(
            prompt_title_frame,
            text="Save the prompt",
            command=self._save_prompt,
            bg="#9E9E9E",
            fg="white",
        ).pack(side="right")

        tk.Button(
            prompt_title_frame,
            text="Copy the final prompt",
            command=self._copy_final_prompt,
        ).pack(side="right", padx=(0, 8))

        tk.Button(
            prompt_title_frame,
            text="Copy the prompt",
            command=self._copy_prompt,
        ).pack(side="right", padx=(0, 8))

        tk.Button(
            prompt_title_frame,
            text="Clear the logs",
            command=self._clear_logs,
        ).pack(side="right", padx=(0, 8))

        prompt_frame = tk.Frame(content_frame)
        prompt_frame.pack(fill="both", expand=True)

        self.prompt_text = tk.Text(prompt_frame, wrap="word", height=10)
        self.prompt_text.pack(side="left", fill="both", expand=True)

        prompt_scroll = ttk.Scrollbar(prompt_frame, orient="vertical", command=self.prompt_text.yview)
        prompt_scroll.pack(side="right", fill="y")
        self.prompt_text.configure(yscrollcommand=prompt_scroll.set)

        tk.Label(
            content_frame,
            text="Logs",
            anchor="w",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w", pady=(12, 4))

        log_frame = tk.Frame(content_frame)
        log_frame.pack(fill="both", expand=True)

        self.log_text = tk.Text(log_frame, wrap="word", height=8, state="disabled", background="#f4f4f4")
        self.log_text.pack(side="left", fill="both", expand=True)

        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        log_scroll.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=log_scroll.set)

        button_frame = tk.Frame(self, bg="#ffffff")
        button_frame.pack(fill="x", padx=10, pady=10)

        self._load_initial_data()

    # ------------------------------------------------------------------ #
    # Settings helpers
    # ------------------------------------------------------------------ #
    def _load_settings(self):
        """Load provider/model settings from settings.json with safe defaults."""
        default = {"selected_provider": "deepseek", "providers": {}}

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
            data["selected_provider"] = "deepseek"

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

        self.run_button = tk.Button(
            selection_frame,
            text="Reset + Run the prompt",
            command=self._on_reset_and_run,
            bg="#4CAF50",
            fg="white",
        )
        self.run_button.grid(row=0, column=4, sticky="e")

        # Timer label to show elapsed seconds while the prompt is running
        self.timer_var = tk.StringVar(value="0s")
        timer_label = tk.Label(
            selection_frame,
            textvariable=self.timer_var,
            anchor="w",
        )
        timer_label.grid(row=0, column=5, sticky="w", padx=(8, 0))

        selection_frame.columnconfigure(1, weight=1)
        selection_frame.columnconfigure(3, weight=2)

        self._init_provider_controls()

    def _init_provider_controls(self):
        providers = self.settings.get("providers", {})
        provider_keys = list(providers.keys())

        if not provider_keys:
            provider_keys = ["deepseek", "ollama", "gemini"]

        # Ensure all providers are always available
        if "deepseek" not in provider_keys:
            provider_keys.insert(0, "deepseek")
        if "ollama" not in provider_keys:
            provider_keys.append("ollama")
        if "gemini" not in provider_keys:
            provider_keys.append("gemini")

        if self.provider_combo is not None:
            self.provider_combo["values"] = provider_keys

        selected_provider = self.settings.get("selected_provider")
        if selected_provider not in provider_keys:
            selected_provider = provider_keys[0]
        self.provider_var.set(selected_provider)

        self._refresh_models_for_provider()

    def _refresh_models_for_provider(self):
        providers = self.settings.get("providers", {})
        provider_key = self.provider_var.get() or "deepseek"
        cfg = providers.get(provider_key, {})

        if provider_key == "ollama":
            # For Ollama, fetch models dynamically
            host = cfg.get("host", "http://localhost:11434")
            try:
                models_info = OllamaService.get_running_models(host)
                if not models_info:
                    models_info = OllamaService.get_local_models(host)
                
                models = [m.get("name") for m in models_info if m.get("name")]
                if not models:
                    models = []
            except Exception:
                models = []
        else:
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

    def _set_run_button_mode(self, mode: str):
        if self.run_button is None:
            return
        if mode == "processing":
            self.run_button.config(text="Processing...", bg="#F57C00")
        else:
            self.run_button.config(text="Reset + Run the prompt", bg="#4CAF50")

    # ------------------------------------------------------------------ #
    # Timer helpers
    # ------------------------------------------------------------------ #
    def _reset_timer(self):
        """Reset the visible timer and cancel any pending updates."""
        if self.timer_var is not None:
            self.timer_var.set("0s")
        if self._timer_after_id is not None:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
            self._timer_after_id = None

    def _start_timer(self):
        """Start counting elapsed time from zero while a request is in progress."""
        self._reset_timer()
        self._timer_start_time = time.time()
        self._schedule_timer_tick()

    def _schedule_timer_tick(self):
        """Update the timer label every second while the request is running."""
        if not self.request_in_progress:
            return
        elapsed = int(time.time() - self._timer_start_time)
        if self.timer_var is not None:
            self.timer_var.set(f"{elapsed}s")
        self._timer_after_id = self.after(1000, self._schedule_timer_tick)

    def _on_provider_change(self, event=None):
        """When provider changes, refresh models list."""
        self._refresh_models_for_provider()

    def _on_reset_and_run(self):
        """
        Reset the processed data and run the processing again on the parent page,
        while also saving the current provider/model selection.
        """
        if self.request_in_progress:
            self._cancel_current_request()
            return

        provider_key = self.provider_var.get() or "deepseek"
        model_name = (self.model_var.get() or "").strip()
        self._save_selection_to_settings(provider_key, model_name)
        self._log(f"Preparing request for provider '{provider_key}' model '{model_name or '(default)'}'.")

        # Clear previous processed data if possible
        try:
            if hasattr(self.parent_frame, "_reset_processed_data"):
                self.parent_frame._reset_processed_data()
                self._log("Cleared previous processed data before running prompt.")
        except Exception:
            pass

        formatted_prompt = self._generate_final_prompt()
        if not formatted_prompt:
            return

        self.final_prompt = formatted_prompt
        self._log("Final prompt being sent to the provider:\n" + formatted_prompt)

        self.request_in_progress = True
        self._request_counter += 1
        request_id = self._request_counter
        self._active_request_id = request_id
        self._set_run_button_mode("processing")
        self._start_timer()
        self._log("Dispatching request to the provider...")

        thread = threading.Thread(
            target=self._run_prompt_request,
            args=(formatted_prompt, provider_key, model_name or None, request_id),
            daemon=True,
        )
        self._request_thread = thread
        thread.start()

    # ------------------------------------------------------------------ #
    # Prompt + data helpers
    # ------------------------------------------------------------------ #
    def _collect_table_data(self) -> Dict[str, Any]:
        columns = list(getattr(self.parent_frame, "table_columns", []))
        rows: List[Dict[str, Any]] = []
        serializable_rows: List[Dict[str, Any]] = []

        def _to_serializable(value: Any):
            if isinstance(value, (str, int, float, bool)) or value is None:
                return value
            return str(value)

        parent_data = getattr(self.parent_frame, "data", None)
        if parent_data is not None:
            try:
                rows = parent_data.to_dict(orient="records")
            except AttributeError:
                pass

        if not rows:
            tree = getattr(self.parent_frame, "data_tree", None)
            if tree is not None and columns:
                for row_id in tree.get_children():
                    values = tree.item(row_id, "values")
                    row = {columns[i]: values[i] for i in range(min(len(columns), len(values)))}
                    rows.append(row)

        if not columns and rows:
            columns = list(rows[0].keys())

        for row in rows:
            sanitized = {str(k): _to_serializable(v) for k, v in row.items()}
            serializable_rows.append(sanitized)

        return {"columns": columns, "rows": serializable_rows}

    def _compose_prompt(self, base_prompt: str, data_payload: Dict[str, Any]) -> str:
        response_format = getattr(self.parent_frame, "response_format", None)

        if response_format == "explanation_and_two_tables":
            return get_step_3_prompt(base_prompt, data_payload)
        elif response_format == "explanation_and_table":
            return get_step_2_prompt(base_prompt, data_payload)
        elif response_format == "step_4_themes":
            return get_step_4_prompt(base_prompt, data_payload)
        elif self.expect_table:
            return get_step_1_prompt(base_prompt, data_payload)
        else:
            return get_default_prompt(base_prompt, data_payload)

    def _generate_final_prompt(self) -> Optional[str]:
        prompt_text = self.prompt_text.get("1.0", "end-1c").strip()
        if not prompt_text:
            messagebox.showwarning("Prompt", "Please provide a prompt.", parent=self)
            return None

        data_payload = self._collect_table_data()
        if not data_payload["columns"]:
            messagebox.showwarning("Prompt", "No column definitions were found for the Data table.", parent=self)
            self._log("Aborted generation: no columns detected in Data tab.")
            return None

        if not data_payload["rows"]:
            messagebox.showwarning("Prompt", "There is no data available in the Data tab.", parent=self)
            self._log("Aborted generation: no rows detected in Data tab.")
            return None

        return self._compose_prompt(prompt_text, data_payload)

    # ------------------------------------------------------------------ #
    # Request lifecycle
    # ------------------------------------------------------------------ #
    def _cancel_current_request(self):
        if not self.request_in_progress:
            return
        if self._active_request_id is not None:
            self._cancelled_requests.add(self._active_request_id)
        self.request_in_progress = False
        self._active_request_id = None
        self._set_run_button_mode("idle")
        self._request_thread = None
        self._reset_timer()
        self._log("Current request has been cancelled by the user.")

    def _run_prompt_request(self, prompt: str, provider_key: str, model_name: Optional[str], request_id: int):
        try:
            service = self._create_service(provider_key, model_name)
            self._log_async("Connecting to provider API...")
            response = service.generate_content(prompt)
            self._log_async("Response received from provider. Parsing output...")
            text = self._extract_response_text(response)
            columns: Optional[List[str]] = None
            rows: Optional[List[List[str]]] = None
            if self.expect_table:
                columns, rows = self._parse_table_from_response(text)

            if request_id in self._cancelled_requests:
                self._cancelled_requests.discard(request_id)
                self._log_async("Response ignored because the request was cancelled.")
                return

            if self.expect_table and columns is not None and rows is not None:
                self.after(
                    0,
                    lambda: self._handle_success(columns, rows, request_id),
                )
            else:
                self.after(
                    0,
                    lambda: self._handle_text_success(text, request_id),
                )
        except Exception as exc:  # noqa: BLE001
            if request_id in self._cancelled_requests:
                self._cancelled_requests.discard(request_id)
                self._log_async("Error ignored because the request was cancelled.")
                return
            self.after(0, lambda: self._handle_error(str(exc), request_id))

    def _create_service(self, provider_key: str, model_name: Optional[str]):
        if provider_key == "deepseek":
            return DeepseekService(settings_path=str(self.settings_path), model=model_name)
        if provider_key == "ollama":
            return OllamaService(settings_path=str(self.settings_path), model=model_name)
        if provider_key == "gemini":
            return GeminiService(settings_path=str(self.settings_path), model=model_name)
        raise ValueError(f"Unknown provider: {provider_key}")

    def _extract_response_text(self, response: Dict[str, Any]) -> str:
        # Deepseek/OpenAI-style
        try:
            choices = response.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0] or {}
                message = first.get("message") or {}
                content = message.get("content")
                if isinstance(content, str) and content.strip():
                    return content.strip()
        except Exception:
            pass
        
        # Gemini-style
        try:
            candidates = response.get("candidates")
            if isinstance(candidates, list) and candidates:
                for candidate in candidates:
                    content = candidate.get("content", {})
                    parts = content.get("parts", [])
                    texts = [p.get("text", "") for p in parts if isinstance(p, dict)]
                    combined = "\n".join(t.strip() for t in texts if t.strip())
                    if combined:
                        return combined
                
                # Check for finish reason if no content
                finish_reason = candidates[0].get("finishReason")
                if finish_reason:
                    if finish_reason == "SAFETY":
                        return "Response blocked by Gemini safety filters."
                    if finish_reason == "RECITATIONS":
                        return "Response blocked by Gemini recitation filters."
                    return f"Gemini request finished with reason: {finish_reason}"
        except Exception:
            pass

        return "Unable to parse AI response. The service might be experiencing issues or the request was blocked."

    def _extract_json_payload(self, text: str) -> Dict[str, Any]:
        stripped = text.strip()
        try:
            payload = json.loads(stripped)
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass

        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, re.DOTALL)
        if match:
            snippet = match.group(1)
            try:
                payload = json.loads(snippet)
                if isinstance(payload, dict):
                    return payload
            except json.JSONDecodeError:
                pass
        raise ValueError("The AI response was not valid JSON. Please adjust the prompt and try again.")

    def _parse_table_from_response(self, text: str):
        payload = self._extract_json_payload(text)
        columns = payload.get("columns")
        rows = payload.get("rows")

        if not isinstance(columns, list) or not columns:
            raise ValueError("The AI response did not include a 'columns' list.")
        if not isinstance(rows, list) or not rows:
            raise ValueError("The AI response did not include any rows.")

        normalized_rows: List[List[str]] = []
        for row in rows:
            if isinstance(row, dict):
                normalized_rows.append([str(row.get(col, "")) for col in columns])
            elif isinstance(row, (list, tuple)):
                normalized_rows.append([str(row[i]) if i < len(row) else "" for i in range(len(columns))])
            else:
                normalized_rows.append([str(row)])

        return [str(col) for col in columns], normalized_rows

    def _handle_success(self, columns: List[str], rows: List[List[str]], request_id: int):
        self.request_in_progress = False
        if self._active_request_id == request_id:
            self._active_request_id = None
        self._set_run_button_mode("idle")
        self._request_thread = None
        self._reset_timer()

        try:
            if hasattr(self.parent_frame, "_populate_processed_table"):
                self.parent_frame._populate_processed_table(rows, columns)
            self._log("Processed data table updated successfully.")
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Prompt", f"Unable to load processed data: {exc}")
            self._log(f"Failed to update processed data table: {exc}")

    def _handle_text_success(self, text: str, request_id: int):
        self.request_in_progress = False
        if self._active_request_id == request_id:
            self._active_request_id = None
        self._set_run_button_mode("idle")
        self._request_thread = None
        self._reset_timer()

        try:
            handler = getattr(self.parent_frame, "_handle_text_result", None)
            if callable(handler):
                handler(text)
                self._log("Processed text result updated successfully.")
            else:
                messagebox.showinfo("Prompt", text)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Prompt", f"Unable to load processed text: {exc}")
            self._log(f"Failed to update processed text: {exc}")

    def _handle_error(self, message: str, request_id: int):
        self.request_in_progress = False
        if self._active_request_id == request_id:
            self._active_request_id = None
        self._set_run_button_mode("idle")
        self._request_thread = None
        self._reset_timer()
        self._log(f"Request failed: {message}")

    # ------------------------------------------------------------------ #
    # Logging helpers
    # ------------------------------------------------------------------ #
    def _log(self, message: str):
        if self.log_text is None:
            return
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] {message}\n"
        self.log_text.configure(state="normal")
        self.log_text.insert("end", formatted)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _log_async(self, message: str):
        self.after(0, lambda: self._log(message))

    def _clear_logs(self):
        if self.log_text is None:
            return
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _copy_prompt(self):
        prompt_text = self.prompt_text.get("1.0", "end-1c").strip()
        if not prompt_text:
            messagebox.showinfo("Copy", "Prompt is empty.", parent=self)
            return
        self.clipboard_clear()
        self.clipboard_append(prompt_text)
        self.update()
        messagebox.showinfo("Copy", "Prompt copied to clipboard.", parent=self)

    def _copy_final_prompt(self):
        final_prompt = self._generate_final_prompt()
        if not final_prompt:
            return

        self.clipboard_clear()
        self.clipboard_append(final_prompt)
        self.update()
        messagebox.showinfo("Copy", "Final prompt copied to clipboard.", parent=self)

    # ------------------------------------------------------------------ #
    # Prompt load/save
    # ------------------------------------------------------------------ #
    def _load_initial_data(self):
        self._reload_history()

    def _reload_history(self):
        self.history = load_prompt_history(self.config_path)
        
        # Populate version combo
        versions = [str(item["number"]) for item in self.history]
        if self.version_combo:
            self.version_combo["values"] = versions
        
        # Select latest
        if versions:
            latest_ver = versions[-1]
            self.version_var.set(latest_ver)
            self._display_prompt_by_version(latest_ver)
            if latest_ver == "1":
                self.delete_button.config(state="disabled")
            else:
                self.delete_button.config(state="normal")
        else:
            self.version_var.set("")
            self.prompt_text.delete("1.0", "end")
            self.delete_button.config(state="disabled")
            
    def _display_prompt_by_version(self, version_str: str):
        try:
            ver = int(version_str)
            item = next((i for i in self.history if i["number"] == ver), None)
            if item:
                self.prompt_text.delete("1.0", "end")
                self.prompt_text.insert("1.0", item["prompt"])
        except ValueError:
            pass

    def _on_version_change(self, event=None):
        ver_str = self.version_var.get()
        if ver_str:
            self._display_prompt_by_version(ver_str)
            if ver_str == "1":
                self.delete_button.config(state="disabled")
            else:
                self.delete_button.config(state="normal")

    def _save_prompt(self):
        prompt = self.prompt_text.get("1.0", "end-1c")
        
        try:
            save_prompt_history(self.config_path, prompt)
            self._reload_history()
            messagebox.showinfo("Prompt Editor", "Prompt saved successfully.")
        except OSError as exc:
            messagebox.showerror("Prompt Editor", f"Unable to save prompt:\n{exc}")

    def _delete_current_version(self):
        ver_str = self.version_var.get()
        if not ver_str:
            return
            
        if not messagebox.askyesno("Delete Version", f"Are you sure you want to delete version {ver_str}?"):
            return
            
        try:
            delete_prompt_version(self.config_path, int(ver_str))
            self._reload_history()
            messagebox.showinfo("Delete Version", f"Version {ver_str} deleted.")
        except Exception as exc:
            messagebox.showerror("Delete Version", f"Error deleting version:\n{exc}")


class BatchPromptTab(PromptTab):
    """
    A specialized PromptTab that processes data in batches (e.g., 20 rows at a time).
    It handles:
    - Slicing data into batches
    - Sending requests sequentially
    - Retrying failed requests
    - Updating a progress indicator on the parent frame
    - Appending results to the parent frame incrementally
    """

    def __init__(self, parent, config_path: Path, parent_frame=None, batch_size: int = 20, **kwargs):
        super().__init__(parent, config_path, parent_frame=parent_frame, **kwargs)
        self.batch_size = batch_size
    
    def _cancel_current_request(self):
        """Override to clear progress label when batch request is cancelled."""
        super()._cancel_current_request()
        # Clear progress label
        self.after(0, lambda: self._update_parent_progress("", ""))
    
    def _handle_error(self, message: str, request_id: int):
        """Override to clear progress label when batch request errors."""
        super()._handle_error(message, request_id)
        # Clear progress label
        self.after(0, lambda: self._update_parent_progress("", ""))

    def _on_reset_and_run(self):
        """
        Overridden to handle batch processing.
        """
        if self.request_in_progress:
            self._cancel_current_request()
            return

        provider_key = self.provider_var.get() or "deepseek"
        model_name = (self.model_var.get() or "").strip()
        self._save_selection_to_settings(provider_key, model_name)
        self._log(f"Preparing BATCH request for provider '{provider_key}' model '{model_name or '(default)'}'.")

        # 1. Clear previous processed data
        try:
            if hasattr(self.parent_frame, "_reset_processed_data"):
                self.parent_frame._reset_processed_data()
                self._log("Cleared previous processed data before running batch prompt.")
        except Exception:
            pass

        # 2. Collect ALL data to determine batches
        full_data_payload = self._collect_table_data()
        all_rows = full_data_payload.get("rows", [])
        columns = full_data_payload.get("columns", [])

        if not columns:
            messagebox.showwarning("Prompt", "No column definitions were found for the Data table.", parent=self)
            return
        if not all_rows:
            messagebox.showwarning("Prompt", "There is no data available in the Data tab.", parent=self)
            return

        # 3. Prepare batches
        total_rows = len(all_rows)
        num_batches = (total_rows + self.batch_size - 1) // self.batch_size
        
        prompt_template = self.prompt_text.get("1.0", "end-1c").strip()
        if not prompt_template:
            messagebox.showwarning("Prompt", "Please provide a prompt.", parent=self)
            return

        self._log(f"Starting batch processing: {total_rows} rows, {num_batches} batches (size {self.batch_size}).")

        # 4. Start processing thread
        self.request_in_progress = True
        self._request_counter += 1
        request_id = self._request_counter
        self._active_request_id = request_id
        self._set_run_button_mode("processing")
        self._start_timer()

        thread = threading.Thread(
            target=self._run_batch_loop,
            args=(prompt_template, columns, all_rows, provider_key, model_name, request_id),
            daemon=True,
        )
        self._request_thread = thread
        thread.start()

    def _run_batch_loop(self, prompt_template: str, columns: List[str], all_rows: List[Dict[str, Any]], provider_key: str, model_name: Optional[str], request_id: int):
        total_rows = len(all_rows)
        num_batches = (total_rows + self.batch_size - 1) // self.batch_size
        
        service = None
        try:
            service = self._create_service(provider_key, model_name)
        except Exception as e:
            self.after(0, lambda: self._handle_error(f"Failed to create service: {e}", request_id))
            return

        # Update progress to show 0 of total before starting
        self.after(0, lambda t=num_batches: self._update_parent_progress(0, t))
        
        for i in range(num_batches):
            if request_id in self._cancelled_requests:
                break
            
            # Update progress UI - current batch number (starting from 1)
            batch_num = i + 1
            
            start_idx = i * self.batch_size
            end_idx = min((i + 1) * self.batch_size, total_rows)
            batch_rows = all_rows[start_idx:end_idx]
            
            batch_payload = {"columns": columns, "rows": batch_rows}
            final_prompt = self._compose_prompt(prompt_template, batch_payload)
            
            self._log_async(f"Processing Batch {batch_num}/{num_batches} (Rows {start_idx+1}-{end_idx})...")
            
            # Retry loop for this batch
            while True:
                if request_id in self._cancelled_requests:
                    break
                
                try:
                    response = service.generate_content(final_prompt)
                    text = self._extract_response_text(response)
                    
                    if not text or "Unable to parse AI response" in text:
                         raise ValueError("Empty or invalid response")

                    self._log_async(f"Batch {batch_num} succeeded.")
                    
                    # Send result to parent to append
                    self.after(0, lambda t=text: self._append_result_to_parent(t))
                    
                    # Update progress after batch completes
                    self.after(0, lambda b=batch_num, t=num_batches: self._update_parent_progress(b, t))
                    
                    # Break retry loop on success
                    break 
                except Exception as e:
                    if request_id in self._cancelled_requests:
                        break
                    self._log_async(f"Batch {batch_num} failed: {e}. Retrying...")
                    time.sleep(2) # Wait a bit before retry

        self.after(0, lambda: self._handle_batch_completion(request_id))

    def _update_parent_progress(self, current, total):
        if hasattr(self.parent_frame, "update_progress_label"):
            if current == "" and total == "":
                self.parent_frame.update_progress_label("")
            else:
                self.parent_frame.update_progress_label(f"{current} of {total}")

    def _append_result_to_parent(self, text):
        if hasattr(self.parent_frame, "append_batch_result"):
            self.parent_frame.append_batch_result(text)

    def _handle_batch_completion(self, request_id):
        self.request_in_progress = False
        if self._active_request_id == request_id:
            self._active_request_id = None
        self._set_run_button_mode("idle")
        self._request_thread = None
        self._reset_timer()
        # Do not clear progress label so user sees final state (e.g. "5 of 5")
        # self.after(0, lambda: self._update_parent_progress("", ""))
        self._log("Batch processing completed.")
