from __future__ import annotations

import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from .chat_widget import ChatPanel
from .prompt_widget import PromptTab


class BaseStepPage(tk.Frame):
    """
    Base frame for step pages with:
    - Header (title + Reset + AI Agent buttons)
    - 3-tab Notebook (Data / Run the prompt / Processed data)
    - Embedded PromptTab wired to operate on this frame's data/processed views

    Subclasses must implement:
    - _reset_processed_data()
    - _build_data_tab(data_tab: tk.Frame)
    - _build_processed_tab(processed_tab: tk.Frame)
    And provide any data/processed attributes that PromptTab expects
    (e.g. table_columns, data, data_tree, and either _populate_processed_table
    or _handle_text_result).
    """

    def __init__(
        self,
        parent,
        *,
        title: str,
        prompt_config_filename: str,
        app=None,
        excel_path: str | None = None,
        expect_table: bool = True,
    ):
        super().__init__(parent, bg="#ffffff")

        self.app = app
        self.excel_path = excel_path
        self.title_text = title
        self.expect_table = expect_table

        self.project_root = Path(__file__).resolve().parent.parent
        self.prompt_config_path = self.project_root / prompt_config_filename
        self.prompt_data = self._load_prompt_data()

        self.reset_button: tk.Button | None = None
        self.ai_button: tk.Button | None = None

        self.content_container: tk.Frame | None = None
        self.chat_panel: ChatPanel | None = None
        self.chat_visible = False
        self.chat_built = False

        self._create_widgets()
        self._configure_initial_button_states()

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #
    def _create_widgets(self):
        self._build_header()
        self._build_main_content()

    def _build_header(self):
        header = tk.Frame(self, bg="#ffffff")
        header.pack(fill="x", padx=10, pady=(10, 0))

        tk.Label(
            header,
            text=self.title_text,
            font=("Arial", 14, "bold"),
            bg="#ffffff",
        ).pack(side="left")

        buttons_frame = tk.Frame(header, bg="#ffffff")
        buttons_frame.pack(side="right")

        # Subclasses must provide _reset_processed_data
        self.reset_button = tk.Button(
            buttons_frame,
            text="Reset",
            command=self._reset_processed_data,  # type: ignore[attr-defined]
            bg="#FF9800",
            fg="white",
            padx=10,
        )
        self.reset_button.pack(side="left", padx=(0, 8))

        self.ai_button = tk.Button(
            buttons_frame,
            text="AI Agent",
            command=self.toggle_chat_panel,
            bg="#9C27B0",
            fg="white",
            padx=10,
        )
        self.ai_button.pack(side="left", padx=(8, 0))

    def _build_main_content(self):
        self.content_container = tk.Frame(self, bg="#ffffff")
        self.content_container.pack(fill="both", expand=True, padx=10, pady=10)

        notebooks_wrapper = tk.Frame(self.content_container, bg="#ffffff")
        notebooks_wrapper.pack(side="left", fill="both", expand=True)

        notebook = ttk.Notebook(notebooks_wrapper)
        notebook.pack(fill="both", expand=True)

        data_tab = tk.Frame(notebook, bg="#ffffff")
        prompt_tab = tk.Frame(notebook, bg="#ffffff")
        processed_tab = tk.Frame(notebook, bg="#ffffff")

        notebook.add(data_tab, text="Data")
        notebook.add(prompt_tab, text="Run the prompt")
        notebook.add(processed_tab, text="Processed data")

        self._build_data_tab(data_tab)
        self._build_prompt_tab(prompt_tab)
        self._build_processed_tab(processed_tab)

    def _build_prompt_tab(self, parent: tk.Frame):
        """
        Default implementation for the middle tab: embeds a PromptTab wired
        to this frame as the parent_frame so it can read the Data tab content
        and write into the Processed data tab.
        """
        prompt_panel = PromptTab(
            parent,
            self.prompt_config_path,
            parent_frame=self,
            expect_table=self.expect_table,
        )
        prompt_panel.pack(fill="both", expand=True)

    # These must be implemented by subclasses to render the first/last tabs.
    def _build_data_tab(self, data_tab: tk.Frame):
        raise NotImplementedError

    def _build_processed_tab(self, processed_tab: tk.Frame):
        raise NotImplementedError

    # ------------------------------------------------------------------ #
    # Button state
    # ------------------------------------------------------------------ #
    def _configure_initial_button_states(self):
        if self.reset_button:
            self.reset_button.config(state="disabled")

    # ------------------------------------------------------------------ #
    # Chat panel
    # ------------------------------------------------------------------ #
    def toggle_chat_panel(self):
        if self.content_container is None:
            return

        if self.chat_visible:
            if self.chat_panel is not None:
                self.chat_panel.pack_forget()
            if self.ai_button:
                self.ai_button.config(text="AI Agent")
            self.chat_visible = False
            return

        if not self.chat_built:
            self._build_chat_panel()

        if self.chat_panel is not None:
            self.chat_panel.pack(side="right", fill="y", padx=(10, 0))

        if self.ai_button:
            self.ai_button.config(text="Close AI Agent")
        self.chat_visible = True

    def _build_chat_panel(self):
        if self.content_container is None:
            return
        if self.chat_panel is None:
            self.chat_panel = ChatPanel(self.content_container)
        self.chat_built = True

    # ------------------------------------------------------------------ #
    # Prompt persistence
    # ------------------------------------------------------------------ #
    def _load_prompt_data(self):
        if not self.prompt_config_path.exists():
            return {"prompt": ""}

        try:
            with self.prompt_config_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            return {"prompt": ""}

        if not isinstance(data, dict):
            return {"prompt": ""}
        return data


