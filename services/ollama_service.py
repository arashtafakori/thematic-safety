import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests


TIMEOUT_SECONDS = 120  # Ollama can be slower for large models


class OllamaService:
    """Lightweight wrapper around the Ollama local API."""

    DEFAULT_HOST = "http://localhost:11434"
    DEFAULT_MODEL = "llama2"

    def __init__(self, settings_path: Optional[str] = None, *, model: Optional[str] = None):
        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = Path(settings_path) if settings_path else self.project_root / "configuration" / "settings.json"
        self.settings = self._load_settings()

        provider_cfg = self.settings.get("providers", {}).get("ollama", {})
        self.host: str = provider_cfg.get("host", self.DEFAULT_HOST)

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
        Send a prompt to Ollama and return the response in OpenAI-compatible format.

        system_prompt can be used to set a system message that instructs the AI's behavior.
        extra_payload can be used to pass additional parameters supported by Ollama,
        such as temperature, num_predict, etc.
        """
        if not prompt:
            raise ValueError("Prompt is required.")

        messages = []

        # Add system message if provided
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        # Add user message
        messages.append({"role": "user", "content": prompt})

        body: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,  # We want the full response at once
            "options": {
                "temperature": 0.2
            }
        }

        if extra_payload:
            if "options" in extra_payload:
                body["options"].update(extra_payload.pop("options"))
            body.update(extra_payload)

        return self._post_chat(body)

    @classmethod
    def get_running_models(cls, host: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get list of currently running models from Ollama.
        Returns a list of dicts with model info.
        """
        host = host or cls.DEFAULT_HOST
        endpoint = f"{host}/api/ps"

        try:
            response = requests.get(endpoint, timeout=10)
            response.raise_for_status()
            data = response.json()
            return data.get("models", [])
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Failed to get running models from Ollama: {e}") from e

    @classmethod
    def get_local_models(cls, host: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get list of all locally available models from Ollama.
        Returns a list of dicts with model info.
        """
        host = host or cls.DEFAULT_HOST
        endpoint = f"{host}/api/tags"

        try:
            response = requests.get(endpoint, timeout=10)
            response.raise_for_status()
            data = response.json()
            return data.get("models", [])
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Failed to get local models from Ollama: {e}") from e

    @classmethod
    def is_available(cls, host: Optional[str] = None) -> bool:
        """Check if Ollama is running and accessible."""
        host = host or cls.DEFAULT_HOST
        try:
            response = requests.get(f"{host}/api/tags", timeout=5)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

    # Internal helpers -----------------------------------------------------

    def _load_settings(self) -> Dict[str, Any]:
        if not self.settings_path.exists():
            return {"providers": {"ollama": {"host": self.DEFAULT_HOST, "models": [], "selected_model": ""}}}

        try:
            with self.settings_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            return {"providers": {"ollama": {"host": self.DEFAULT_HOST, "models": [], "selected_model": ""}}}

        if "providers" not in data:
            data["providers"] = {}

        if "ollama" not in data["providers"]:
            data["providers"]["ollama"] = {"host": self.DEFAULT_HOST, "models": [], "selected_model": ""}

        return data

    def _post_chat(self, body: Dict[str, Any]) -> Dict[str, Any]:
        self._log("Starting Ollama request...")

        endpoint = f"{self.host}/api/chat"

        self._log(f"Sending POST to {endpoint} with model {self.model}")

        try:
            response = requests.post(endpoint, json=body, timeout=TIMEOUT_SECONDS)
            self._log(f"Response received. Status: {response.status_code}")
        except requests.exceptions.Timeout as e:
            self._log(f"Request TIMED OUT after {TIMEOUT_SECONDS} seconds: {e}")
            raise RuntimeError(f"Ollama request timed out after {TIMEOUT_SECONDS} seconds.") from e
        except requests.exceptions.ConnectionError as e:
            self._log(f"Connection error: {e}")
            raise RuntimeError(
                "Cannot connect to Ollama. Make sure Ollama is running (run 'ollama serve' in terminal)."
            ) from e
        except Exception as e:
            self._log(f"Request FAILED: {e}")
            raise

        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as e:
            self._log(f"HTTP Error: {response.text}")
            raise RuntimeError(f"Ollama API error: {response.text}") from e

        # Convert Ollama response to OpenAI-compatible format
        ollama_response = response.json()
        return self._convert_to_openai_format(ollama_response)

    def _convert_to_openai_format(self, ollama_response: Dict[str, Any]) -> Dict[str, Any]:
        """Convert Ollama response format to OpenAI-compatible format."""
        message = ollama_response.get("message", {})
        content = message.get("content", "")

        return {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": content,
                    },
                    "finish_reason": "stop",
                }
            ],
            "model": ollama_response.get("model", self.model),
        }

    def _log(self, message: str):
        """Simple file logging."""
        try:
            with open("debug_ollama.log", "a", encoding="utf-8") as f:
                from datetime import datetime

                timestamp = datetime.now().isoformat()
                f.write(f"[{timestamp}] {message}\n")
                print(f"[{timestamp}] {message}")
        except Exception:
            pass  # Don't let logging errors break the service






