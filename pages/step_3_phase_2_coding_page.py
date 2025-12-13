import json
import re
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import pandas as pd
from openpyxl import Workbook, load_workbook

from .base_step_page import BaseStepPage


class Phase2CodingFrame(BaseStepPage):
    def __init__(self, parent, *, app=None, excel_path: str | None = None):
        self.app = app
        self.excel_path = excel_path
        self.sheet_name_text = "step_3_phase_2_coding_text"
        self.sheet_name_table = "step_3_phase_2_coding_data_table"
        self.source_sheet_name = "step_1_standard_raw_data"

        self.data = self._load_source_data()
        self.table_columns = self._infer_columns()
        self.data_rows: list[list[str]] = []

        self.response_format = "explanation_and_table"

        # Widgets and data for the 'Processed data' tab
        self.data_tree: ttk.Treeview | None = None
        self.processed_text_widget: tk.Text | None = None
        self.processed_text_value = ""
        self.processed_tree: ttk.Treeview | None = None
        self.processed_columns: list[str] = []
        self.processed_rows: list[list[str]] = []

        super().__init__(
            parent,
            title="Phase 2 - Coding",
            prompt_config_filename="step_3_phase_2_coding.json",
            app=app,
            excel_path=excel_path,
            expect_table=False,  # The root of the response is a JSON object, not a table
        )

        self._populate_data_table()
        self._load_existing_processed_sheets()

    # ------------------------------------------------------------------ #
    # Data loading helpers
    # ------------------------------------------------------------------ #
    def _load_source_data(self) -> pd.DataFrame:
        # This is the same as in Phase 1
        default_columns = ["Column 1", "Column 2", "Column 3"]
        if not self.excel_path:
            return pd.DataFrame(columns=default_columns)
        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return pd.DataFrame(columns=default_columns)
        try:
            workbook = load_workbook(excel_path)
        except Exception:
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
        data_rows = [
            [("" if value is None else str(value)) for i, value in enumerate(row) if i < len(columns)]
            for row in rows[1:]
            if row and any(cell for cell in row)
        ]
        return pd.DataFrame(data_rows, columns=columns)

    # ------------------------------------------------------------------ #
    # UI builders
    # ------------------------------------------------------------------ #
    def _build_data_tab(self, data_tab: tk.Frame):
        self.data_tree = self._create_table(data_tab, self.table_columns, "data")

    def _build_processed_tab(self, processed_tab: tk.Frame):
        # Create a top frame for the text explanation
        text_container = tk.Frame(processed_tab, bg="#ffffff")
        text_container.pack(fill="x", expand=False, padx=4, pady=4)
        tk.Label(
            text_container,
            text="Explanation (Markdown Preview)",
            anchor="w",
            bg="#ffffff",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        self.processed_text_widget = self._build_processed_text_area(text_container)
        self.processed_text_widget.pack(fill="x", expand=False)
        
        # Create a bottom frame for the data table
        table_container = tk.Frame(processed_tab, bg="#ffffff")
        table_container.pack(fill="both", expand=True, padx=4, pady=(10, 4))
        tk.Label(
            table_container,
            text="Coding Table",
            anchor="w",
            bg="#ffffff",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        self.processed_tree = self._create_table(table_container, self.processed_columns, "processed")

    def _create_table(self, parent, columns, table_key: str):
        table_frame = tk.Frame(parent, bg="#ffffff")
        table_frame.pack(fill="both", expand=True)
        search_var = tk.StringVar()
        search_frame = tk.Frame(table_frame, bg="#ffffff")
        search_frame.pack(fill="x", pady=(0, 6))
        tk.Label(search_frame, text="Search:", bg="#ffffff").pack(side="left")
        search_entry = tk.Entry(search_frame, textvariable=search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))
        tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        self._configure_tree_columns(tree, columns)
        tree.tag_configure("oddrow", background="white")
        tree.tag_configure("evenrow", background="#f0f0f0")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _on_search(*_):
            query = search_var.get().strip().lower()
            rows = self.data_rows if table_key == "data" else self.processed_rows
            cols = self.table_columns if table_key == "data" else self.processed_columns
            self._apply_search_filter(tree, rows, cols, query)

        search_var.trace_add("write", _on_search)
        return tree

    def _build_processed_text_area(self, parent) -> tk.Text:
        text_frame = tk.Frame(parent, bg="#ffffff")
        text_frame.pack(fill="x", expand=True)
        text_widget = tk.Text(text_frame, wrap="word", state="disabled", bg="#f0f0f0", font=("Arial", 11), height=8)
        text_widget.pack(side="left", fill="x", expand=True)
        text_widget.tag_configure("h1", font=("Arial", 16, "bold"))
        text_widget.tag_configure("h2", font=("Arial", 14, "bold"))
        text_widget.tag_configure("h3", font=("Arial", 12, "bold"))
        text_widget.tag_configure("bold", font=("Arial", 11, "bold"))
        text_widget.tag_configure("italic", font=("Arial", 11, "italic"))
        text_widget.tag_configure("code", font=("Courier New", 10), background="#e0e0e0")
        text_widget.tag_configure("bullet", lmargin1=25, lmargin2=45)
        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=text_widget.yview)
        scrollbar.pack(side="right", fill="y")
        text_widget.configure(yscrollcommand=scrollbar.set)
        return text_widget

    def _configure_tree_columns(self, tree: ttk.Treeview, columns: list[str]):
        if not tree: return
        tree["columns"] = columns
        for column in columns:
            tree.heading(column, text=column)
            tree.column(column, anchor="w", width=150, stretch=True)

    # ------------------------------------------------------------------ #
    # Data population and handling
    # ------------------------------------------------------------------ #
    def _infer_columns(self):
        return [str(col) for col in self.data.columns] if isinstance(self.data, pd.DataFrame) and list(self.data.columns) else ["Column 1", "Column 2", "Column 3"]

    def _populate_data_table(self):
        if not self.data_tree or not isinstance(self.data, pd.DataFrame) or self.data.empty: return
        for row_id in self.data_tree.get_children(): self.data_tree.delete(row_id)
        self.data_rows.clear()
        for index, row in self.data.iterrows():
            values = [str(row.get(col, "")) for col in self.table_columns]
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.data_tree.insert("", "end", values=values, tags=(tag,))
            self.data_rows.append(values)

    def _populate_processed_table(self, rows, columns):
        if not self.processed_tree: return
        self.processed_columns = list(columns)
        self._configure_tree_columns(self.processed_tree, self.processed_columns)
        for row_id in self.processed_tree.get_children(): self.processed_tree.delete(row_id)
        normalized_rows = []
        for index, values in enumerate(rows):
            row_values = [str(value) for value in values]
            if len(row_values) < len(columns): row_values.extend([""] * (len(columns) - len(row_values)))
            elif len(row_values) > len(columns): row_values = row_values[:len(columns)]
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.processed_tree.insert("", "end", values=row_values, tags=(tag,))
            normalized_rows.append(row_values)
        self.processed_rows = normalized_rows

    def _set_processed_text(self, text: str):
        self.processed_text_value = text
        if self.processed_text_widget:
            self._render_markdown_text(text)

    def _handle_text_result(self, text: str):
        try:
            # The AI is expected to return a JSON string with 'explanation' and 'coding_table'
            response_data = json.loads(text)
            explanation = response_data.get("explanation", "No explanation provided.")
            table_data = response_data.get("coding_table", {})
            columns = table_data.get("columns", [])
            rows = table_data.get("rows", [])

            self._set_processed_text(explanation)
            self._populate_processed_table(rows, columns)

            self._persist_processed_text(explanation)
            self._persist_processed_table(columns, rows)
            
            if self.reset_button: self.reset_button.config(state="normal")
            self._notify_phase_ready()
        except (json.JSONDecodeError, AttributeError) as e:
            messagebox.showerror("Processing Error", f"Failed to parse AI response. Expected JSON with 'explanation' and 'coding_table'.\n\nError: {e}")
            self._notify_phase_reset()
    
    # ------------------------------------------------------------------ #
    # Persistence
    # ------------------------------------------------------------------ #
    def _persist_processed_text(self, text: str):
        self._persist_to_sheet(self.sheet_name_text, [[text]])

    def _persist_processed_table(self, columns: list[str], rows: list[list[str]]):
        self._persist_to_sheet(self.sheet_name_table, [columns, *rows])

    def _persist_to_sheet(self, sheet_name: str, data: list):
        if not self.excel_path: return
        try:
            workbook = load_workbook(self.excel_path) if Path(self.excel_path).exists() else Workbook()
            if sheet_name in workbook.sheetnames:
                ws = workbook[sheet_name]
                ws.delete_rows(1, ws.max_row)
            else:
                ws = workbook.create_sheet(title=sheet_name)
            for row in data:
                ws.append(row)
            workbook.save(self.excel_path)
        except Exception as e:
            messagebox.showerror("Excel Error", f"Unable to save to sheet '{sheet_name}'.\n{e}")
        finally:
            if 'workbook' in locals() and workbook: workbook.close()

    def _clear_processed_sheets(self):
        self._persist_to_sheet(self.sheet_name_text, [])
        self._persist_to_sheet(self.sheet_name_table, [])

    def _load_existing_processed_sheets(self):
        # Load text
        text_content = self._load_from_sheet(self.sheet_name_text)
        if text_content and text_content[0]:
            self._set_processed_text(text_content[0][0])
        # Load table
        table_content = self._load_from_sheet(self.sheet_name_table)
        if table_content and len(table_content) > 1:
            columns = table_content[0]
            rows = table_content[1:]
            self._populate_processed_table(rows, columns)

        if text_content or table_content:
            if self.reset_button: self.reset_button.config(state="normal")
            self._notify_phase_ready()

    def _load_from_sheet(self, sheet_name: str) -> list:
        if not self.excel_path or not Path(self.excel_path).exists(): return []
        try:
            workbook = load_workbook(self.excel_path)
            if sheet_name not in workbook.sheetnames: return []
            ws = workbook[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            return rows
        except Exception:
            return []
        finally:
            if 'workbook' in locals() and workbook: workbook.close()
    
    # ------------------------------------------------------------------ #
    # State management and notifications
    # ------------------------------------------------------------------ #
    def _notify_phase_ready(self):
        if self.app: self.app.enable_phase_button("Phase 3- Generating Themes")

    def _notify_phase_reset(self):
        if self.app: self.app.disable_phase_button("Phase 3- Generating Themes")

    def _reset_processed_data(self):
        self._set_processed_text("")
        self._populate_processed_table([], [])
        if self.reset_button: self.reset_button.config(state="disabled")
        self._clear_processed_sheets()
        self._notify_phase_reset()
        # Downstream logic if any
        # self._clear_all_downstream_sheets()
        # self._reset_downstream_ui()
        # self._disable_downstream_buttons()

    # ------------------------------------------------------------------ #
    # UI Helpers (Search, Markdown rendering)
    # ------------------------------------------------------------------ #
    def _apply_search_filter(self, tree: ttk.Treeview, rows: list[list[str]], columns: list[str], query: str):
        for row_id in tree.get_children(): tree.delete(row_id)
        if not rows: return
        for index, row in enumerate(rows):
            if query and query not in " ".join(row).lower(): continue
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            tree.insert("", "end", values=row, tags=(tag,))

    def _render_markdown_text(self, text: str):
        widget = self.processed_text_widget
        if not widget: return
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        if not text.strip():
            widget.insert("end", "No processed content yet.\n")
            widget.configure(state="disabled")
            return
        
        # Simplified markdown rendering logic
        for line in text.splitlines():
            tags = []
            if line.startswith("### "):
                line, tags = line[4:], ["h3"]
            elif line.startswith("## "):
                line, tags = line[3:], ["h2"]
            elif line.startswith("# "):
                line, tags = line[2:], ["h1"]
            elif line.strip().startswith(("* ", "- ")):
                line, tags = "• " + line.strip()[2:], ["bullet"]
            
            widget.insert("end", line + "\n", tuple(tags))
        
        widget.configure(state="disabled")
