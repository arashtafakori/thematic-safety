import json
from pathlib import Path
from typing import Any, Dict, Optional

import requests


TIMEOUT_SECONDS = 60


class GeminiService:
    """
    Lightweight wrapper around Gemini using either:
    - The Gemini Generative Language API with an API key, or
    - Vertex AI Gemini with a service account (project/location/model).
    """

    # Default to a broadly available Gemini model.
    DEFAULT_MODEL = "gemini-1.5-flash"

    def __init__(self, settings_path: Optional[str] = None, *, model: Optional[str] = None):
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = Path(settings_path) if settings_path else self.project_root / "settings.json"
        self.settings = self._load_settings()

        provider_cfg = self.settings.get("providers", {}).get("gemini", {})

        # API-key based config (legacy Gemini API)
        self.api_key: Optional[str] = provider_cfg.get("api_key")

        # Vertex AI config
        self.service_account_file: Optional[str] = provider_cfg.get("service_account_file") or None
        self.vertex_project_id: Optional[str] = provider_cfg.get("vertex_project_id") or None
        self.vertex_location: str = provider_cfg.get("vertex_location") or "us-central1"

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

        # Use Vertex if a service account and project are configured; otherwise fall back to API key.
        self.use_vertex = bool(self.service_account_file and self.vertex_project_id)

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

        if self.use_vertex:
            return self._post_vertex(body)
        return self._post_api_key(body)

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

    def _post_api_key(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """Call the Gemini API using an API key and generativelanguage.googleapis.com."""
        if not self.api_key:
            raise ValueError(
                "Gemini API key is not configured. Please set it in the settings page, "
                "or configure a service account for Vertex Gemini."
            )

        self._log("Starting Gemini API-key request...")

        endpoint = self._build_api_key_endpoint()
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
            # Provide a clearer message when the selected model is not
            # available for the API-key based endpoint.
            self._log(f"HTTP Error: {response.text}")
            msg = f"Gemini request failed for model '{self.model}'."
            # Common cases: model not found / permission issues
            if response.status_code in (400, 403, 404):
                msg += (
                    " This model may not be available with the simple API key "
                    "endpoint. Try using a model explicitly supported by the "
                    "Gemini API, or configure Vertex Gemini with a service account."
                )
            raise RuntimeError(msg) from e

        return response.json()

    def _post_vertex(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """Call Vertex AI Gemini using a service account."""
        if not self.service_account_file or not self.vertex_project_id:
            raise ValueError(
                "Vertex Gemini is selected but service account file or project ID is missing. "
                "Please configure them in the settings page."
            )

        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import AuthorizedSession
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError(
                "google-auth is required for Vertex Gemini. Install it with "
                "'pip install google-auth google-auth-httplib2'."
            ) from exc

        self._log("Starting Vertex Gemini request...")

        endpoint = self._build_vertex_endpoint()
        self._log(f"Sending POST to {endpoint}")

        creds = service_account.Credentials.from_service_account_file(
            self.service_account_file,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        authed_session = AuthorizedSession(creds)

        try:
            response = authed_session.post(endpoint, json=body, timeout=TIMEOUT_SECONDS)
            self._log(f"Response received. Status: {response.status_code}")
        except requests.exceptions.Timeout as e:
            self._log(f"Vertex request TIMED OUT after {TIMEOUT_SECONDS} seconds: {e}")
            raise RuntimeError(f"Vertex Gemini request timed out after {TIMEOUT_SECONDS} seconds.") from e
        except Exception as e:
            self._log(f"Vertex request FAILED: {e}")
            raise

        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as e:
            self._log(f"HTTP Error: {response.text}")
            msg = (
                f"Vertex Gemini request failed for model '{self.model}' "
                f"in project '{self.vertex_project_id}' and location '{self.vertex_location}'."
            )
            raise RuntimeError(msg) from e

        return response.json()

    def _log(self, message: str):
        """Simple file logging."""
        with open("debug_gemini.log", "a", encoding="utf-8") as f:
            from datetime import datetime

            timestamp = datetime.now().isoformat()
            f.write(f"[{timestamp}] {message}\n")
            print(f"[{timestamp}] {message}")

    def _build_api_key_endpoint(self) -> str:
        """Build the Generative Language API endpoint for API-key usage."""
        model = self.model or self.DEFAULT_MODEL
        # Accept both plain IDs like "gemini-2.0-flash" and full IDs like "models/gemini-2.0-flash"
        if model.startswith("models/"):
            model_id = model.split("/", 1)[1]
        else:
            model_id = model

        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_id}:generateContent?key={self.api_key}"
        )

    def _build_vertex_endpoint(self) -> str:
        """Build the Vertex AI endpoint for Gemini models."""
        project_id = self.vertex_project_id
        location = self.vertex_location or "us-central1"
        model = self.model or self.DEFAULT_MODEL

        if not project_id:
            raise ValueError("Vertex project_id is not configured for Gemini provider.")

        # Allow users to specify the full publishers/... path or just the base model ID.
        if model.startswith("projects/"):
            model_path = model
        elif model.startswith("publishers/"):
            model_path = model
        elif model.startswith("models/"):
            model_path = f"publishers/google/{model}"
        else:
            model_path = f"publishers/google/models/{model}"

        return (
            f"https://{location}-aiplatform.googleapis.com/v1/"
            f"projects/{project_id}/locations/{location}/{model_path}:generateContent"
        )

