import json
import re
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import pandas as pd
from openpyxl import Workbook, load_workbook

from .base_step_page import BaseStepPage
from .table_widget import TableWidget
from .prompt_widget import PromptTab, BatchPromptTab


class Phase2CodingFrame(BaseStepPage):
    def __init__(self, parent, *, app=None, excel_path: str | None = None):
        self.app = app
        self.excel_path = excel_path
        self.sheet_name_text = "step_3_phase_2_coding_text"
        self.sheet_name_evaluated_table = "step_3_phase_2_coding_evaluated_table"
        self.sheet_name_coding_table = "step_3_phase_2_coding_coding_table"
        self.source_sheet_name = "step_1_standard_raw_data"

        self.data = self._load_source_data()
        self.table_columns = self._infer_columns()
        self.data_rows: list[list[str]] = []

        self.response_format = "explanation_and_two_tables"

        # Widgets and data for the 'Processed data' tab
        self.data_tree: ttk.Treeview | None = None
        self.processed_text_widget: tk.Text | None = None
        self.processed_text_value = ""
        
        self.evaluated_tree: ttk.Treeview | None = None
        self.evaluated_columns: list[str] = []
        self.evaluated_rows: list[list[str]] = []

        self.coding_tree: ttk.Treeview | None = None
        self.coding_columns: list[str] = []
        self.coding_rows: list[list[str]] = []

        self.is_coding_grouped = False
        self.group_button: tk.Button | None = None
        self.default_button: tk.Button | None = None
        self.coding_search_var: tk.StringVar | None = None

        self.progress_label: tk.Label | None = None

        super().__init__(
            parent,
            title="Phase 2 - Coding",
            prompt_config_filename="configuration/step_3_phase_2_coding.json",
            app=app,
            excel_path=excel_path,
            expect_table=False,  # The root of the response is a complex JSON object
        )
        
        # Add progress label to the header's button frame
        if self.buttons_frame:
            self.progress_label = tk.Label(self.buttons_frame, text="", bg="#ffffff", font=("Arial", 10))
            self.progress_label.pack(side="left", padx=(0, 10))

        self._populate_data_table()
        self._load_existing_processed_sheets()

    # ------------------------------------------------------------------ #
    # Data loading helpers
    # ------------------------------------------------------------------ #
    def _load_source_data(self) -> pd.DataFrame:
        if not self.excel_path:
            return pd.DataFrame(columns=["Column 1", "Column 2", "Column 3"])
        try:
            return pd.read_excel(self.excel_path, sheet_name=self.source_sheet_name)
        except Exception:
            return pd.DataFrame(columns=["Column 1", "Column 2", "Column 3"])

    # ------------------------------------------------------------------ #
    # UI builders
    # ------------------------------------------------------------------ #
    def _build_data_tab(self, data_tab: tk.Frame):
        self.data_tree = self._create_table(data_tab, self.table_columns, "data")

    def _build_prompt_tab(self, parent: tk.Frame):
        """
        Override to use BatchPromptTab.
        """
        prompt_panel = BatchPromptTab(
            parent,
            self.prompt_config_path,
            parent_frame=self,
            batch_size=20
        )
        prompt_panel.pack(fill="both", expand=True)

    def _build_processed_tab(self, processed_tab: tk.Frame):
        paned_window = ttk.PanedWindow(processed_tab, orient=tk.VERTICAL)
        paned_window.pack(fill="both", expand=True)

        explanation_frame = tk.Frame(paned_window, bg="#ffffff", bd=1, relief="solid")
        paned_window.add(explanation_frame, weight=1)
        tk.Label(explanation_frame, text="Explanation", font=("Arial", 10, "bold"), bg="#ffffff").pack(anchor="w", padx=5, pady=(5,0))
        self.processed_text_widget = self._build_processed_text_area(explanation_frame)
        
        tables_paned_window = ttk.PanedWindow(paned_window, orient=tk.VERTICAL)
        paned_window.add(tables_paned_window, weight=3)

        evaluated_frame = tk.Frame(tables_paned_window, bg="#ffffff", bd=1, relief="solid")
        tables_paned_window.add(evaluated_frame, weight=1)
        tk.Label(evaluated_frame, text="Evaluated Data Table", font=("Arial", 10, "bold"), bg="#ffffff").pack(anchor="w", padx=5, pady=(5,0))
        self.evaluated_tree = self._create_table(evaluated_frame, self.evaluated_columns, "evaluated")

        coding_frame = tk.Frame(tables_paned_window, bg="#ffffff", bd=1, relief="solid")
        tables_paned_window.add(coding_frame, weight=1)
        tk.Label(coding_frame, text="Coding Table", font=("Arial", 10, "bold"), bg="#ffffff").pack(anchor="w", padx=5, pady=(5,0))
        self.coding_tree = self._create_table(coding_frame, self.coding_columns, "coding")

    def _create_table(self, parent, columns, table_key: str):
        table_frame = tk.Frame(parent, bg="#ffffff")
        table_frame.pack(fill="both", expand=True, padx=5, pady=5)
        search_var = tk.StringVar()
        if table_key == "coding":
            self.coding_search_var = search_var
        
        search_frame = tk.Frame(table_frame, bg="#ffffff")
        search_frame.pack(fill="x", pady=(0, 6))
        tk.Label(search_frame, text="Search:", bg="#ffffff").pack(side="left")
        search_entry = tk.Entry(search_frame, textvariable=search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))

        if table_key == "coding":
            self.default_button = tk.Button(search_frame, text="See as default", command=self._toggle_coding_grouping, font=("Arial", 9))
            self.group_button = tk.Button(search_frame, text="Group by Coding name", command=self._toggle_coding_grouping, font=("Arial", 9))
            self.group_button.pack(side="right", padx=(5, 0))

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
            if table_key == "data":
                self._apply_search_filter(tree, self.data_rows, self.table_columns, query)
            elif table_key == "evaluated":
                self._apply_search_filter(tree, self.evaluated_rows, self.evaluated_columns, query)
            elif table_key == "coding":
                # For coding table, we use our specialized update method that handles grouping
                self._update_coding_table_display(query)

        search_var.trace_add("write", _on_search)
        return tree

    def _build_processed_text_area(self, parent) -> tk.Text:
        text_frame = tk.Frame(parent, bg="#ffffff")
        text_frame.pack(fill="both", expand=True, padx=5, pady=5)
        text_widget = tk.Text(text_frame, wrap="word", state="disabled", bg="#f0f0f0", font=("Arial", 11), height=8)
        text_widget.pack(side="left", fill="both", expand=True)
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

    def _populate_processed_table(self, rows, columns, table_key: str):
        tree, cols_attr, rows_attr = None, None, None
        if table_key == "evaluated":
            tree, cols_attr, rows_attr = self.evaluated_tree, "evaluated_columns", "evaluated_rows"
        elif table_key == "coding":
            tree, cols_attr, rows_attr = self.coding_tree, "coding_columns", "coding_rows"
        
        if not tree: return
        
        setattr(self, cols_attr, list(columns))
        getattr(self, rows_attr).clear()
        self._configure_tree_columns(tree, columns)
        
        normalized_rows = []
        for index, values in enumerate(rows):
            row_values = [str(v) for v in values]
            if len(row_values) < len(columns): row_values.extend([""] * (len(columns) - len(row_values)))
            elif len(row_values) > len(columns): row_values = row_values[:len(columns)]
            normalized_rows.append(row_values)
            
        setattr(self, rows_attr, normalized_rows)

        if table_key == "coding":
            self._update_coding_table_display()
        else:
            for row_id in tree.get_children(): tree.delete(row_id)
            for index, row_values in enumerate(normalized_rows):
                tag = "evenrow" if index % 2 == 0 else "oddrow"
                tree.insert("", "end", values=row_values, tags=(tag,))

    def _append_processed_table(self, rows, columns, table_key: str):
        tree, cols_attr, rows_attr = None, None, None
        if table_key == "evaluated":
            tree, cols_attr, rows_attr = self.evaluated_tree, "evaluated_columns", "evaluated_rows"
        elif table_key == "coding":
            tree, cols_attr, rows_attr = self.coding_tree, "coding_columns", "coding_rows"
        
        if not tree: return

        # If columns are not set yet, set them
        current_cols = getattr(self, cols_attr)
        if not current_cols and columns:
            setattr(self, cols_attr, list(columns))
            self._configure_tree_columns(tree, columns)
            current_cols = list(columns)
        
        # We assume columns match existing ones or we use new ones if empty
        target_cols = current_cols or columns
        
        normalized_rows = []
        current_rows = getattr(self, rows_attr)
        start_index = len(current_rows)

        for index, values in enumerate(rows):
            row_values = [str(v) for v in values]
            if len(row_values) < len(target_cols): row_values.extend([""] * (len(target_cols) - len(row_values)))
            elif len(row_values) > len(target_cols): row_values = row_values[:len(target_cols)]
            normalized_rows.append(row_values)
        
        current_rows.extend(normalized_rows)

        if table_key == "coding":
            self._update_coding_table_display()
        else:
            for index, row_values in enumerate(normalized_rows):
                tag = "evenrow" if (start_index + index) % 2 == 0 else "oddrow"
                tree.insert("", "end", values=row_values, tags=(tag,))

    def _set_processed_text(self, text: str):
        self.processed_text_value = text
        if self.processed_text_widget:
            self._render_markdown_text(text)

    def _append_processed_text(self, text: str):
        if not text: return
        if self.processed_text_value:
             self.processed_text_value += ("\n\n" + text)
        else:
             self.processed_text_value = text

        if self.processed_text_widget:
            # We just re-render the whole text for simplicity, or append to widget
            # Re-rendering handles markdown properly
            self._render_markdown_text(self.processed_text_value)

    def _extract_json_payload(self, text: str) -> dict:
        """Extracts a JSON object from a string, handling markdown code fences."""
        stripped = text.strip()
        try:
            # First, try to load the string directly.
            payload = json.loads(stripped)
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            # If that fails, look for a JSON block inside Markdown code fences.
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, re.DOTALL)
            if match:
                snippet = match.group(1)
                try:
                    payload = json.loads(snippet)
                    if isinstance(payload, dict):
                        return payload
                except json.JSONDecodeError:
                    pass  # Will raise ValueError below
        raise ValueError("The AI response was not valid JSON or could not be extracted from Markdown.")

    def _handle_text_result(self, text: str):
        if not text or not text.strip():
            messagebox.showerror("Processing Error", "The AI returned an empty response. Please try adjusting your prompt.")
            self._notify_phase_reset()
            return
            
        try:
            response_data = self._extract_json_payload(text)
            
            # Validate that all required keys are present
            required_keys = ["explanation", "evaluated_data_table", "coding_table"]
            if not all(key in response_data for key in required_keys):
                missing_keys = [key for key in required_keys if key not in response_data]
                raise ValueError(f"The AI response is missing the following required keys: {', '.join(missing_keys)}")

            explanation = response_data.get("explanation", "No explanation provided.")
            evaluated_data = response_data.get("evaluated_data_table", {})
            coding_data = response_data.get("coding_table", {})

            self._set_processed_text(explanation)
            self._populate_processed_table(evaluated_data.get("rows", []), evaluated_data.get("columns", []), "evaluated")
            self._populate_processed_table(coding_data.get("rows", []), coding_data.get("columns", []), "coding")

            self._persist_processed_text(explanation)
            self._persist_processed_table(evaluated_data.get("columns", []), evaluated_data.get("rows", []), "evaluated")
            self._persist_processed_table(coding_data.get("columns", []), coding_data.get("rows", []), "coding")
            
            if self.reset_button: self.reset_button.config(state="normal")
            self._notify_phase_ready()
        except (json.JSONDecodeError, ValueError, AttributeError) as e:
            messagebox.showerror("Processing Error", f"Failed to parse AI response. Expected JSON with 'explanation', 'evaluated_data_table', and 'coding_table'.\n\nError: {e}")
            self._notify_phase_reset()

    def append_batch_result(self, text: str):
        """
        Called by BatchPromptTab when a batch is processed.
        """
        try:
            response_data = self._extract_json_payload(text)
            
            explanation = response_data.get("explanation", "")
            evaluated_data = response_data.get("evaluated_data_table", {})
            coding_data = response_data.get("coding_table", {})

            self._append_processed_text(explanation)
            self._append_processed_table(evaluated_data.get("rows", []), evaluated_data.get("columns", []), "evaluated")
            self._append_processed_table(coding_data.get("rows", []), coding_data.get("columns", []), "coding")

            # Persist the full accumulated data
            self._persist_processed_text(self.processed_text_value)
            self._persist_processed_table(self.evaluated_columns, self.evaluated_rows, "evaluated")
            self._persist_processed_table(self.coding_columns, self.coding_rows, "coding")
            
            if self.reset_button: self.reset_button.config(state="normal")
            self._notify_phase_ready()
        except Exception as e:
            # print(f"Error appending batch result: {e}") 
            pass

    def update_progress_label(self, text: str):
        if self.progress_label:
            self.progress_label.config(text=text)

    def _persist_processed_text(self, text: str):
        self._persist_to_sheet(self.sheet_name_text, [[text]])

    def _persist_processed_table(self, columns: list[str], rows: list[list[str]], table_key: str):
        sheet_name = {"evaluated": self.sheet_name_evaluated_table, "coding": self.sheet_name_coding_table}.get(table_key)
        if sheet_name:
            self._persist_to_sheet(sheet_name, [columns, *rows])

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
        self._persist_to_sheet(self.sheet_name_evaluated_table, [])
        self._persist_to_sheet(self.sheet_name_coding_table, [])

    def _load_existing_processed_sheets(self):
        text_content = self._load_from_sheet(self.sheet_name_text)
        if text_content and text_content[0]: self._set_processed_text(text_content[0][0])
        
        evaluated_content = self._load_from_sheet(self.sheet_name_evaluated_table)
        if evaluated_content and len(evaluated_content) > 1:
            self._populate_processed_table(evaluated_content[1:], evaluated_content[0], "evaluated")

        coding_content = self._load_from_sheet(self.sheet_name_coding_table)
        if coding_content and len(coding_content) > 1:
            self._populate_processed_table(coding_content[1:], coding_content[0], "coding")

        if text_content or evaluated_content or coding_content:
            if self.reset_button: self.reset_button.config(state="normal")
            self._notify_phase_ready()

    def _load_from_sheet(self, sheet_name: str) -> list:
        if not self.excel_path or not Path(self.excel_path).exists(): return []
        try:
            workbook = load_workbook(self.excel_path)
            if sheet_name not in workbook.sheetnames: return []
            return list(workbook[sheet_name].iter_rows(values_only=True))
        except Exception:
            return []
        finally:
            if 'workbook' in locals() and workbook: workbook.close()
    
    def _notify_phase_ready(self):
        if self.app:
            self.app.enable_phase_button("Phase 3- Generating Themes")
            # If all coding sheets are ready, also enable Phase 4 and 5
            if (self.processed_text_value and self.evaluated_rows and self.coding_rows):
                self.app.enable_phase_button("Phase 4- Reviewing Themes")
                self.app.enable_phase_button("Phase 5- Defining and Naming Themes")

    def _notify_phase_reset(self):
        if self.app: self.app.disable_phase_button("Phase 3- Generating Themes")

    def _reset_processed_data(self):
        self._set_processed_text("")
        self._populate_processed_table([], [], "evaluated")
        self._populate_processed_table([], [], "coding")
        if self.reset_button: self.reset_button.config(state="disabled")
        if self.progress_label: self.progress_label.config(text="")
        self._clear_processed_sheets()
        self._notify_phase_reset()

    def _toggle_coding_grouping(self):
        self.is_coding_grouped = not self.is_coding_grouped
        if self.is_coding_grouped:
            if self.group_button: self.group_button.pack_forget()
            if self.default_button: self.default_button.pack(side="right", padx=(5, 0))
        else:
            if self.default_button: self.default_button.pack_forget()
            if self.group_button: self.group_button.pack(side="right", padx=(5, 0))
        
        query = self.coding_search_var.get() if self.coding_search_var else ""
        self._update_coding_table_display(query)

    def _update_coding_table_display(self, query: str = ""):
        if not self.coding_tree: return
        
        tree = self.coding_tree
        rows = self.coding_rows
        columns = self.coding_columns
        
        # Clear existing items
        for item in tree.get_children():
            tree.delete(item)
            
        if not rows: return

        # Apply search filter if query is provided
        filtered_rows = rows
        if query:
            query = query.lower()
            filtered_rows = [row for row in rows if query in " ".join(map(str, row)).lower()]

        if not self.is_coding_grouped:
            # Default view: Flat list
            tree.column("#0", width=40, stretch=False)
            for index, row in enumerate(filtered_rows):
                tag = "evenrow" if index % 2 == 0 else "oddrow"
                tree.insert("", "end", values=row, tags=(tag,))
        else:
            # Grouped view: Group by "Code Name"
            tree.column("#0", width=250, stretch=True)
            # Find index of "Code Name" column
            code_col_idx = -1
            for i, col in enumerate(columns):
                if col.lower() in ["code name", "coding name"]:
                    code_col_idx = i
                    break
            
            if code_col_idx == -1:
                # If column not found, fallback to default view
                for index, row in enumerate(filtered_rows):
                    tag = "evenrow" if index % 2 == 0 else "oddrow"
                    tree.insert("", "end", values=row, tags=(tag,))
                return

            # Grouping
            groups = {}
            for row in filtered_rows:
                code_name = row[code_col_idx]
                if code_name not in groups:
                    groups[code_name] = []
                groups[code_name].append(row)
            
            # Sort groups by code name
            sorted_codes = sorted(groups.keys())
            
            for code_name in sorted_codes:
                group_rows = groups[code_name]
                count = len(group_rows)
                # Insert parent node with count - we use text for the group title
                # TableWidget uses column #0 for the text property.
                parent_id = tree.insert("", "end", text=f"{code_name} ({count})", open=True)
                for index, row in enumerate(group_rows):
                    tag = "evenrow" if index % 2 == 0 else "oddrow"
                    tree.insert(parent_id, "end", values=row, tags=(tag,))

    def _apply_search_filter(self, tree: ttk.Treeview, rows: list[list[str]], columns: list[str], query: str):
        for row_id in tree.get_children(): tree.delete(row_id)
        if not rows: return
        for index, row in enumerate(rows):
            if query and query not in " ".join(map(str,row)).lower(): continue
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
        
        for line in text.splitlines():
            tags = []
            if line.startswith("### "): line, tags = line[4:], ["h3"]
            elif line.startswith("## "): line, tags = line[3:], ["h2"]
            elif line.startswith("# "): line, tags = line[2:], ["h1"]
            elif line.strip().startswith(("* ", "- ")): line, tags = "• " + line.strip()[2:], ["bullet"]
            widget.insert("end", line + "\n", tuple(tags))
        
        widget.configure(state="disabled")


