import json
from pathlib import Path
from typing import Any, Dict, Optional

import requests


TIMEOUT_SECONDS = 60


class GeminiService:
    """
    Lightweight wrapper around the Google Gemini API.
    Supports v1 and v1beta endpoints, with automatic fallback and robust error handling.
    """

    DEFAULT_MODEL = "gemini-1.5-flash"

    def __init__(self, settings_path: Optional[str] = None, *, model: Optional[str] = None):
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = Path(settings_path) if settings_path else self.project_root / "configuration" / "settings.json"
        self.settings = self._load_settings()

        provider_cfg = self.settings.get("providers", {}).get("gemini", {})
        self.api_key: Optional[str] = provider_cfg.get("api_key")

        # List of models, including requested "Gemini 3" placeholders
        self.valid_models = [
            "gemini-1.5-flash",
            "gemini-1.5-flash-latest",
            "gemini-1.5-flash-8b",
            "gemini-1.5-pro",
            "gemini-1.5-pro-latest",
            "gemini-2.0-flash-exp",
            "gemini-2.0-flash",
            "gemini-2.0-pro-exp",
            "gemini-3-flash",
            "gemini-3-pro",
            "gemini-pro",
            "gemini-1.0-pro"
        ]

        # Determine model
        selected_model = provider_cfg.get("selected_model")
        if model:
            self.model = model
        elif selected_model:
            self.model = selected_model
        else:
            self.model = self.DEFAULT_MODEL

        if self.model not in self.valid_models:
            self._log(f"Note: Model '{self.model}' is not in the recognized list. Using it anyway.")

    def generate_content(
        self,
        prompt: str,
        *,
        system_prompt: Optional[str] = None,
        extra_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Send a request to Gemini. 
        Uses the safest payload structure that works across most models.
        """
        if not prompt:
            raise ValueError("Prompt is required.")
        if not self.api_key:
            raise ValueError("Gemini API key is missing. Please set it in Settings.")

        # Construct the contents
        contents = []
        
        # We'll use the "user-model" conversation turn for the system prompt
        # as it is more compatible across v1/v1beta and different model versions
        # than the 'system_instruction' field which often causes 400 errors.
        if system_prompt:
            contents.append({"role": "user", "parts": [{"text": f"System Instructions: {system_prompt}"}]})
            contents.append({"role": "model", "parts": [{"text": "I understand and will follow those instructions."}]})

        contents.append({"role": "user", "parts": [{"text": prompt}]})

        body: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.7,
                "topP": 0.95,
                "topK": 40,
                "maxOutputTokens": 8192,
            }
        }

        if extra_payload:
            if "generationConfig" in extra_payload:
                body["generationConfig"].update(extra_payload.pop("generationConfig"))
            body.update(extra_payload)

        # Try v1 first as it's the stable production endpoint
        try:
            return self._post(body, api_version="v1")
        except Exception as e:
            # If v1 fails with a 404 or other error, try v1beta
            self._log(f"v1 request failed: {e}. Retrying with v1beta...")
            try:
                return self._post(body, api_version="v1beta")
            except Exception as e2:
                self._log(f"v1beta request also failed: {e2}")
                raise e2

    def _load_settings(self) -> Dict[str, Any]:
        if not self.settings_path.exists():
            return {}
        try:
            with self.settings_path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _post(self, body: Dict[str, Any], api_version: str = "v1") -> Dict[str, Any]:
        endpoint = f"https://generativelanguage.googleapis.com/{api_version}/models/{self.model}:generateContent?key={self.api_key}"
        
        headers = {"Content-Type": "application/json"}
        
        # Log sanitized request
        masked_key = f"{self.api_key[:4]}...{self.api_key[-4:]}" if self.api_key and len(self.api_key) > 8 else "****"
        self._log(f"POST {api_version} models/{self.model} (key: {masked_key})")

        response = requests.post(endpoint, headers=headers, json=body, timeout=TIMEOUT_SECONDS)
        
        if response.status_code != 200:
            error_text = response.text
            try:
                error_json = response.json()
                msg = error_json.get("error", {}).get("message", error_text)
            except Exception:
                msg = error_text
            
            raise RuntimeError(f"Gemini API Error ({response.status_code}): {msg}")

        return response.json()

    def _log(self, message: str):
        with open("debug_gemini.log", "a", encoding="utf-8") as f:
            from datetime import datetime
            timestamp = datetime.now().isoformat()
            f.write(f"[{timestamp}] {message}\n")
            print(f"[{timestamp}] {message}")

    def _log(self, message: str):
        """Simple file logging."""
        with open("debug_gemini.log", "a", encoding="utf-8") as f:
            from datetime import datetime

            timestamp = datetime.now().isoformat()
            f.write(f"[{timestamp}] {message}\n")
            print(f"[{timestamp}] {message}")




