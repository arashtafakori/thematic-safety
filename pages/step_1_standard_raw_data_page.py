from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from openpyxl import Workbook, load_workbook

from .base_step_page import BaseStepPage
from .table_widget import TableWidget


class RawDataFrame(BaseStepPage):
    def __init__(self, parent, data, *, app=None, excel_path: str | None = None):
        self.data = data
        self.data_tree: ttk.Treeview | None = None
        self.processed_tree: ttk.Treeview | None = None
        self.table_columns = self._infer_columns()
        self.processed_columns = list(self.table_columns)
        self.data_rows: list[list[str]] = []
        self.processed_rows: list[list[str]] = []
        self.sheet_name = "step_1_standard_raw_data"
        self.skip_step_button: tk.Button | None = None

        super().__init__(
            parent,
            title="Standard raw data",
            prompt_config_filename="configuration/step_1_standard_raw_data.json",
            app=app,
            excel_path=excel_path,
            expect_table=True,
        )

        self._build_skip_step_button()
        self._populate_data_table()
        self._load_existing_processed_sheet()
        self._update_skip_button_state()

    def _build_skip_step_button(self):
        if self.buttons_frame:
            self.skip_step_button = tk.Button(
                self.buttons_frame,
                text="Skip this step",
                command=self._skip_step,
                bg="#4CAF50",
                fg="white",
                padx=10,
            )
            self.skip_step_button.pack(side="left", padx=(0, 8))

    def _skip_step(self):
        """Copy data from raw_data to step_1_standard_raw_data"""
        if not self.excel_path:
            messagebox.showerror("Excel", "Excel file path is not configured.")
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            messagebox.showerror("Excel", "Excel file does not exist.")
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception as exc:
            messagebox.showerror("Excel", f"Unable to open Excel file:\n{exc}")
            return

        if "raw_data" not in workbook.sheetnames:
            messagebox.showerror("Excel", "Sheet 'raw_data' not found.")
            workbook.close()
            return

        raw_data_sheet = workbook["raw_data"]
        rows = list(raw_data_sheet.iter_rows(values_only=True))

        if not rows:
            messagebox.showinfo("Info", "The 'raw_data' sheet is empty. Nothing to copy.")
            workbook.close()
            return

        header = [str(col) for col in rows[0] if col is not None]
        data_rows = [
            ["" if value is None else str(value) for value in row]
            for row in rows[1:]
            if any(cell for cell in row)
        ]

        if self.sheet_name in workbook.sheetnames:
            processed_sheet = workbook[self.sheet_name]
            processed_sheet.delete_rows(1, processed_sheet.max_row)
        else:
            processed_sheet = workbook.create_sheet(title=self.sheet_name)

        processed_sheet.append(header)
        for row in data_rows:
            processed_sheet.append(row)

        try:
            workbook.save(excel_path)
            messagebox.showinfo("Success", "Data copied to 'step_1_standard_raw_data' sheet successfully.")
            self._populate_processed_table(data_rows, header)

            # Refresh Phase 1 data table
            if self.app:
                phase1_page = self.app.page_panels.get("Phase 1- Familiarization")
                if phase1_page and hasattr(phase1_page, "refresh_data_table"):
                    phase1_page.refresh_data_table()
        except Exception as exc:
            messagebox.showerror("Excel", f"Unable to save processed data:\n{exc}")
        finally:
            workbook.close()

    def _update_skip_button_state(self):
        if self.skip_step_button:
            if not self.processed_rows:
                self.skip_step_button.config(state="normal")
            else:
                self.skip_step_button.config(state="disabled")

    # ------------------------------------------------------------------ #
    # Tab content builders (Data / Processed data)
    # ------------------------------------------------------------------ #
    def _build_data_tab(self, data_tab: tk.Frame):
        self.data_tree = self._create_table(data_tab, self.table_columns, table_key="data")

    def _build_processed_tab(self, processed_tab: tk.Frame):
        self.processed_tree = self._create_table(processed_tab, self.processed_columns, table_key="processed")

    def _create_table(self, parent, columns, table_key: str):
        table_frame = tk.Frame(parent, bg="#ffffff")
        table_frame.pack(fill="both", expand=True)

        search_var = tk.StringVar()

        search_frame = tk.Frame(table_frame, bg="#ffffff")
        search_frame.pack(fill="x", pady=(0, 6))

        tk.Label(
            search_frame,
            text="Search:",
            bg="#ffffff",
        ).pack(side="left")

        search_entry = tk.Entry(search_frame, textvariable=search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 0))

        tree = TableWidget(table_frame, columns=columns)
        self._configure_tree_columns(tree, columns)

        # Configure alternating row colors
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
                self._apply_search_filter(tree, self.processed_rows, self.processed_columns, query)

        search_var.trace_add("write", _on_search)
        return tree

    def _configure_tree_columns(self, tree: ttk.Treeview, columns: list[str]):
        tree["columns"] = columns
        for column in columns:
            tree.heading(column, text=column)
            if column == "Year":
                tree.column(column, anchor="w", width=50, stretch=False)
            elif column == "Department":
                tree.column(column, anchor="w", width=100, stretch=False)
            else:
                tree.column(column, anchor="w", width=150, stretch=True)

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

        self.data_rows.clear()

        for index, row in self.data.iterrows():
            values = [str(row.get(col, "")) for col in self.table_columns]
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            self.data_tree.insert("", "end", values=values, tags=(tag,))
            self.data_rows.append(values)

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
            self.processed_rows = normalized_rows
            self._persist_processed_data(self.processed_columns, normalized_rows)
            self._notify_phase_ready()
        else:
            self.processed_rows = []
            self._clear_processed_sheet()
            self._notify_phase_reset()
        self._update_skip_button_state()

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

    def _notify_phase_ready(self):
        if self.app:
            self.app.enable_phase_button("Phase 1- Familiarization")

    def _notify_phase_reset(self):
        if self.app and hasattr(self.app, "disable_phase_button"):
            self.app.disable_phase_button("Phase 1- Familiarization")

    def _run_processing(self):
        if self.data is None:
            return

        processed_rows = [
            [str(row.get(col, "")) for col in self.table_columns]
            for _, row in self.data.iterrows()
        ]
        self._populate_processed_table(processed_rows, self.table_columns)

    def _reset_processed_data(self):
        if self.processed_tree is None:
            return

        for row_id in self.processed_tree.get_children():
            self.processed_tree.delete(row_id)
        self.processed_rows.clear()

        if self.reset_button:
            self.reset_button.config(state="disabled")
        self._clear_all_downstream_sheets()
        self._reset_downstream_ui()
        self._disable_downstream_buttons()
        self._update_skip_button_state()

    def _clear_all_downstream_sheets(self):
        """Clear all downstream sheets when step 1 is reset"""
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
            "step_1_standard_raw_data",
            "step_2_phase_1_familiarization",
            "step_3_phase_2_coding",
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
            "Phase 1- Familiarization",
            "Phase 2- Coding",
            "Phase 3- Generating Themes",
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
            "Phase 1- Familiarization",
            "Phase 2- Coding",
            "Phase 3- Generating Themes",
            "Phase 4- Reviewing Themes",
            "Phase 5- Defining and Naming Themes",
            "Phase 6- Writing Up",
        ]
        
        for button_name in buttons_to_disable:
            if hasattr(self.app, "disable_phase_button"):
                self.app.disable_phase_button(button_name)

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
        self._update_skip_button_state()
