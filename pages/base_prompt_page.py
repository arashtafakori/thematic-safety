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
from pages.prompt_widget import load_prompt_history, save_prompt_history, delete_prompt_version


class BasePromptPage(tk.Frame):
    """Base frame-based prompt editor for embedding in a Notebook tab."""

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
    # Prompt + data helpers (to be overridden by subclasses)
    # ------------------------------------------------------------------ #
    def _generate_final_prompt(self) -> Optional[str]:
        raise NotImplementedError

    def _handle_success(self, response_text: str, request_id: int):
        raise NotImplementedError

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

            if request_id in self._cancelled_requests:
                self._cancelled_requests.discard(request_id)
                self._log_async("Response ignored because the request was cancelled.")
                return

            self.after(0, lambda: self._handle_success(text, request_id))

        except Exception as exc:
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
        except AttributeError:
            pass
        
        # Gemini-style
        try:
            candidates = response.get("candidates")
            if isinstance(candidates, list) and candidates:
                content = candidates[0].get("content", {})
                parts = content.get("parts", [])
                if parts:
                    return parts[0].get("text", "")
        except AttributeError:
            pass

        return "Unable to parse AI response."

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

