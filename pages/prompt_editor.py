import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox


class PromptEditor(tk.Toplevel):
    """Simple editor window for editing the Step 1 prompt."""

    def __init__(self, parent, config_path: Path):
        super().__init__(parent)
        self.title("Prompt Editor")

        # Set a minimum size and make the window resizable only vertically
        self.minsize(500, 400)
        self.resizable(False, True)

        self.transient(parent)
        self.grab_set()

        self.config_path = Path(config_path)

        self.prompt_text = tk.Text(self, wrap="word")
        self.prompt_text.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        button_frame = tk.Frame(self)
        button_frame.pack(fill="x", padx=10, pady=10)

        tk.Button(
            button_frame,
            text="Save",
            command=self._save_prompt,
            bg="#4CAF50",
            fg="white",
        ).pack(side="right", padx=(0, 8))

        tk.Button(
            button_frame,
            text="Close",
            command=self.destroy,
        ).pack(side="right")

        self._load_prompt()

        # Center the window on the main application window
        self.update_idletasks()
        width = 500
        height = self.winfo_height()
        if height < 400:
            height = 400

        main_app_window = self.winfo_toplevel()
        x = main_app_window.winfo_x() + (main_app_window.winfo_width() // 2) - (width // 2)
        y = main_app_window.winfo_y() + (main_app_window.winfo_height() // 2) - (height // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _load_prompt(self):
        prompt = ""
        if self.config_path.exists():
            try:
                with self.config_path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                    prompt = data.get("prompt", "")
            except (json.JSONDecodeError, OSError):
                prompt = ""

        self.prompt_text.delete("1.0", "end")
        self.prompt_text.insert("1.0", prompt)

    def _save_prompt(self):
        prompt = self.prompt_text.get("1.0", "end-1c")
        data = {"prompt": prompt}

        try:
            with self.config_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            messagebox.showinfo("Prompt Editor", "Prompt saved successfully.")
        except OSError as exc:
            messagebox.showerror("Prompt Editor", f"Unable to save prompt:\n{exc}")


