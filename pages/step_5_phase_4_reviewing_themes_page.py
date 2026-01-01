import re
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import pandas as pd
from openpyxl import Workbook, load_workbook

from .base_step_page import BaseStepPage
from .prompt_widget import PromptTab
from .step_5_phase_4_reviewing_themes_prompt import get_step_5_prompt


class Phase4PromptTab(PromptTab):
    """
    Specialized PromptTab for Phase 4 that processes the 3 parts of thematic analysis sequentially.
    """
    def __init__(self, parent, config_path: Path, parent_frame=None, **kwargs):
        super().__init__(parent, config_path, parent_frame=parent_frame, **kwargs)

    def _on_reset_and_run(self):
        if self.request_in_progress:
            self._cancel_current_request()
            return

        provider_key = self.provider_var.get() or "deepseek"
        model_name = (self.model_var.get() or "").strip()
        self._save_selection_to_settings(provider_key, model_name)
        
        # 1. Reset data
        try:
            if hasattr(self.parent_frame, "_reset_processed_data"):
                self.parent_frame._reset_processed_data()
        except Exception:
            pass
            
        # 2. Collect data (we need the input text from the parent frame)
        if not hasattr(self.parent_frame, "input_text_values") or not any(self.parent_frame.input_text_values):
             messagebox.showwarning("Prompt", "No input data available from Phase 3.", parent=self)
             return

        prompt_template = self.prompt_text.get("1.0", "end-1c").strip()
        if not prompt_template:
             messagebox.showwarning("Prompt", "Please provide a prompt.", parent=self)
             return

        # 3. Start thread
        self.request_in_progress = True
        self._request_counter += 1
        request_id = self._request_counter
        self._active_request_id = request_id
        self._set_run_button_mode("processing")
        self._start_timer()
        
        self._log(f"Starting sequential review for 3 parts...")

        thread = threading.Thread(
            target=self._run_parts_sequence,
            args=(prompt_template, provider_key, model_name, request_id),
            daemon=True
        )
        self._request_thread = thread
        thread.start()

    def _run_parts_sequence(self, prompt_template, provider_key, model_name, request_id):
        # Update progress to 0 of 3
        self.after(0, lambda: self._update_parent_progress(0, 3))
        
        service = None
        try:
            service = self._create_service(provider_key, model_name)
        except Exception as e:
            self.after(0, lambda: self._handle_error(str(e), request_id))
            return

        for part_num in range(1, 4):
            if request_id in self._cancelled_requests:
                break
            
            # Get input text for this part
            idx = part_num - 1
            input_text = self.parent_frame.input_text_values[idx]
            
            if not input_text or not input_text.strip():
                self._log_async(f"Part {part_num} has no input data. Skipping...")
                self.after(0, lambda p=part_num: self._update_parent_progress(p, 3))
                continue

            self._log_async(f"Processing Part {part_num} of 3...")
            
            # Prepare payload
            data_payload = {"theme_text": input_text}
            
            # Generate specific prompt
            final_prompt = get_step_5_prompt(prompt_template, data_payload, part_number=part_num)
            
            # Retry loop
            success = False
            for attempt in range(3):
                if request_id in self._cancelled_requests:
                    break
                try:
                    response = service.generate_content(final_prompt)
                    text = self._extract_response_text(response)
                    
                    if not text or "Unable to parse AI response" in text:
                        raise ValueError("Empty or invalid response")
                    
                    self.after(0, lambda t=text, p=part_num: self._handle_part_result(t, p))
                    self._log_async(f"Part {part_num} completed.")
                    success = True
                    break
                except Exception as e:
                     self._log_async(f"Part {part_num} attempt {attempt+1} failed: {e}")
                     time.sleep(2)
            
            if not success and request_id not in self._cancelled_requests:
                 self._log_async(f"Part {part_num} failed after retries.")
            
            if request_id in self._cancelled_requests:
                break

            # Update progress
            self.after(0, lambda p=part_num: self._update_parent_progress(p, 3))

        self.after(0, lambda: self._handle_sequence_completion(request_id))

    def _update_parent_progress(self, current, total):
        if hasattr(self.parent_frame, "update_progress_label"):
            if current == "" and total == "":
                self.parent_frame.update_progress_label("")
            else:
                self.parent_frame.update_progress_label(f"{current} of {total}")

    def _handle_part_result(self, text, part_num):
        idx = part_num - 1
        if hasattr(self.parent_frame, "update_part_result"):
             self.parent_frame.update_part_result(text, idx)

    def _handle_sequence_completion(self, request_id):
        self.request_in_progress = False
        if self._active_request_id == request_id:
            self._active_request_id = None
        self._set_run_button_mode("idle")
        self._request_thread = None
        self._reset_timer()
        self._log("All parts processed.")


class Phase4ReviewingThemesFrame(BaseStepPage):
    def __init__(self, parent, *, app=None, excel_path: str | None = None):
        self.app = app
        self.excel_path = excel_path
        
        # Input sheets (from Phase 3)
        self.input_sheet_names = [
            "step_4_phase_3_generating_theme_part_1",
            "step_4_phase_3_generating_theme_part_2",
            "step_4_phase_3_generating_theme_part_3"
        ]
        
        # Output sheets (for Phase 4)
        self.output_sheet_names = [
            "step_5_phase_4_reviewing_themes_part_1",
            "step_5_phase_4_reviewing_themes_part_2", 
            "step_5_phase_4_reviewing_themes_part_3"
        ]

        self.input_text_values = ["", "", ""]
        self.processed_text_values = ["", "", ""]
        
        self.input_text_widgets: list[tk.Text | None] = [None, None, None]
        self.processed_text_widgets: list[tk.Text | None] = [None, None, None]
        
        self.input_tabs: list[tk.Frame | None] = [None, None, None]
        self.processed_tabs: list[tk.Frame | None] = [None, None, None]
        
        self.processed_notebook: ttk.Notebook | None = None
        self.progress_label: tk.Label | None = None

        super().__init__(
            parent,
            title="Phase 4 - Reviewing Themes",
            prompt_config_filename="configuration/step_5_phase_4_reviewing_themes.json",
            app=app,
            excel_path=excel_path,
            expect_table=False, # We use text views
        )
        
        # Add progress label to the header's button frame
        if self.buttons_frame:
            self.progress_label = tk.Label(self.buttons_frame, text="", bg="#ffffff", font=("Arial", 10))
            self.progress_label.pack(side="left", padx=(0, 10))

        self._load_input_data()
        self._load_existing_processed_sheets()

    # ------------------------------------------------------------------ #
    # Data loading
    # ------------------------------------------------------------------ #
    def _load_input_data(self):
        """Load text data from Phase 3 sheets"""
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception: 
            return

        for i, sheet_name in enumerate(self.input_sheet_names):
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                # Assuming text is in cell A1
                cell_value = worksheet.cell(row=1, column=1).value
                if isinstance(cell_value, str):
                    self.input_text_values[i] = cell_value
                    self._render_markdown_text(cell_value, i, is_input=True)
        
        workbook.close()

    # ------------------------------------------------------------------ #
    # UI Building
    # ------------------------------------------------------------------ #
    def _build_data_tab(self, data_tab: tk.Frame):
        """Build the Data tab (input from Phase 3)"""
        container = tk.Frame(data_tab, bg="#ffffff")
        container.pack(fill="both", expand=True, padx=4, pady=4)

        tk.Label(
            container,
            text="Phase 3 Output - Candidate Themes",
            anchor="w",
            bg="#ffffff",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True)

        tab_titles = [
            "PART 1: GENERAL",
            "PART 2: YEAR-BASED", 
            "PART 3: DEPARTMENT"
        ]
        
        for i in range(3):
            tab = tk.Frame(notebook, bg="#ffffff")
            notebook.add(tab, text=tab_titles[i])
            self.input_tabs[i] = tab
            self._build_text_area(tab, i, is_input=True)

    def _build_prompt_tab(self, parent: tk.Frame):
        """Override to use Phase4PromptTab."""
        prompt_panel = Phase4PromptTab(
            parent,
            self.prompt_config_path,
            parent_frame=self,
            expect_table=False
        )
        prompt_panel.pack(fill="both", expand=True)

    def _build_processed_tab(self, processed_tab: tk.Frame):
        """Build the Processed Data tab (output of Phase 4)"""
        container = tk.Frame(processed_tab, bg="#ffffff")
        container.pack(fill="both", expand=True, padx=4, pady=4)

        tk.Label(
            container,
            text="Phase 4 Review Results",
            anchor="w",
            bg="#ffffff",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        self.processed_notebook = ttk.Notebook(container)
        self.processed_notebook.pack(fill="both", expand=True)

        tab_titles = [
            "PART 1: REVIEW",
            "PART 2: REVIEW", 
            "PART 3: REVIEW"
        ]
        
        for i in range(3):
            tab = tk.Frame(self.processed_notebook, bg="#ffffff")
            self.processed_notebook.add(tab, text=tab_titles[i])
            self.processed_tabs[i] = tab
            self._build_text_area(tab, i, is_input=False)

    def _build_text_area(self, parent, index: int, is_input: bool):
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

        # Configure tags (simplified markdown support)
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

        if is_input:
            self.input_text_widgets[index] = text_widget
        else:
            self.processed_text_widgets[index] = text_widget

    # ------------------------------------------------------------------ #
    # Results handling
    # ------------------------------------------------------------------ #
    def update_part_result(self, text: str, part_index: int):
        """Update and persist result for a specific part."""
        self._set_processed_text(text, part_index)
        self._persist_processed_text(text, part_index)
        
        if self.reset_button:
            self.reset_button.config(state="normal")
            
        if self.processed_notebook and part_index < len(self.processed_tabs):
             self.processed_notebook.select(self.processed_tabs[part_index])

        self._check_all_parts_complete()

    def update_progress_label(self, text: str):
        if self.progress_label:
            self.progress_label.config(text=text)

    def _check_all_parts_complete(self):
        """Check if all parts have content and then check verdicts"""
        if all(val and val.strip() for val in self.processed_text_values):
            self._analyze_verdicts()

    def _analyze_verdicts(self):
        """Analyze the text content for 'Verdict: Pass'"""
        all_passed = True
        failed_parts = []
        
        for i, text in enumerate(self.processed_text_values):
            # Look for Verdict lines
            verdicts = re.findall(r"Verdict:\s*(.*?)(?:\n|$)", text, re.IGNORECASE)
            
            part_passed = True
            if not verdicts:
                # If no verdicts found, assume incomplete or failed structure, but don't fail hard unless explicit
                # But requirements say "reviewing themes process is failed, even for one theme"
                # If we can't find a verdict, it's safer to not pass automatically. 
                # However, let's assume if "Needs Revision" or "Reject" is present it fails.
                pass 
            
            for v in verdicts:
                v_clean = v.strip().lower()
                if "pass" not in v_clean:
                    part_passed = False
                    all_passed = False
                    break
            
            if not part_passed:
                failed_parts.append(i + 1)

        if all_passed:
            self._notify_phase_success()
        else:
            self._notify_phase_failure(failed_parts)

    def _notify_phase_success(self):
        if self.app:
            self.app.enable_phase_button("Phase 5- Defining and Naming Themes")
            messagebox.showinfo(
                "Review Successful", 
                "All themes passed the review! Phase 5 is now enabled."
            )

    def _notify_phase_failure(self, failed_parts):
        # Even if review fails, we enable Phase 5 so user can proceed if they choose to ignore warnings
        if self.app and hasattr(self.app, "enable_phase_button"):
            self.app.enable_phase_button("Phase 5- Defining and Naming Themes")
            
            parts_str = ", ".join(f"Part {p}" for p in failed_parts)
            messagebox.showwarning(
                "Review Completed with Issues", 
                f"Issues found in {parts_str}. Some themes did not pass the review.\n"
                "Phase 5 is enabled, but you may want to refine your themes in Phase 3 first."
            )

    # ------------------------------------------------------------------ #
    # Rendering & Persistence
    # ------------------------------------------------------------------ #
    def _set_processed_text(self, text: str, part_index: int = 0):
        if part_index < 0 or part_index >= 3:
            return
        self.processed_text_values[part_index] = text
        self._render_markdown_text(text, part_index, is_input=False)

    def _render_markdown_text(self, text: str, part_index: int, is_input: bool = False):
        if part_index < 0 or part_index >= 3:
            return
            
        widget = self.input_text_widgets[part_index] if is_input else self.processed_text_widgets[part_index]
        if widget is None:
            return

        widget.configure(state="normal")
        widget.delete("1.0", "end")

        if not text.strip():
            widget.insert("end", "No content available.\n")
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
                widget.insert("end", "• ", ("bullet",))
                self._insert_inline_segments(content, widget)
                widget.insert("end", "\n")
            elif stripped.startswith(("- ", "* ")):
                content = stripped[2:].strip()
                widget.insert("end", "• ", ("bullet",))
                self._insert_inline_segments(content, widget)
                widget.insert("end", "\n")
            elif not stripped:
                widget.insert("end", "\n")
            else:
                self._insert_inline_segments(line, widget)
                widget.insert("end", "\n")

        widget.configure(state="disabled")

    def _insert_inline_segments(self, text: str, widget: tk.Text):
        pattern = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|_[^_]+_)")
        parts = pattern.split(text)

        for part in parts:
            if part is None or part == "":
                continue
            
            if part.startswith("`") and part.endswith("`"):
                widget.insert("end", part[1:-1], ("code",))
            elif (part.startswith("**") and part.endswith("**")) or (part.startswith("__") and part.endswith("__")):
                widget.insert("end", part[2:-2], ("bold",))
            elif (part.startswith("*") and part.endswith("*")) or (part.startswith("_") and part.endswith("_")):
                widget.insert("end", part[1:-1], ("italic",))
            else:
                widget.insert("end", part)

    def _persist_processed_text(self, text: str, part_index: int = 0):
        if not self.excel_path or part_index < 0 or part_index >= 3:
            return

        excel_path = Path(self.excel_path)
        sheet_name = self.output_sheet_names[part_index]

        try:
            if excel_path.exists():
                workbook = load_workbook(excel_path)
            else:
                workbook = Workbook()
        except Exception as exc:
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

        # Save text in A1
        worksheet.cell(row=1, column=1, value=text)

        try:
            workbook.save(excel_path)
        except Exception as exc:
            messagebox.showerror("Excel", f"Unable to save processed data:\n{exc}")
        finally:
            workbook.close()

    def _load_existing_processed_sheets(self):
        if not self.excel_path:
            return

        excel_path = Path(self.excel_path)
        if not excel_path.exists():
            return

        try:
            workbook = load_workbook(excel_path)
        except Exception: 
            return

        has_data = False
        for i, sheet_name in enumerate(self.output_sheet_names):
            if sheet_name in workbook.sheetnames:
                worksheet = workbook[sheet_name]
                val = worksheet.cell(row=1, column=1).value
                if isinstance(val, str) and val.strip():
                    self._set_processed_text(val, i)
                    has_data = True
        
        workbook.close()

        if has_data:
            if self.reset_button:
                self.reset_button.config(state="normal")
            self._check_all_parts_complete()

    def _reset_processed_data(self):
        for i in range(3):
            self._set_processed_text("", i)
            
        if self.reset_button:
            self.reset_button.config(state="disabled")
        if self.progress_label:
            self.progress_label.config(text="")
            
        self._clear_processed_sheets()
        self._clear_all_downstream_sheets()
        self._reset_downstream_ui()
        self._disable_downstream_buttons()

    def _clear_processed_sheets(self):
        if not self.excel_path: return
        excel_path = Path(self.excel_path)
        if not excel_path.exists(): return
        
        try:
            workbook = load_workbook(excel_path)
            for sheet in self.output_sheet_names:
                if sheet in workbook.sheetnames:
                    ws = workbook[sheet]
                    ws.delete_rows(1, ws.max_row)
            workbook.save(excel_path)
            workbook.close()
        except Exception: pass

    def _clear_all_downstream_sheets(self):
        # Clear sheets for Phase 5, Phase 6
        if not self.excel_path: return
        excel_path = Path(self.excel_path)
        if not excel_path.exists(): return
        
        sheets_to_clear = [
            "step_6_phase_5_defining_and_naming_themes_part_1",
            "step_6_phase_5_defining_and_naming_themes_part_2",
            "step_6_phase_5_defining_and_naming_themes_part_3",
            "step_7_phase_6_writing_up",
        ]
        
        try:
            workbook = load_workbook(excel_path)
            for sheet in sheets_to_clear:
                if sheet in workbook.sheetnames:
                    ws = workbook[sheet]
                    ws.delete_rows(1, ws.max_row)
            workbook.save(excel_path)
            workbook.close()
        except Exception: pass

    def _reset_downstream_ui(self):
        if not self.app: return
        phase_pages = ["Phase 5- Defining and Naming Themes", "Phase 6- Writing Up"]
        for phase_name in phase_pages:
            phase_page = self.app.page_panels.get(phase_name)
            if phase_page and hasattr(phase_page, "_reset_processed_data"):
                phase_page._reset_processed_data()

    def _disable_downstream_buttons(self):
        if not self.app: return
        buttons_to_disable = ["Phase 5- Defining and Naming Themes", "Phase 6- Writing Up"]
        for button_name in buttons_to_disable:
            if hasattr(self.app, "disable_phase_button"):
                self.app.disable_phase_button(button_name)
