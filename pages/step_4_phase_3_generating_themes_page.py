import re
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import pandas as pd
from openpyxl import Workbook, load_workbook

from .base_step_page import BaseStepPage
from .table_widget import TableWidget


class Phase3GeneratingThemesFrame(BaseStepPage):
    def __init__(self, parent, *, app=None, excel_path: str | None = None):
        self.app = app
        self.excel_path = excel_path
        self.sheet_names = [
            "step_4_phase_3_generating_theme_part_1",
            "step_4_phase_3_generating_theme_part_2", 
            "step_4_phase_3_generating_theme_part_3"
        ]
        self.source_sheet_name = "step_3_phase_2_coding_coding_table"

        self.data = self._load_source_data()
        self.table_columns = self._infer_columns()
        self.data_rows: list[list[str]] = []

        self.response_format = "step_4_themes"

        self.data_tree: ttk.Treeview | None = None
        self.processed_text_widgets: list[tk.Text | None] = [None, None, None]
        self.processed_text_values = ["", "", ""]
        self.processed_tabs: list[tk.Frame | None] = [None, None, None]
        self.processed_notebook: ttk.Notebook | None = None

        super().__init__(
            parent,
            title="Phase 3 - Generating Themes",
            prompt_config_filename="configuration/step_4_phase_3_generating_themes.json",
            app=app,
            excel_path=excel_path,
            expect_table=False,
        )

        self._populate_data_table()
        self._load_existing_processed_sheets()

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
    # Tab content builders (Data / Processed data)
    # ------------------------------------------------------------------ #
    def _build_data_tab(self, data_tab: tk.Frame):
        self.data_tree = self._create_table(data_tab, self.table_columns, table_key="data")

    def _build_processed_tab(self, processed_tab: tk.Frame):
        self._build_processed_tab_notebook(processed_tab)

    def _build_processed_tab_notebook(self, parent):
        container = tk.Frame(parent, bg="#ffffff")
        container.pack(fill="both", expand=True, padx=4, pady=4)

        tk.Label(
            container,
            text="Processed Results - Three Part Theming Analysis",
            anchor="w",
            bg="#ffffff",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        # Create notebook for 3 parts
        self.processed_notebook = ttk.Notebook(container)
        self.processed_notebook.pack(fill="both", expand=True)

        # Create tabs for each part
        tab_titles = [
            "PART 1: GENERAL THEMING (ALL CODES)",
            "PART 2: YEAR-BASED THEMING", 
            "PART 3: YEAR-AND-DEPARTMENT THEMING"
        ]
        
        for i in range(3):
            tab = tk.Frame(self.processed_notebook, bg="#ffffff")
            self.processed_notebook.add(tab, text=tab_titles[i])
            self.processed_tabs[i] = tab
            self._build_processed_text_area(tab, i)

    def _build_processed_text_area(self, parent, part_index: int):
        text_frame = tk.Frame(parent, bg="#ffffff")
        text_frame.pack(fill="both", expand=True)

        text_widget = tk.Text(
            text_frame,
            wrap="word",
            state="disabled",
            bg="#ffffff",
            font=("Arial", 11),
        )
        text_widget.pack(side="left", fill="both", expand=True)

        text_widget.tag_configure("h1", font=("Arial", 16, "bold"))
        text_widget.tag_configure("h2", font=("Arial", 14, "bold"))
        text_widget.tag_configure("h3", font=("Arial", 12, "bold"))
        text_widget.tag_configure("bold", font=("Arial", 11, "bold"))
        text_widget.tag_configure("italic", font=("Arial", 11, "italic"))
        text_widget.tag_configure("code", font=("Courier New", 10), background="#f0f0f0")
        text_widget.tag_configure("bullet", lmargin1=25, lmargin2=45)

        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=text_widget.yview)
        scrollbar.pack(side="right", fill="y")
        text_widget.configure(yscrollcommand=scrollbar.set)

        self.processed_text_widgets[part_index] = text_widget

    def _create_table(self, parent, columns, table_key: str):
        table_frame = tk.Frame(parent, bg="#ffffff")
        table_frame.pack(fill="both", expand=True)

        search_var = tk.StringVar()

        search_frame = tk.Frame(table_frame, bg="#ffffff")
        search_frame.pack(fill="x", pady=(0, 6))

        tk.Label(search_frame, text="Search:", bg="#ffffff").pack(side="left")
        search_entry = tk.Entry(search_frame, textvariable=search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))

        tree = TableWidget(table_frame, columns=columns)
        self._configure_tree_columns(tree, columns)

        tree.tag_configure("oddrow", background="white")
        tree.tag_configure("evenrow", background="#f0f0f0")

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _on_search(*_):
            query = search_var.get().strip().lower()
            self._apply_search_filter(tree, self.data_rows, self.table_columns, query)

        search_var.trace_add("write", _on_search)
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

        self.data_rows.clear()

        if self.data.empty:
            return

        for index, row in self.data.iterrows():
            values = [str(row.get(col, "")) for col in self.table_columns]
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.data_tree.insert("", "end", values=values, tags=(tag,))
            self.data_rows.append(values)

    def _set_processed_text(self, text: str, part_index: int = 0):
        if part_index < 0 or part_index >= 3:
            return
        self.processed_text_values[part_index] = text
        if self.processed_text_widgets[part_index] is None:
            return
        self._render_markdown_text(text, part_index)

    def _handle_text_result(self, text: str):
        if self.reset_button:
            self.reset_button.config(state="normal")
        
        # Parse the text into three parts based on the section headers
        parts = self._parse_three_parts(text)
        
        for i in range(3):
            self._set_processed_text(parts[i], i)
            self._persist_processed_text(parts[i], i)
        
        self._notify_phase_ready()
    
    def _parse_three_parts(self, text: str) -> list[str]:
        """Parse the full text into three parts based on section headers."""
        parts = ["", "", ""]
        
        # Look for the three part headers
        lines = text.split('\n')
        current_part = -1
        
        for line in lines:
            # Check for part headers
            if "=== PART 1: GENERAL THEMING (ALL CODES) ===" in line:
                current_part = 0
                continue
            elif "=== PART 2: YEAR-BASED THEMING ===" in line:
                current_part = 1
                continue
            elif "=== PART 3: YEAR-AND-DEPARTMENT THEMING ===" in line:
                current_part = 2
                continue
            
            # Add line to current part if we're in a part
            if current_part >= 0:
                if parts[current_part]:
                    parts[current_part] += '\n'
                parts[current_part] += line
        
        # If no headers found, split text into three roughly equal parts
        if current_part == -1:
            lines_per_part = len(lines) // 3
            for i in range(3):
                start = i * lines_per_part
                end = (i + 1) * lines_per_part if i < 2 else len(lines)
                parts[i] = '\n'.join(lines[start:end])
        
        return parts

    # ------------------------------------------------------------------ #
    # Persistence helpers
    # ------------------------------------------------------------------ #
    def _persist_processed_text(self, text: str, part_index: int = 0):
        if not self.excel_path or part_index < 0 or part_index >= 3:
            return

        excel_path = Path(self.excel_path)
        sheet_name = self.sheet_names[part_index]

        try:
            if excel_path.exists():
                workbook = load_workbook(excel_path)
            else:
                workbook = Workbook()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Excel", f"Unable to open Excel file:\n{exc}")
            return

        if sheet_name in workbook.sheetnames:
            worksheet = workbook[sheet_name]
            worksheet.delete_rows(1, worksheet.max_row)
        else:
            if len(workbook.sheetnames) == 1 and workbook.active:
                worksheet = workbook.active
                worksheet.title = sheet_name
                worksheet.delete_rows(1, worksheet.max_row)
            else:
                worksheet = workbook.create_sheet(title=sheet_name)

        worksheet.cell(row=1, column=1, value=text)

        try:
            workbook.save(excel_path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Excel", f"Unable to save processed data:\n{exc}")
        finally:
            workbook.close()

    def _clear_processed_sheets(self):
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception:  # noqa: BLE001
            return

        for sheet_name in self.sheet_names:
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                worksheet.delete_rows(1, worksheet.max_row)
        
        try:
            workbook.save(excel_path)
        except Exception:  # noqa: BLE001
            pass
        workbook.close()

    def _load_existing_processed_sheets(self):
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception:  # noqa: BLE001
            return

        has_data = False
        for i in range(3):
            sheet_name = self.sheet_names[i]
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                existing_value = worksheet.cell(row=1, column=1).value
                if isinstance(existing_value, str) and existing_value.strip():
                    self._set_processed_text(existing_value, i)
                    has_data = True
        
        workbook.close()

        if has_data:
            if self.reset_button:
                self.reset_button.config(state="normal")
            self._notify_phase_ready()

    def _notify_phase_ready(self):
        if self.app:
            self.app.enable_phase_button("Phase 4- Reviewing Themes")

    def _notify_phase_reset(self):
        if self.app and hasattr(self.app, "disable_phase_button"):
            self.app.disable_phase_button("Phase 4- Reviewing Themes")

    # ------------------------------------------------------------------ #
    # Search helpers
    # ------------------------------------------------------------------ #
    def _apply_search_filter(self, tree: ttk.Treeview, rows: list[list[str]], columns: list[str], query: str):
        for row_id in tree.get_children():
            tree.delete(row_id)

        if not rows:
            return

        for index, row in enumerate(rows):
            if query:
                haystack = " ".join(row).lower()
                if query not in haystack:
                    continue
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            tree.insert("", "end", values=row, tags=(tag,))

    def _render_markdown_text(self, text: str, part_index: int = 0):
        if part_index < 0 or part_index >= 3:
            return
        widget = self.processed_text_widgets[part_index]
        if widget is None:
            return

        widget.configure(state="normal")
        widget.delete("1.0", "end")

        if not text.strip():
            widget.insert("end", "No processed content yet.\n")
            widget.configure(state="disabled")
            return

        in_code_block = False
        buffer_lines = text.splitlines()

        for raw_line in buffer_lines:
            line = raw_line.rstrip()
            stripped = line.strip()

            if stripped.startswith("```"):
                in_code_block = not in_code_block
                if not in_code_block:
                    widget.insert("end", "\n")
                continue

            if in_code_block:
                widget.insert("end", raw_line + "\n", ("code",))
                continue

            if stripped.startswith("### "):
                widget.insert("end", stripped[4:] + "\n", ("h3",))
            elif stripped.startswith("## "):
                widget.insert("end", stripped[3:] + "\n", ("h2",))
            elif stripped.startswith("# "):
                widget.insert("end", stripped[2:] + "\n", ("h1",))
            elif re.match(r"^(\d+)\.\s+", stripped):
                content = re.sub(r"^\d+\.\s+", "", stripped)
                widget.insert("end", f"• ", ("bullet",))
                self._insert_inline_segments(content, base_tags=("bullet",), part_index=part_index)
                widget.insert("end", "\n")
            elif stripped.startswith(("- ", "* ")):
                content = stripped[2:].strip()
                widget.insert("end", "• ", ("bullet",))
                self._insert_inline_segments(content, base_tags=("bullet",), part_index=part_index)
                widget.insert("end", "\n")
            elif not stripped:
                widget.insert("end", "\n")
            else:
                self._insert_inline_segments(line, part_index=part_index)
                widget.insert("end", "\n")

        widget.configure(state="disabled")

    def _insert_inline_segments(self, text: str, base_tags: tuple[str, ...] | None = None, part_index: int = 0):
        if part_index < 0 or part_index >= 3:
            return
        widget = self.processed_text_widgets[part_index]
        if widget is None:
            return

        pattern = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|_[^_]+_)")
        parts = pattern.split(text)

        for part in parts:
            if part is None or part == "":
                continue
            tags = list(base_tags or [])

            if part.startswith("`") and part.endswith("`"):
                widget.insert("end", part[1:-1], ("code", *tags))
            elif (part.startswith("**") and part.endswith("**")) or (part.startswith("__") and part.endswith("__")):
                widget.insert("end", part[2:-2], ("bold", *tags))
            elif (part.startswith("*") and part.endswith("*")) or (part.startswith("_") and part.endswith("_")):
                widget.insert("end", part[1:-1], ("italic", *tags))
            else:
                widget.insert("end", part, tuple(tags))

    def _reset_processed_data(self):
        for i in range(3):
            self._set_processed_text("", i)

        if self.reset_button:
            self.reset_button.config(state="disabled")
        self._clear_processed_sheets()
        self._clear_all_downstream_sheets()
        self._reset_downstream_ui()
        self._disable_downstream_buttons()

    def _clear_all_downstream_sheets(self):
        """Clear all downstream sheets when phase 3 is reset"""
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception:  # noqa: BLE001
            return

        sheets_to_clear = [
            "step_4_phase_3_generating_theme_part_1",
            "step_4_phase_3_generating_theme_part_2",
            "step_4_phase_3_generating_theme_part_3",
            "step_5_phase_4_reviewing_themes_part_1",
            "step_5_phase_4_reviewing_themes_part_2",
            "step_5_phase_4_reviewing_themes_part_3",
            "step_6_phase_5_defining_and_naming_themes",
            "step_7_phase_6_writing_up",
        ]

        for sheet_name in sheets_to_clear:
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                worksheet.delete_rows(1, worksheet.max_row)

        try:
            workbook.save(excel_path)
        except Exception:  # noqa: BLE001
            pass
        workbook.close()

    def _reset_downstream_ui(self):
        """Reset all downstream phase UIs if they exist in the app's page_panels"""
        if not self.app:
            return
        
        phase_pages = [
            "Phase 4- Reviewing Themes",
            "Phase 5- Defining and Naming Themes",
            "Phase 6- Writing Up",
        ]
        
        for phase_name in phase_pages:
            phase_page = self.app.page_panels.get(phase_name)
            if phase_page and hasattr(phase_page, "_reset_processed_data"):
                phase_page._reset_processed_data()

    def _disable_downstream_buttons(self):
        """Disable all downstream phase buttons"""
        if not self.app:
            return
        
        buttons_to_disable = [
            "Phase 4- Reviewing Themes",
            "Phase 5- Defining and Naming Themes",
            "Phase 6- Writing Up",
        ]
        
        for button_name in buttons_to_disable:
            if hasattr(self.app, "disable_phase_button"):
                self.app.disable_phase_button(button_name)






