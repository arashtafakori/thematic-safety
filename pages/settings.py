import json
import os
import shutil
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox


class SettingsFrame(tk.Frame):
    """Settings UI that lets the user configure Gemini/Vertex AI credentials."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff")

        self.project_root = Path(__file__).resolve().parent.parent
        self.settings_path = self.project_root / "settings.json"
        self.files_dir = self.project_root / "files"
        self.files_dir.mkdir(exist_ok=True)
        self.service_account_dest = self.files_dir / "google-service-account.json"

        self.settings = self._load_settings()
        self.project_id_var = tk.StringVar(value=self.settings.get("projectId", ""))
        self.location_var = tk.StringVar(value=self.settings.get("location", "us-central1"))
        self.gemini_model_var = tk.StringVar(value=self.settings.get("geminiModel", "gemini-3-pro-preview"))
        self.service_account_status = tk.StringVar(value=self._get_service_account_status())

        self._create_widgets()

    def _load_settings(self):
        """Return settings.json content or defaults if the file does not exist yet."""
        default_settings = {
            "projectId": "",
            "location": "us-central1",
            "geminiModel": "gemini-3-pro-preview",
            "serviceAccount": {
                "jsonPath": "./files/google-service-account.json"
            },
        }

        if not self.settings_path.exists():
            return default_settings

        try:
            with self.settings_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("Settings", "Unable to read settings.json. Using defaults.")
            return default_settings

        merged = {
            "projectId": data.get("projectId", default_settings["projectId"]),
            "location": data.get("location", default_settings["location"]),
            "geminiModel": data.get("geminiModel", default_settings["geminiModel"]),
            "serviceAccount": default_settings["serviceAccount"].copy(),
        }

        if isinstance(data.get("serviceAccount"), dict):
            merged["serviceAccount"].update(data["serviceAccount"])

        return merged

    def _create_widgets(self):
        """Create and arrange widgets in the settings frame."""
        tk.Label(
            self,
            text="Gemini / Vertex AI Settings",
            font=("Arial", 14, "bold"),
            bg="#ffffff",
        ).pack(pady=(10, 20))

        form_frame = tk.Frame(self, bg="#ffffff")
        form_frame.pack(fill="x", padx=20)

        # Project ID
        tk.Label(form_frame, text="Project ID", bg="#ffffff", anchor="w").grid(row=0, column=0, sticky="w")
        project_entry = tk.Entry(form_frame, textvariable=self.project_id_var)
        project_entry.grid(row=0, column=1, sticky="ew", padx=(10, 0))

        # Location
        tk.Label(form_frame, text="Location", bg="#ffffff", anchor="w").grid(row=1, column=0, sticky="w", pady=(10, 0))
        location_entry = tk.Entry(form_frame, textvariable=self.location_var)
        location_entry.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(10, 0))

        # Gemini model
        tk.Label(form_frame, text="Gemini model", bg="#ffffff", anchor="w").grid(
            row=2, column=0, sticky="w", pady=(10, 0)
        )
        gemini_model_entry = tk.Entry(form_frame, textvariable=self.gemini_model_var)
        gemini_model_entry.grid(row=2, column=1, sticky="ew", padx=(10, 0), pady=(10, 0))

        form_frame.columnconfigure(1, weight=1)

        # Service account upload
        file_frame = tk.Frame(self, bg="#ffffff")
        file_frame.pack(fill="x", padx=20, pady=(20, 10))

        tk.Label(file_frame, text="Google service account JSON", bg="#ffffff", anchor="w").grid(
            row=0, column=0, sticky="w"
        )
        tk.Button(
            file_frame,
            text="Select JSON file",
            command=self.select_service_account_file,
            bg="#4CAF50",
            fg="white",
        ).grid(row=0, column=1, padx=(10, 0))
        tk.Label(
            file_frame,
            textvariable=self.service_account_status,
            bg="#ffffff",
            fg="#555555",
            wraplength=320,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(5, 0))

        # Save button
        tk.Button(
            self,
            text="Save Settings",
            command=self.save_settings,
            bg="#2196F3",
            fg="white",
            font=("Arial", 11),
        ).pack(pady=20)

    def select_service_account_file(self):
        """Copy the selected service account JSON into the files directory."""
        file_path = filedialog.askopenfilename(
            title="Select Service Account JSON",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )

        if not file_path:
            return

        try:
            shutil.copyfile(file_path, self.service_account_dest)
            self.service_account_status.set(f"Copied to {self._relative_service_account_path()}")
            messagebox.showinfo("Settings", "Service account file saved.")
        except OSError as exc:
            messagebox.showerror("Settings", f"Unable to copy JSON file:\n{exc}")

    def save_settings(self):
        """Validate inputs and persist the settings."""
        project_id = self.project_id_var.get().strip()
        location = self.location_var.get().strip()
        gemini_model = self.gemini_model_var.get().strip()
        json_path = self._relative_service_account_path()

        if not project_id:
            messagebox.showwarning("Settings", "Project ID is required.")
            return

        if not location:
            messagebox.showwarning("Settings", "Location is required.")
            return

        if not gemini_model:
            messagebox.showwarning("Settings", "Gemini model is required.")
            return

        if not self.service_account_dest.exists():
            messagebox.showwarning(
                "Settings",
                "Please select and save a Google service account JSON file before saving settings.",
            )
            return

        data = {
            "projectId": project_id,
            "location": location,
            "geminiModel": gemini_model,
            "serviceAccount": {"jsonPath": json_path},
        }

        try:
            with self.settings_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            self.settings = data
            messagebox.showinfo("Settings", "Settings saved successfully.")
        except OSError as exc:
            messagebox.showerror("Settings", f"Unable to save settings:\n{exc}")

    def _relative_service_account_path(self):
        """Return the relative path written to settings.json."""
        # Store path relative to project root for portability
        return f"./{self.service_account_dest.relative_to(self.project_root).as_posix()}"

    def _get_service_account_status(self):
        """Human-friendly status string for the service account file."""
        if self.service_account_dest.exists():
            return f"Using {self._relative_service_account_path()}"
        return "No service account file selected yet."
