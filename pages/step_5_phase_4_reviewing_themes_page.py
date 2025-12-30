from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

import pandas as pd
from openpyxl import Workbook, load_workbook

from .base_step_page import BaseStepPage
from .table_widget import TableWidget


class Phase4ReviewingThemesFrame(BaseStepPage):
    def __init__(self, parent, *, app=None, excel_path: str | None = None):
        self.app = app
        self.excel_path = excel_path
        self.sheet_names = [
            "step_5_phase_4_reviewing_themes_part_1",
            "step_5_phase_4_reviewing_themes_part_2", 
            "step_5_phase_4_reviewing_themes_part_3"
        ]
        self.source_sheet_name = "step_4_phase_3_generating_themes"  # Get themes from Phase 3

        self.data = self._load_source_data()
        self.table_columns = self._infer_columns()
        self.processed_columns = list(self.table_columns)
        self.data_rows: list[list[str]] = []
        self.processed_rows: list[list[str]] = []
        
        # For tabbed processed data view
        self.processed_tabs = {}
        self.processed_trees = {}
        self.processed_notebook = None

        self.data_tree: ttk.Treeview | None = None

        super().__init__(
            parent,
            title="Phase 4 - Reviewing Themes",
            prompt_config_filename="configuration/step_5_phase_4_reviewing_themes.json",
            app=app,
            excel_path=excel_path,
            expect_table=True,
        )

        self._populate_data_table()
        self._load_existing_processed_sheets()

    # ------------------------------------------------------------------ #
    # Data loading helpers
    # ------------------------------------------------------------------ #
    def _load_source_data(self) -> pd.DataFrame:
        default_columns = ["Theme Name", "Codes", "Quotes", "Description"]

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

        data_rows: list[list[str]] = []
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
        # Create a notebook for the three parts
        self.processed_notebook = ttk.Notebook(processed_tab)
        self.processed_notebook.pack(fill="both", expand=True)
        
        # Create three tabs for the three parts
        for i, sheet_name in enumerate(self.sheet_names):
            tab = tk.Frame(self.processed_notebook, bg="#ffffff")
            self.processed_notebook.add(tab, text=f"Part {i+1}")
            self.processed_tabs[sheet_name] = tab
            
            # Create table for this part
            tree = self._create_table(tab, ["Theme Name", "Review Result", "Verdict", "Status"], table_key=f"processed_part_{i+1}")
            self.processed_trees[sheet_name] = tree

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
            if table_key == "data":
                self._apply_search_filter(tree, self.data_rows, self.table_columns, query)
            else:
                # For processed tabs, we need to find which part we're searching
                for sheet_name, tree_obj in self.processed_trees.items():
                    if tree_obj == tree:
                        # Get rows for this sheet
                        rows = self._get_processed_rows_for_sheet(sheet_name)
                        self._apply_search_filter(tree, rows, columns, query)
                        break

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
        return ["Theme Name", "Codes", "Quotes", "Description"]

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

    def _populate_processed_table(self, rows, columns=None, sheet_name=None):
        if not sheet_name or sheet_name not in self.processed_trees:
            return

        tree = self.processed_trees[sheet_name]
        target_columns = columns or ["Theme Name", "Review Result", "Verdict", "Status"]
        
        # Update tree columns
        tree["columns"] = target_columns
        for column in target_columns:
            tree.heading(column, text=column)
            tree.column(column, anchor="w", width=150, stretch=True)

        # Clear existing rows
        for row_id in tree.get_children():
            tree.delete(row_id)

        # Add new rows
        for index, values in enumerate(rows):
            if isinstance(values, dict):
                row_values = [str(values.get(col, "")) for col in target_columns]
            else:
                row_values = [str(value) for value in values]
                if len(row_values) < len(target_columns):
                    row_values.extend([""] * (len(target_columns) - len(row_values)))
                elif len(row_values) > len(target_columns):
                    row_values = row_values[:len(target_columns)]
            
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            tree.insert("", "end", values=row_values, tags=(tag,))

    def _get_processed_rows_for_sheet(self, sheet_name):
        # This would load rows from the specific sheet
        # For now, return empty list
        return []

    # ------------------------------------------------------------------ #
    # Persistence helpers
    # ------------------------------------------------------------------ #
    def _persist_processed_data(self, columns: list[str], rows: list[list[str]], sheet_name: str):
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        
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

        for sheet_name in self.sheet_names:
            if sheet_name not in workbook.sheetnames:
                continue

            worksheet = workbook[sheet_name]
            rows = list(worksheet.iter_rows(values_only=True))
            
            if not rows:
                continue

            header = rows[0]
            columns = [str(col) for col in header if col is not None]
            if not columns:
                continue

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
                self._populate_processed_table(data_rows, columns, sheet_name)
                
                # Check if all themes passed
                self._check_review_success(data_rows)

        workbook.close()

    def _check_review_success(self, data_rows):
        """Check if all themes passed the review"""
        if not data_rows:
            return False
            
        all_passed = True
        for row in data_rows:
            if len(row) >= 3:  # Check Verdict column (index 2)
                verdict = str(row[2]).strip().lower()
                if "pass" not in verdict:
                    all_passed = False
                    break
        
        if all_passed:
            self._notify_phase_ready()
        else:
            self._notify_phase_failed()
            
        return all_passed

    def _notify_phase_ready(self):
        if self.app:
            self.app.enable_phase_button("Phase 5- Defining and Naming Themes")
            # Show success message
            messagebox.showinfo("Review Complete", "All themes passed the review! Phase 5 is now enabled.")

    def _notify_phase_failed(self):
        if self.app and hasattr(self.app, "disable_phase_button"):
            self.app.disable_phase_button("Phase 5- Defining and Naming Themes")
            # Show failure message
            messagebox.showwarning("Review Failed", 
                "Some themes failed the review. Please redo Phase 3 (Generating Themes) before proceeding to Phase 5.")

    def _notify_phase_reset(self):
        if self.app and hasattr(self.app, "disable_phase_button"):
            self.app.disable_phase_button("Phase 5- Defining and Naming Themes")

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

    def _reset_processed_data(self):
        # Clear all processed trees
        for tree in self.processed_trees.values():
            for row_id in tree.get_children():
                tree.delete(row_id)
        
        self.processed_rows.clear()
        self._clear_processed_sheets()
        self._clear_all_downstream_sheets()
        self._reset_downstream_ui()
        self._disable_downstream_buttons()
        
        if self.reset_button:
            self.reset_button.config(state="disabled")

    def _clear_all_downstream_sheets(self):
        """Clear all downstream sheets when phase 4 is reset"""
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
            "Phase 5- Defining and Naming Themes",
            "Phase 6- Writing Up",
        ]
        
        for button_name in buttons_to_disable:
            if hasattr(self.app, "disable_phase_button"):
                self.app.disable_phase_button(button_name)