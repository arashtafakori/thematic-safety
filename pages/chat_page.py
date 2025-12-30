import json
import re
import threading
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from services.deepseek_service import DeepseekService
from services.ollama_service import OllamaService
from services.gemini_service import GeminiService


class ChatPanel(tk.Frame):
    SEND_ICON = "\u27A4"  # ➤
    STOP_ICON = "\u25A0"  # ■

    # System prompt that instructs the AI to respond in the expected JSON format
    SYSTEM_PROMPT = """You are a helpful assistant. You must ALWAYS respond in the following JSON format:

{
  "result": {
    "response": "Your helpful response to the user's message here",
    "summary_of_previous_chats": "A concise summary (maximum 600 words) of the conversation so far, including key topics, decisions, and context. Leave empty string if this is the first message."
  }
}

IMPORTANT RULES:
1. Always respond with valid JSON in the exact format shown above.
2. The "response" field contains your actual answer to the user.
3. The "summary_of_previous_chats" should summarize the conversation history including:
   - The previous summary (if provided)
   - The latest message exchange
   - Key topics, decisions, user preferences, and important context
4. Keep the summary under 600 words but comprehensive enough to maintain conversation context.
5. Do not include markdown code blocks around the JSON - just output the raw JSON.
"""

    """
    Reusable chat component that talks to an LLM service.

    It lets the user choose the provider (Gemini / Deepseek) and model
    using drop-downs that are loaded from `settings.json`.
    """

    def __init__(
        self,
        parent,
        *,
        title: str = "Chat",
        app=None,
        in_main_panel=False,
    ):
        # Use different styling based on where it's displayed
        if in_main_panel:
            super().__init__(parent, bg="#ffffff")
            self.pack_propagate(True)  # Allow resizing in main panel
        else:
            super().__init__(parent, bg="#f5f3ff", width=280, relief="groove", borderwidth=1)
            self.pack_propagate(False)  # Fixed size for side panel

        self._title = title
        self._app = app
        self._in_main_panel = in_main_panel

        # Settings
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "configuration" / "settings.json"
        self.settings = self._load_settings()

        # Provider/model selection
        self.provider_var = tk.StringVar(value=self.settings.get("selected_provider", "deepseek"))
        self.model_var = tk.StringVar()

        # Internal service state
        self._service: Optional[object] = None
        self._current_provider_key: Optional[str] = None

        self.request_in_progress = False
        self._request_thread: Optional[threading.Thread] = None
        self._active_request_id: Optional[int] = None
        self._request_counter = 0
        self._cancelled_requests: set[int] = set()
        self._last_prompt = ""

        # Conversation context for history management
        self._latest_message = ""
        self._latest_response = ""
        self._summary_of_previous_chats = ""

        self.messages_text: Optional[tk.Text] = None
        self.prompt_entry: Optional[tk.Entry] = None
        self.send_button: Optional[tk.Button] = None
        self.provider_combo: Optional[ttk.Combobox] = None
        self.model_combo: Optional[ttk.Combobox] = None

        self._build_ui()
        self._init_provider_controls()

    # ------------------------------------------------------------------ #
    # Settings helpers
    # ------------------------------------------------------------------ #
    def _default_settings(self):
        return {
            "selected_provider": "deepseek",
            "providers": {
                "deepseek": {
                    "api_key": "",
                    "models": [DeepseekService.DEFAULT_MODEL],
                    "selected_model": DeepseekService.DEFAULT_MODEL,
                },
                "ollama": {
                    "host": OllamaService.DEFAULT_HOST,
                    "models": [],
                    "selected_model": "",
                },
                "gemini": {
                    "api_key": "",
                    "models": [GeminiService.DEFAULT_MODEL],
                    "selected_model": GeminiService.DEFAULT_MODEL,
                },
            },
        }

    def _load_settings(self):
        default_settings = self._default_settings()

        if not self.settings_path.exists():
            return default_settings

        try:
            with self.settings_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("Settings", "Unable to read settings.json. Using defaults.")
            return default_settings

        # Merge with defaults to ensure required keys exist
        merged = self._default_settings()
        providers_in = data.get("providers", {})

        for key, cfg in merged["providers"].items():
            incoming = providers_in.get(key, {})
            if isinstance(incoming, dict):
                # Only try to merge api_key if it's expected (e.g. for deepseek)
                # or safely get it if it exists.
                if "api_key" in cfg:
                    cfg["api_key"] = incoming.get("api_key", cfg.get("api_key", ""))
                
                # Merge host if applicable (ollama)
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

    def _save_selection_to_settings(self, provider_key: str, model_name: str):
        """Persist the currently selected provider and model back to settings.json."""
        if "providers" not in self.settings:
            self.settings["providers"] = {}

        providers = self.settings["providers"]
        if provider_key not in providers:
            providers[provider_key] = {"api_key": "", "models": [], "selected_model": ""}

        cfg = providers[provider_key]
        if model_name:
            if not isinstance(cfg.get("models"), list):
                cfg["models"] = []
            if model_name not in cfg["models"]:
                cfg["models"].append(model_name)
            cfg["selected_model"] = model_name

        self.settings["selected_provider"] = provider_key

        try:
            with self.settings_path.open("w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
        except OSError:
            # Do not interrupt the chat flow if persisting settings fails.
            pass

    # ------------------------------------------------------------------ #
    # UI
    # ------------------------------------------------------------------ #
    def _build_ui(self):
        # Use appropriate background color
        bg_color = "#ffffff" if self._in_main_panel else "#f5f3ff"

        header_frame = tk.Frame(self, bg=bg_color)
        header_frame.pack(fill="x", padx=10, pady=(10, 5))

        header_label = tk.Label(
            header_frame,
            text=self._title,
            font=("Arial", 12, "bold"),
            bg=bg_color,
        )
        header_label.pack(side="left")

        clear_button = tk.Button(
            header_frame,
            text="🗑",
            command=self._clear_messages,
            bg=bg_color,
            fg="#333333",
            relief="flat",
            font=("Arial", 12),
        )
        clear_button.pack(side="right")

        # Messages area with scrollbar
        messages_frame = tk.Frame(self, bg=bg_color)
        messages_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.messages_text = tk.Text(
            messages_frame,
            wrap="word",
            bg="#ffffff",
            fg="#333333",
            state="disabled",
            height=15,
        )
        self.messages_text.pack(side="left", fill="both", expand=True)

        # Configure tags for alternating message colors
        self.messages_text.tag_configure("user", background="#e1f5fe")
        self.messages_text.tag_configure("ai", background="#f1f8e9")
        self.messages_text.tag_configure("system", background="#fbe9e7", foreground="red")

        messages_scrollbar = ttk.Scrollbar(messages_frame, orient="vertical", command=self.messages_text.yview)
        messages_scrollbar.pack(side="right", fill="y")
        self.messages_text.configure(yscrollcommand=messages_scrollbar.set)

        # Input area
        input_frame = tk.Frame(self, bg=bg_color)
        input_frame.pack(fill="x", padx=10, pady=(0, 6))

        # Frame for Text widget and Scrollbar
        text_frame = tk.Frame(input_frame)
        text_frame.pack(fill="both", expand=True)

        self.prompt_entry = tk.Text(text_frame, height=10, wrap="word")
        self.prompt_entry.pack(side="left", fill="both", expand=True)
        self.prompt_entry.bind("<Return>", self.send_prompt)

        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=self.prompt_entry.yview)
        scrollbar.pack(side="right", fill="y")
        self.prompt_entry.configure(yscrollcommand=scrollbar.set)

        # Send button under the prompt input
        send_frame = tk.Frame(self, bg=bg_color)
        send_frame.pack(fill="x", padx=10, pady=(0, 8))

        self.send_button = tk.Button(
            send_frame,
            text=self.SEND_ICON,
            command=self.send_prompt,
            bg="#4CAF50",
            fg="white",
        )
        self.send_button.pack(side="right")

        # Provider / model dropdowns
        options_frame = tk.Frame(self, bg=bg_color)
        options_frame.pack(fill="x", padx=10, pady=(0, 10))

        tk.Label(options_frame, text="Provider", bg=bg_color, anchor="w").grid(
            row=0, column=0, sticky="w", pady=(0, 5)
        )
        self.provider_combo = ttk.Combobox(
            options_frame,
            textvariable=self.provider_var,
            state="readonly",
        )
        self.provider_combo.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=(0, 5))
        self.provider_combo.bind("<<ComboboxSelected>>", self._on_provider_change)

        tk.Label(options_frame, text="Model", bg=bg_color, anchor="w").grid(
            row=1, column=0, sticky="w"
        )
        self.model_combo = ttk.Combobox(
            options_frame,
            textvariable=self.model_var,
            state="readonly",
        )
        self.model_combo.grid(row=1, column=1, sticky="ew", padx=(8, 0))

        options_frame.columnconfigure(1, weight=1)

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
            if not models:
                if provider_key == "deepseek":
                    models = [DeepseekService.DEFAULT_MODEL]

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
        """When provider changes, refresh models list and reset service instance."""
        self._service = None
        self._current_provider_key = None
        self._refresh_models_for_provider()

    # ------------------------------------------------------------------ #
    # Interaction
    # ------------------------------------------------------------------ #
    def send_prompt(self, event=None):
        """Handle clicking the send/stop button or pressing Enter."""
        if self.request_in_progress:
            self._cancel_request()
            return "break"

        return self._start_prompt_request()

    def _start_prompt_request(self):
        if self.prompt_entry is None:
            return "break"

        prompt = self.prompt_entry.get("1.0", "end-1c").strip()
        if not prompt:
            return "break"

        self._last_prompt = prompt
        self._append_message("You", prompt)
        self.prompt_entry.delete("1.0", "end")

        self.request_in_progress = True
        self._request_counter += 1
        request_id = self._request_counter
        self._active_request_id = request_id
        self._set_send_button_mode("stop")

        thread = threading.Thread(target=self._run_prompt, args=(prompt, request_id), daemon=True)
        self._request_thread = thread
        thread.start()

        return "break"

    def _cancel_request(self):
        if not self.request_in_progress:
            return

        if self._active_request_id is not None:
            self._cancelled_requests.add(self._active_request_id)

        self.request_in_progress = False
        self._active_request_id = None
        self._set_send_button_mode("send")

        if self.prompt_entry is not None:
            self.prompt_entry.delete("1.0", "end")
            self.prompt_entry.insert("1.0", self._last_prompt)

        self._append_message("System", "Request canceled.")

    def _set_send_button_mode(self, mode: str):
        if self.send_button is None:
            return

        if mode == "stop":
            self.send_button.config(text=self.STOP_ICON, bg="#F44336")
        else:
            self.send_button.config(text=self.SEND_ICON, bg="#4CAF50")

    def _append_message(self, author: str, message: str):
        """Append a message to the chat history with a copy button."""
        if self.messages_text is None:
            return

        self.messages_text.configure(state="normal")
        start_index = self.messages_text.index("end-1c")

        # Insert author label
        self.messages_text.insert("end", f"{author}: ")

        # Create and insert copy button
        copy_btn = tk.Button(
            self.messages_text,
            text="📋",
            command=lambda msg=message: self._copy_to_clipboard(msg),
            font=("Arial", 8),
            relief="flat",
            bg="#ffffff",
            fg="#666666",
            cursor="hand2",
            padx=2,
            pady=0,
        )
        self.messages_text.window_create("end", window=copy_btn)

        # Insert newline after button, then the message
        self.messages_text.insert("end", f"\n{message}\n\n")

        end_index = self.messages_text.index("end-1c")

        if author.lower() == "you":
            self.messages_text.tag_add("user", start_index, end_index)
        elif author.lower() == "system":
            self.messages_text.tag_add("system", start_index, end_index)
        else:  # AI, AI (error), etc.
            self.messages_text.tag_add("ai", start_index, end_index)

        self.messages_text.see("end")
        self.messages_text.configure(state="disabled")

    def _copy_to_clipboard(self, message: str):
        """Copy the message text to the clipboard."""
        self.clipboard_clear()
        self.clipboard_append(message)
        self.update()  # Required for clipboard to persist

    # ------------------------------------------------------------------ #
    # Chat context management
    # ------------------------------------------------------------------ #
    def _build_chat_request(self, new_message: str) -> dict:
        """Build the request payload with conversation context."""
        return {
            "new_message": new_message,
            "latest_message": self._latest_message,
            "latest_response": self._latest_response,
            "summary_of_previous_chats": self._summary_of_previous_chats,
        }

    def _build_full_prompt(self, chat_request: dict) -> str:
        """Build the full prompt with conversation context."""
        parts = []

        # Add context from previous conversations
        if chat_request["summary_of_previous_chats"]:
            parts.append(f"[Summary of previous conversations]:\n{chat_request['summary_of_previous_chats']}")

        if chat_request["latest_message"] and chat_request["latest_response"]:
            parts.append(f"[Previous user message]:\n{chat_request['latest_message']}")
            parts.append(f"[Previous AI response]:\n{chat_request['latest_response']}")

        parts.append(f"[Current user message]:\n{chat_request['new_message']}")

        return "\n\n".join(parts)

    def _parse_chat_response(self, raw_text: str) -> dict:
        """Parse the AI response to extract response and summary."""
        # Try to parse as JSON
        try:
            # Remove markdown code blocks if present
            text = raw_text.strip()
            if text.startswith("```json"):
                text = text[7:]
            elif text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

            parsed = json.loads(text)

            # Handle the expected format: {"result": {"response": "...", "summary_of_previous_chats": "..."}}
            if "result" in parsed and isinstance(parsed["result"], dict):
                result = parsed["result"]
                return {
                    "response": result.get("response", ""),
                    "summary_of_previous_chats": result.get("summary_of_previous_chats", ""),
                }

            # Handle alternative format: {"response": "...", "summary_of_previous_chats": "..."}
            if "response" in parsed:
                return {
                    "response": parsed.get("response", ""),
                    "summary_of_previous_chats": parsed.get("summary_of_previous_chats", ""),
                }

        except (json.JSONDecodeError, KeyError, TypeError):
            pass

        # Fallback: treat entire response as the response text
        return {
            "response": raw_text,
            "summary_of_previous_chats": self._summary_of_previous_chats,  # Keep previous summary
        }

    def _update_conversation_context(self, user_message: str, ai_response: str, new_summary: str):
        """Update the conversation context after a successful exchange."""
        self._latest_message = user_message
        self._latest_response = ai_response
        if new_summary:
            self._summary_of_previous_chats = new_summary

    # ------------------------------------------------------------------ #
    # LLM interaction
    # ------------------------------------------------------------------ #
    def _get_service_class(self, provider_key: str):
        if provider_key == "deepseek":
            return DeepseekService
        if provider_key == "ollama":
            return OllamaService
        if provider_key == "gemini":
            return GeminiService
        return None

    def _ensure_service(self, provider_key: str, model_name: Optional[str]):
        """Instantiate the LLM service if needed and if provider changed."""
        if self._current_provider_key != provider_key:
            self._service = None
            self._current_provider_key = provider_key

        if self._service is None:
            service_cls = self._get_service_class(provider_key)
            if service_cls is None:
                raise ValueError(f"Unknown provider: {provider_key}")

            kwargs = {}
            if model_name:
                kwargs["model"] = model_name

            self._service = service_cls(settings_path=str(self.settings_path), **kwargs)

    def _run_prompt(self, prompt: str, request_id: int):
        """Execute the LLM call in a worker thread."""
        provider_key = self.provider_var.get() or "deepseek"
        model_name = (self.model_var.get() or "").strip()

        # Persist current choice to settings so other pages can reuse it
        self._save_selection_to_settings(provider_key, model_name)

        try:
            self._ensure_service(provider_key, model_name or None)
            if self._service is None:
                raise RuntimeError("LLM service is not available.")

            # Build context-aware request
            chat_request = self._build_chat_request(prompt)
            full_prompt = self._build_full_prompt(chat_request)

            # Send the request with system prompt
            response = self._service.generate_content(
                full_prompt,
                system_prompt=self.SYSTEM_PROMPT,
            )
            raw_text = self._extract_response_text(response)

            if request_id in self._cancelled_requests:
                self._cancelled_requests.discard(request_id)
                return

            # Parse the response to extract response and summary
            parsed_result = self._parse_chat_response(raw_text)
            response_text = parsed_result["response"]
            new_summary = parsed_result["summary_of_previous_chats"]

            # Update conversation context
            self._update_conversation_context(prompt, response_text, new_summary)

            self.after(0, lambda: self._handle_ai_response(response_text, False, request_id))
        except Exception as exc:  # noqa: BLE001
            if request_id in self._cancelled_requests:
                self._cancelled_requests.discard(request_id)
                return
            self.after(0, lambda: self._handle_ai_response(str(exc), is_error=True, request_id=request_id))

    def _extract_response_text(self, response):
        """
        Safely extract plain text from common Gemini / Deepseek response payloads.
        """
        # Gemini-style
        try:
            if isinstance(response, dict):
                candidates = response.get("candidates")
                if isinstance(candidates, list) and candidates:
                    for candidate in candidates:
                        content = candidate.get("content", {})
                        parts = content.get("parts", [])
                        texts = [part.get("text", "") for part in parts if isinstance(part, dict)]
                        combined = "\n".join(t.strip() for t in texts if t.strip())
                        if combined:
                            return combined
                    
                    # If we have candidates but no text, check for finish reasons
                    finish_reason = candidates[0].get("finishReason")
                    if finish_reason:
                        if finish_reason == "SAFETY":
                            return "Response blocked by Gemini safety filters."
                        if finish_reason == "RECITATIONS":
                            return "Response blocked by Gemini recitation filters."
                        return f"Gemini request finished with reason: {finish_reason}"
        except Exception as e:
            pass

        # Deepseek / OpenAI-style
        try:
            if isinstance(response, dict):
                choices = response.get("choices")
                if isinstance(choices, list) and choices:
                    first = choices[0] or {}
                    message = first.get("message") or {}
                    content = message.get("content")
                    if isinstance(content, str) and content.strip():
                        return content.strip()
        except Exception:
            pass

        return "Unable to parse AI response. The service might be experiencing issues or the request was blocked."

    def _handle_ai_response(self, text: str, is_error: bool = False, request_id: Optional[int] = None):
        """Update UI with the AI response and reset state."""
        if request_id is not None and request_id in self._cancelled_requests:
            self._cancelled_requests.discard(request_id)
            return

        self.request_in_progress = False
        if self._active_request_id == request_id:
            self._active_request_id = None
        self._set_send_button_mode("send")
        self._request_thread = None

        author = "AI"
        if is_error:
            author = "AI (error)"

        self._append_message(author, text)

    def _clear_messages(self):
        """Clear all messages and reset conversation context."""
        if self.messages_text is None:
            return
        self.messages_text.configure(state="normal")
        self.messages_text.delete("1.0", "end")
        self.messages_text.configure(state="disabled")

        # Reset conversation context when clearing messages
        self._latest_message = ""
        self._latest_response = ""
        self._summary_of_previous_chats = ""
