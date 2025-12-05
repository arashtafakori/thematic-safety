import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import pandas as pd
from openpyxl import Workbook, load_workbook

from .chat import ChatPanel
from .prompt import PromptTab


class Phase1FamiliarizationFrame(tk.Frame):
    def __init__(self, parent, *, app=None, excel_path: str | None = None):
        super().__init__(parent, bg="#ffffff")
        self.app = app
        self.excel_path = excel_path
        self.sheet_name = "step_2_phase_1_familiarization"
        self.source_sheet_name = "step_1_standard_raw_data"

        self.project_root = Path(__file__).resolve().parent.parent
        self.prompt_config_path = self.project_root / "step_2_phase_1_familiarization.json"
        self.prompt_data = self._load_prompt_data()

        self.data = self._load_source_data()
        self.table_columns = self._infer_columns()
        self.processed_columns = list(self.table_columns)

        self.data_tree: ttk.Treeview | None = None
        self.processed_tree: ttk.Treeview | None = None

        self.reset_button: tk.Button | None = None
        self.ai_button: tk.Button | None = None

        self.content_container: tk.Frame | None = None
        self.chat_panel: ChatPanel | None = None
        self.chat_visible = False
        self.chat_built = False

        self._create_widgets()
        self._populate_data_table()
        self._configure_initial_button_states()
        self._load_existing_processed_sheet()

    # ------------------------------------------------------------------ #
    # Data loading helpers
    # ------------------------------------------------------------------ #
    def _load_source_data(self) -> pd.DataFrame:
        default_columns = ["Column 1", "Column 2", "Column 3"]

        if not self.excel_path:
            return pd.DataFrame(columns=default_columns)

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return pd.DataFrame(columns=default_columns)

        try:
            workbook = load_workbook(excel_path)
        except Exception:  # noqa: BLE001
            return pd.DataFrame(columns=default_columns)

        if self.source_sheet_name not in workbook.sheetnames:
            workbook.close()
            return pd.DataFrame(columns=default_columns)

        worksheet = workbook[self.source_sheet_name]
        rows = list(worksheet.iter_rows(values_only=True))
        workbook.close()

        if not rows:
            return pd.DataFrame(columns=default_columns)

        header = rows[0]
        columns = [str(col) for col in header if col is not None]
        if not columns:
            return pd.DataFrame(columns=default_columns)

        data_rows = []
        for row in rows[1:]:
            if row is None:
                continue
            values = []
            for i in range(len(columns)):
                value = row[i] if i < len(row) else ""
                values.append("" if value is None else str(value))
            if any(cell for cell in values):
                data_rows.append(values)

        if not data_rows:
            return pd.DataFrame(columns=columns)

        return pd.DataFrame(data_rows, columns=columns)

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
            text="Phase 1 - Familiarization",
            font=("Arial", 14, "bold"),
            bg="#ffffff",
        ).pack(side="left")

        buttons_frame = tk.Frame(header, bg="#ffffff")
        buttons_frame.pack(side="right")

        self.reset_button = tk.Button(
            buttons_frame,
            text="Reset",
            command=self._reset_processed_data,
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

        self.data_tree = self._create_table(data_tab, self.table_columns)
        self.processed_tree = self._create_table(processed_tab, self.processed_columns)

        prompt_panel = PromptTab(prompt_tab, self.prompt_config_path, parent_frame=self)
        prompt_panel.pack(fill="both", expand=True)

    def _create_table(self, parent, columns):
        table_frame = tk.Frame(parent, bg="#ffffff")
        table_frame.pack(fill="both", expand=True)

        tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        self._configure_tree_columns(tree, columns)

        tree.tag_configure("oddrow", background="white")
        tree.tag_configure("evenrow", background="#f0f0f0")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tree

    def _configure_tree_columns(self, tree: ttk.Treeview, columns: list[str]):
        tree["columns"] = columns
        for column in columns:
            tree.heading(column, text=column)
            tree.column(column, anchor="w", width=150, stretch=True)

    # ------------------------------------------------------------------ #
    # Data helpers
    # ------------------------------------------------------------------ #
    def _infer_columns(self):
        if isinstance(self.data, pd.DataFrame) and list(self.data.columns):
            return [str(col) for col in self.data.columns]
        return ["Column 1", "Column 2", "Column 3"]

    def _populate_data_table(self):
        if self.data_tree is None or not isinstance(self.data, pd.DataFrame):
            return

        for row_id in self.data_tree.get_children():
            self.data_tree.delete(row_id)

        if self.data.empty:
            return

        for index, row in self.data.iterrows():
            values = [str(row.get(col, "")) for col in self.table_columns]
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.data_tree.insert("", "end", values=values, tags=(tag,))

    def _populate_processed_table(self, rows, columns=None):
        if self.processed_tree is None:
            return

        target_columns = columns or self.table_columns
        self.processed_columns = list(target_columns)
        self._configure_tree_columns(self.processed_tree, self.processed_columns)

        for row_id in self.processed_tree.get_children():
            self.processed_tree.delete(row_id)

        normalized_rows: list[list[str]] = []

        for index, values in enumerate(rows):
            if isinstance(values, dict):
                row_values = [str(values.get(col, "")) for col in self.processed_columns]
            else:
                row_values = [str(value) for value in values]
                if len(row_values) < len(self.processed_columns):
                    row_values.extend([""] * (len(self.processed_columns) - len(row_values)))
                elif len(row_values) > len(self.processed_columns):
                    row_values = row_values[: len(self.processed_columns)]
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.processed_tree.insert("", "end", values=row_values, tags=(tag,))
            normalized_rows.append(row_values)

        if normalized_rows:
            if self.reset_button:
                self.reset_button.config(state="normal")
            self._persist_processed_data(self.processed_columns, normalized_rows)
            self._notify_phase_ready()
        else:
            self._clear_processed_sheet()
            self._notify_phase_reset()

    # ------------------------------------------------------------------ #
    # Persistence helpers
    # ------------------------------------------------------------------ #
    def _persist_processed_data(self, columns: list[str], rows: list[list[str]]):
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        sheet_name = self.sheet_name

        try:
            if excel_path.exists():
                workbook = load_workbook(excel_path)
                is_new_workbook = False
            else:
                workbook = Workbook()
                is_new_workbook = True
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Excel", f"Unable to open Excel file:\n{exc}")
            return

        if sheet_name in workbook.sheetnames:
            worksheet = workbook[sheet_name]
            worksheet.delete_rows(1, worksheet.max_row)
        else:
            if is_new_workbook and len(workbook.sheetnames) == 1 and workbook.active:
                worksheet = workbook.active
                worksheet.title = sheet_name
                worksheet.delete_rows(1, worksheet.max_row)
            else:
                worksheet = workbook.create_sheet(title=sheet_name)

        worksheet.append([str(col) for col in columns])
        for row in rows:
            worksheet.append([str(value) for value in row])

        try:
            workbook.save(excel_path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Excel", f"Unable to save processed data:\n{exc}")
        finally:
            workbook.close()

    def _clear_processed_sheet(self):
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception:  # noqa: BLE001
            return

        sheet_name = self.sheet_name
        if sheet_name in workbook.sheetnames:
            worksheet = workbook[sheet_name]
            worksheet.delete_rows(1, worksheet.max_row)
            try:
                workbook.save(excel_path)
            except Exception:  # noqa: BLE001
                pass
        workbook.close()

    def _load_existing_processed_sheet(self):
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception:  # noqa: BLE001
            return

        sheet_name = self.sheet_name
        if sheet_name not in workbook.sheetnames:
            workbook.close()
            return

        worksheet = workbook[sheet_name]
        rows = list(worksheet.iter_rows(values_only=True))
        workbook.close()

        if not rows:
            return

        header = rows[0]
        columns = [str(col) for col in header if col is not None]
        if not columns:
            return

        data_rows: list[list[str]] = []
        for row in rows[1:]:
            if row is None:
                continue
            row_values = []
            for i in range(len(columns)):
                value = row[i] if i < len(row) else ""
                row_values.append("" if value is None else str(value))
            if any(cell for cell in row_values):
                data_rows.append(row_values)

        if data_rows:
            self._populate_processed_table(data_rows, columns)

    def _notify_phase_ready(self):
        if self.app:
            self.app.enable_phase_button("Phase 2- Coding")

    def _notify_phase_reset(self):
        if self.app and hasattr(self.app, "disable_phase_button"):
            self.app.disable_phase_button("Phase 2- Coding")

    # ------------------------------------------------------------------ #
    # Button state + actions
    # ------------------------------------------------------------------ #
    def _configure_initial_button_states(self):
        if self.reset_button:
            self.reset_button.config(state="disabled")

    def _reset_processed_data(self):
        if self.processed_tree is None:
            return

        for row_id in self.processed_tree.get_children():
            self.processed_tree.delete(row_id)

        if self.reset_button:
            self.reset_button.config(state="disabled")
        self._clear_processed_sheet()
        self._notify_phase_reset()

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

