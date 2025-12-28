import json
from pathlib import Path
from typing import Any, Dict, Optional

import requests


TIMEOUT_SECONDS = 60


class GeminiService:
    """Lightweight wrapper around the Gemini chat completion API using API key + model."""

    DEFAULT_MODEL = "gemini-pro"

    def __init__(self, settings_path: Optional[str] = None, *, model: Optional[str] = None):
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = Path(settings_path) if settings_path else self.project_root / "configuration" / "settings.json"
        self.settings = self._load_settings()

        provider_cfg = (
            self.settings.get("providers", {})
            .get("gemini", {})
        )
        self.api_key: Optional[str] = provider_cfg.get("api_key")

        # List of known valid models to prevent sending requests with invalid names
        valid_models = ["gemini-pro", "gemini-1.0-pro", "gemini-1.5-pro-latest", "gemini-1.5-flash-latest"]

        # Determine the model to use, with validation
        models = provider_cfg.get("models") or []
        selected_model = provider_cfg.get("selected_model")
        resolved_model = self.DEFAULT_MODEL

        if model:
            resolved_model = model
        elif isinstance(selected_model, str) and selected_model:
            resolved_model = selected_model
        elif models:
            resolved_model = str(models[0])

        if resolved_model not in valid_models:
            self._log(f"Warning: Model '{resolved_model}' is not in the list of known valid models. Falling back to default '{self.DEFAULT_MODEL}'.")
            self.model = self.DEFAULT_MODEL
        else:
            self.model = resolved_model

    def generate_content(
        self,
        prompt: str,
        *,
        system_prompt: Optional[str] = None,
        extra_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send a prompt to Gemini and return the JSON response.

        system_prompt can be used to set a system message that instructs the AI's behavior.
        extra_payload can be used to pass additional parameters supported by Gemini,
        such as temperature, max_tokens, etc.
        """
        if not prompt:
            raise ValueError("Prompt is required.")

        if not self.api_key:
            raise ValueError("Gemini API key is not configured. Please set it in the settings page.")

        contents = []
        if system_prompt:
            contents.append({"role": "user", "parts": [{"text": system_prompt}]})
            contents.append({"role": "model", "parts": [{"text": "Understood."}]})

        contents.append({"role": "user", "parts": [{"text": prompt}]})

        body: Dict[str, Any] = {
            "contents": contents,
        }

        if extra_payload:
            body.update(extra_payload)

        return self._post(body)

    def _load_settings(self) -> Dict[str, Any]:
        if not self.settings_path.exists():
            raise FileNotFoundError(f"settings.json not found at {self.settings_path}")

        with self.settings_path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        return data

    def _post(self, body: Dict[str, Any]) -> Dict[str, Any]:
        self._log("Starting Gemini request...")

        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        headers = {
            "Content-Type": "application/json",
        }

        self._log(f"Sending POST to {endpoint}")

        try:
            response = requests.post(endpoint, headers=headers, json=body, timeout=TIMEOUT_SECONDS)
            self._log(f"Response received. Status: {response.status_code}")
        except requests.exceptions.Timeout as e:
            self._log(f"Request TIMED OUT after {TIMEOUT_SECONDS} seconds: {e}")
            raise RuntimeError(f"Gemini request timed out after {TIMEOUT_SECONDS} seconds.") from e
        except Exception as e:
            self._log(f"Request FAILED: {e}")
            raise

        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as e:
            error_message = f"HTTP Error: {e}"
            try:
                # Try to get more specific error details from the JSON response
                error_details = response.json()
                detailed_error = error_details.get("error", {}).get("message", "No details provided.")
                error_message += f"\nDetails: {detailed_error}"
            except json.JSONDecodeError:
                # Fallback if the response is not JSON
                error_message += f"\nResponse body: {response.text}"
            
            self._log(error_message)
            raise RuntimeError(error_message) from e

        return response.json()

    def _log(self, message: str):
        """Simple file logging."""
        with open("debug_gemini.log", "a", encoding="utf-8") as f:
            from datetime import datetime

            timestamp = datetime.now().isoformat()
            f.write(f"[{timestamp}] {message}\n")
            print(f"[{timestamp}] {message}")



