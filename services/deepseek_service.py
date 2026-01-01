import json
from pathlib import Path
from typing import Any, Dict, Optional

import requests


TIMEOUT_SECONDS = 60


class DeepseekService:
    """Lightweight wrapper around the Deepseek chat completion API using API key + model."""

    DEFAULT_MODEL = "deepseek-chat"

    def __init__(self, settings_path: Optional[str] = None, *, model: Optional[str] = None):
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = Path(settings_path) if settings_path else self.project_root / "configuration" / "settings.json"
        self.settings = self._load_settings()

        provider_cfg = (
            self.settings.get("providers", {})
            .get("deepseek", {})
        )
        self.api_key: Optional[str] = provider_cfg.get("api_key")

        models = provider_cfg.get("models") or []
        selected_model = provider_cfg.get("selected_model")

        if model:
            self.model = model
        elif isinstance(selected_model, str) and selected_model:
            self.model = selected_model
        elif models:
            self.model = str(models[0])
        else:
            self.model = self.DEFAULT_MODEL

    def generate_content(
        self,
        prompt: str,
        *,
        system_prompt: Optional[str] = None,
        extra_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send a prompt to Deepseek and return the JSON response.

        system_prompt can be used to set a system message that instructs the AI's behavior.
        extra_payload can be used to pass additional parameters supported by Deepseek,
        such as temperature, max_tokens, etc.
        """
        if not prompt:
            raise ValueError("Prompt is required.")

        if not self.api_key:
            raise ValueError("Deepseek API key is not configured. Please set it in the settings page.")

        messages = []

        # Add system message if provided
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        # Add user message
        messages.append({"role": "user", "content": prompt})

        body: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
        }

        if extra_payload:
            body.update(extra_payload)

        return self._post(body)

    # Internal helpers -----------------------------------------------------

    def _load_settings(self) -> Dict[str, Any]:
        if not self.settings_path.exists():
            raise FileNotFoundError(f"settings.json not found at {self.settings_path}")

        with self.settings_path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        # If only legacy Gemini-style settings exist, just return them; Deepseek
        # will not be usable until configured through the new settings UI.
        if "providers" not in data:
            return data

        return data

    def _post(self, body: Dict[str, Any]) -> Dict[str, Any]:
        self._log("Starting Deepseek request...")

        endpoint = "https://api.deepseek.com/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        self._log(f"Sending POST to {endpoint}")

        try:
            response = requests.post(endpoint, headers=headers, json=body, timeout=TIMEOUT_SECONDS)
            self._log(f"Response received. Status: {response.status_code}")
        except requests.exceptions.Timeout as e:
            self._log(f"Request TIMED OUT after {TIMEOUT_SECONDS} seconds: {e}")
            raise RuntimeError(f"Deepseek request timed out after {TIMEOUT_SECONDS} seconds.") from e
        except Exception as e:
            self._log(f"Request FAILED: {e}")
            raise

        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as e:
            self._log(f"HTTP Error: {response.text}")
            raise e

        return response.json()

    def _log(self, message: str):
        """Simple file logging."""
        with open("debug_deepseek.log", "a", encoding="utf-8") as f:
            from datetime import datetime

            timestamp = datetime.now().isoformat()
            f.write(f"[{timestamp}] {message}\n")
            print(f"[{timestamp}] {message}")




