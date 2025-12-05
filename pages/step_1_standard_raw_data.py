import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from .chat import ChatPanel
from .prompt_editor import PromptEditor


class RawDataFrame(tk.Frame):
    def __init__(self, parent, data):
        super().__init__(parent, bg="#ffffff")
        self.data = data
        self.project_root = Path(__file__).resolve().parent.parent
        self.prompt_config_path = self.project_root / "step_1_standard_raw_data.json"
        self.prompt_data = self._load_prompt_data()

        self.data_tree: ttk.Treeview | None = None
        self.processed_tree: ttk.Treeview | None = None
        self.table_columns = self._infer_columns()

        self.prompt_button: tk.Button | None = None
        self.run_button: tk.Button | None = None
        self.reset_button: tk.Button | None = None
        self.next_button: tk.Button | None = None
        self.ai_button: tk.Button | None = None

        self.content_container: tk.Frame | None = None
        self.chat_panel: ChatPanel | None = None
        self.chat_visible = False
        self.chat_built = False

        self._create_widgets()
        self._populate_data_table()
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
            text="Standard raw data",
            font=("Arial", 14, "bold"),
            bg="#ffffff",
        ).pack(side="left")

        buttons_frame = tk.Frame(header, bg="#ffffff")
        buttons_frame.pack(side="right")

        self.prompt_button = tk.Button(
            buttons_frame,
            text="Prompt",
            command=self._open_prompt_editor,
            bg="#673AB7",
            fg="white",
            padx=10,
        )
        self.prompt_button.pack(side="left", padx=(0, 8))

        self.run_button = tk.Button(
            buttons_frame,
            text="Run",
            command=self._run_processing,
            bg="#4CAF50",
            fg="white",
            padx=10,
        )
        self.run_button.pack(side="left", padx=(0, 8))

        self.reset_button = tk.Button(
            buttons_frame,
            text="Reset",
            command=self._reset_processed_data,
            bg="#FF9800",
            fg="white",
            padx=10,
        )
        self.reset_button.pack(side="left", padx=(0, 8))

        self.next_button = tk.Button(
            buttons_frame,
            text="Go to the next step",
            command=self._go_to_next_step,
            bg="#2196F3",
            fg="white",
            padx=10,
        )
        self.next_button.pack(side="left")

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
        processed_tab = tk.Frame(notebook, bg="#ffffff")

        notebook.add(data_tab, text="Data")
        notebook.add(processed_tab, text="Processed data")

        self.data_tree = self._create_table(data_tab)
        self.processed_tree = self._create_table(processed_tab)

    def _create_table(self, parent):
        table_frame = tk.Frame(parent, bg="#ffffff")
        table_frame.pack(fill="both", expand=True)

        tree = ttk.Treeview(table_frame, columns=self.table_columns, show="headings")
        for column in self.table_columns:
            tree.heading(column, text=column)
            if column == "Year":
                tree.column(column, anchor="w", width=50, stretch=False)
            elif column == "Department":
                tree.column(column, anchor="w", width=100, stretch=False)
            else:  # For "Quote" and any other columns
                tree.column(column, anchor="w", width=150, stretch=True)

        # Configure alternating row colors
        tree.tag_configure("oddrow", background="white")
        tree.tag_configure("evenrow", background="#f0f0f0")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tree

    # ------------------------------------------------------------------ #
    # Data helpers
    # ------------------------------------------------------------------ #
    def _infer_columns(self):
        if self.data is not None and list(self.data.columns):
            return [str(col) for col in self.data.columns]
        return ["Column 1", "Column 2", "Column 3"]

    def _populate_data_table(self):
        if self.data is None or self.data_tree is None:
            return

        for row_id in self.data_tree.get_children():
            self.data_tree.delete(row_id)

        for index, row in self.data.iterrows():
            values = [str(row.get(col, "")) for col in self.table_columns]
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.data_tree.insert("", "end", values=values, tags=(tag,))

    def _populate_processed_table(self, rows):
        if self.processed_tree is None:
            return

        for row_id in self.processed_tree.get_children():
            self.processed_tree.delete(row_id)

        for index, values in enumerate(rows):
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.processed_tree.insert("", "end", values=values, tags=(tag,))

    # ------------------------------------------------------------------ #
    # Button state + actions
    # ------------------------------------------------------------------ #
    def _configure_initial_button_states(self):
        if self.prompt_button:
            self.prompt_button.config(state="normal")
        if self.run_button:
            self.run_button.config(state="normal")
        if self.reset_button:
            self.reset_button.config(state="disabled")
        if self.next_button:
            self.next_button.config(state="disabled")

    def _open_prompt_editor(self):
        PromptEditor(self, self.prompt_config_path)
        self.prompt_data = self._load_prompt_data()

    def _run_processing(self):
        if self.data is None:
            return

        processed_rows = [
            [str(row.get(col, "")) for col in self.table_columns]
            for _, row in self.data.iterrows()
        ]
        self._populate_processed_table(processed_rows)

        if self.run_button:
            self.run_button.config(state="disabled")
        if self.reset_button:
            self.reset_button.config(state="normal")
        if self.next_button:
            self.next_button.config(state="normal")

    def _reset_processed_data(self):
        if self.processed_tree is None:
            return

        for row_id in self.processed_tree.get_children():
            self.processed_tree.delete(row_id)

        if self.run_button:
            self.run_button.config(state="normal")
        if self.reset_button:
            self.reset_button.config(state="disabled")
        if self.next_button:
            self.next_button.config(state="disabled")

    def _go_to_next_step(self):
        messagebox.showinfo(
            "Next step",
            "Next step workflow is not implemented yet.",
        )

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
