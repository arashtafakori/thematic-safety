import json
from pathlib import Path
from typing import Any, Dict, Optional

import requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account


class GeminiService:
    """Lightweight wrapper around the Vertex AI Gemini REST API (Gemini 3 Pro Preview)."""

    SCOPE = ["https://www.googleapis.com/auth/cloud-platform"]
    DEFAULT_MODEL = "gemini-3-pro-preview"

    def __init__(self, settings_path: Optional[str] = None, *, model: Optional[str] = None):
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = Path(settings_path) if settings_path else self.project_root / "settings.json"
        self.settings = self._load_settings()
        self.model = model or self.settings.get("geminiModel") or self.DEFAULT_MODEL
        self.credentials = self._load_credentials()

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

        return self._post(body)

    # Internal helpers -----------------------------------------------------

    def _load_settings(self) -> Dict[str, Any]:
        if not self.settings_path.exists():
            raise FileNotFoundError(f"settings.json not found at {self.settings_path}")

        with self.settings_path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        data.setdefault("geminiModel", self.DEFAULT_MODEL)
        return data

    def _load_credentials(self):
        json_path = self._resolve_service_account_path()
        return service_account.Credentials.from_service_account_file(
            str(json_path),
            scopes=self.SCOPE,
        )

    def _resolve_service_account_path(self) -> Path:
        service_account_config = self.settings.get("serviceAccount") or {}
        json_path = service_account_config.get("jsonPath")
        if not json_path:
            raise ValueError("serviceAccount.jsonPath missing from settings.json.")

        path = Path(json_path)
        if not path.is_absolute():
            path = (self.project_root / path).resolve()
        return path

    def _post(self, body: Dict[str, Any]) -> Dict[str, Any]:
        self._log("Starting request process...")
        
        try:
            self._log("Refreshing access token...")
            token = self._get_access_token()
            self._log("Access token refreshed.")
        except Exception as e:
            self._log(f"FAILED to refresh token: {e}")
            raise e

        endpoint = self._build_endpoint()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        self._log(f"Sending POST to {endpoint}")
        # self._log(f"Body: {json.dumps(body)}") # Uncomment to log body (careful with privacy)

        try:
            response = requests.post(endpoint, headers=headers, json=body, timeout=60)
            self._log(f"Response received. Status: {response.status_code}")
        except Exception as e:
            self._log(f"Request FAILED: {e}")
            raise e
        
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

    def _get_access_token(self) -> str:
        request = Request()
        self.credentials.refresh(request)
        return self.credentials.token

    def _build_endpoint(self) -> str:
        project_id = self.settings.get("projectId")
        location = self.settings.get("location", "us-central1")

        if not project_id:
            raise ValueError("projectId is missing from settings.json.")

        model = self.model or self.DEFAULT_MODEL
        return (
            f"https://{location}-aiplatform.googleapis.com/v1/projects/"
            f"{project_id}/locations/{location}/publishers/google/models/{model}:generateContent"
        )

