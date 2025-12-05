import json
from pathlib import Path
from typing import Any, Dict, Optional

import requests


class GeminiService:
    """Lightweight wrapper around the Gemini Generative Language API using API key + model."""

    DEFAULT_MODEL = "gemini-3-pro-preview"

    def __init__(self, settings_path: Optional[str] = None, *, model: Optional[str] = None):
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = Path(settings_path) if settings_path else self.project_root / "settings.json"
        self.settings = self._load_settings()

        provider_cfg = (
            self.settings.get("providers", {})
            .get("gemini", {})
        )
        self.api_key: Optional[str] = provider_cfg.get("api_key")

        models = provider_cfg.get("models") or []
        selected_model = provider_cfg.get("selected_model")

        # Priority: explicit model arg > selected_model in settings > first model in list > default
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
        generation_config: Optional[Dict[str, Any]] = None,
        safety_settings: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Send a prompt to Gemini and return the JSON response."""
        if not prompt:
            raise ValueError("Prompt is required.")

        if not self.api_key:
            raise ValueError("Gemini API key is not configured. Please set it in the settings page.")

        body: Dict[str, Any] = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ]
        }

        if generation_config:
            body["generationConfig"] = generation_config

        if safety_settings:
            body["safetySettings"] = safety_settings

        return self._post(body)

    # Internal helpers -----------------------------------------------------

    def _load_settings(self) -> Dict[str, Any]:
        if not self.settings_path.exists():
            raise FileNotFoundError(f"settings.json not found at {self.settings_path}")

        with self.settings_path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        # Support legacy structure where geminiModel was top-level
        if "providers" not in data:
            gemini_model = data.get("geminiModel", self.DEFAULT_MODEL)
            return {
                "selected_provider": "gemini",
                "providers": {
                    "gemini": {
                        "api_key": data.get("api_key", ""),
                        "models": [gemini_model],
                        "selected_model": gemini_model,
                    }
                },
            }

        return data

    def _post(self, body: Dict[str, Any]) -> Dict[str, Any]:
        self._log("Starting Gemini request...")

        endpoint = self._build_endpoint()
        headers = {
            "Content-Type": "application/json",
        }

        self._log(f"Sending POST to {endpoint}")

        try:
            response = requests.post(endpoint, headers=headers, json=body, timeout=60)
            self._log(f"Response received. Status: {response.status_code}")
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
        with open("debug_gemini.log", "a", encoding="utf-8") as f:
            from datetime import datetime

            timestamp = datetime.now().isoformat()
            f.write(f"[{timestamp}] {message}\n")
            print(f"[{timestamp}] {message}")

    def _build_endpoint(self) -> str:
        model = self.model or self.DEFAULT_MODEL
        # Accept both plain IDs like "gemini-2.0-flash" and full IDs like "models/gemini-2.0-flash"
        if model.startswith("models/"):
            model_id = model.split("/", 1)[1]
        else:
            model_id = model

        # Generative Language API style endpoint (no project/location, just API key)
        return f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={self.api_key}"

