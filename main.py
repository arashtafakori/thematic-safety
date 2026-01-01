import tkinter as tk
from tkinter import filedialog, messagebox
import pandas as pd
import os
import re
from tkinter import ttk

from pages.settings_page import SettingsFrame
from pages.about_page import AboutFrame
from pages.home_page import HomeFrame
from pages.step_1_standard_raw_data_page import RawDataFrame
from pages.step_2_phase_1_familiarization_page import Phase1FamiliarizationFrame
from pages.step_3_phase_2_coding_page import Phase2CodingFrame
from pages.step_4_phase_3_generating_themes_page import Phase3GeneratingThemesFrame
from pages.step_5_phase_4_reviewing_themes_page import Phase4ReviewingThemesFrame
from pages.step_6_phase_5_defining_and_naming_themes_page import Phase5DefiningAndNamingThemesFrame
from pages.step_7_phase_6_writing_up_page import Phase6WritingUpFrame
from pages.chat_page import ChatPanel


class ThematicApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Thematic")
        self.root.geometry("1000x700")
        self.root.resizable(True, True)

        # Variables to store data
        self.excel_file_path = None
        self.excel_data = None

        # Persistent page panels - store page instances by name
        self.page_panels = {}
        self.current_page_name = None

        # Chat state - persistent chat panel
        self.chat_panel = None
        self.chat_visible = False

        # Create main layout
        self.create_layout()

        # Initialize UI components
        self.create_title()
        self.create_settings_button()
        self.create_file_selection()
        self.create_phase_section()
        self.create_ai_agent_button()

        # Create persistent chat panel (hidden initially)
        self._create_persistent_chat_panel()
        
        # Create persistent settings panel (hidden initially)
        self._create_persistent_settings_panel()

        # Show home page on startup
        self.update_right_panel("Home")

    def create_layout(self):
        """Create the main 2-column layout"""
        # First column (200px width)
        self.left_frame = tk.Frame(self.root, width=200, bg="#f0f0f0", relief="solid", borderwidth=1)
        self.left_frame.pack(side="left", fill="y")
        self.left_frame.pack_propagate(False)  # Prevent frame from shrinking

        # Second column (remaining width)
        self.right_frame = tk.Frame(self.root, bg="#ffffff")
        self.right_frame.pack(side="right", fill="both", expand=True)

        # Main content area split (Content + Chat)
        self.center_split_frame = tk.Frame(self.right_frame, bg="#ffffff")
        self.center_split_frame.pack(side="top", fill="both", expand=True)

        # Content frame (where pages go)
        self.right_content_frame = tk.Frame(self.center_split_frame, bg="#ffffff")
        self.right_content_frame.pack(side="left", fill="both", expand=True)

    def create_title(self):
        """Create the app title"""
        title_frame = tk.Frame(self.left_frame, bg="#f0f0f0")
        title_frame.pack(fill="x", padx=10, pady=10)

        title_label = tk.Label(title_frame, text="Thematic",
                              font=("Arial", 16, "bold"), bg="#f0f0f0", cursor="hand2")
        title_label.pack()
        title_label.bind("<Button-1>", lambda e: self.open_home_page())

    def open_home_page(self):
        """Show home frame in the right panel"""
        self.update_right_panel("Home")

    def create_settings_button(self):
        """Create the settings button"""
        settings_frame = tk.Frame(self.left_frame, bg="#f0f0f0")
        settings_frame.pack(fill="x", padx=10, pady=5)

        settings_button = tk.Button(settings_frame, text="Settings",
                                   command=self.open_settings_window, bg="#4CAF50", fg="white",
                                   font=("Arial", 10), relief="raised")
        settings_button.pack(fill="x")

    def create_file_selection(self):
        """Create Excel file selection section"""
        file_frame = tk.Frame(self.left_frame, bg="#f0f0f0")
        file_frame.pack(fill="x", padx=10, pady=10)

        # File selection label
        file_label = tk.Label(file_frame, text="Select Excel File:",
                             font=("Arial", 10), bg="#f0f0f0")
        file_label.pack(anchor="w", pady=(0, 5))

        # File selection button
        self.file_button = tk.Button(file_frame, text="Choose File",
                                    command=self.select_excel_file, bg="#2196F3", fg="white",
                                    font=("Arial", 10), relief="raised")
        self.file_button.pack(fill="x", pady=(0, 5))

        # File path display
        self.file_path_label = tk.Label(file_frame, text="No file selected",
                                       font=("Arial", 8), bg="#f0f0f0", fg="#666",
                                       wraplength=180)
        self.file_path_label.pack(anchor="w", pady=(0, 10))

    def create_phase_section(self):
        """Create the Braun & Clarke Steps section"""
        phase_frame = tk.Frame(self.left_frame, bg="#f0f0f0")
        phase_frame.pack(fill="x", padx=10, pady=10)

        # Section title
        phase_title = tk.Label(phase_frame, text="Braun & Clarke Steps",
                               font=("Arial", 12, "bold"), bg="#f0f0f0")
        phase_title.pack(anchor="w", pady=(0, 10))

        # Phase buttons
        phases = [
            "Standard raw data",
            "Phase 1- Familiarization",
            "Phase 2- Coding",
            "Phase 3- Generating Themes",
            "Phase 4- Reviewing Themes",
            "Phase 5- Defining and Naming Themes",
            "Phase 6- Writing Up"
        ]

        self.phase_buttons = {}

        for i, phase in enumerate(phases):
            button = tk.Button(phase_frame, text=phase,
                              command=lambda p=phase: self.handle_phase_click(p),
                              bg="#FF9800", fg="white", font=("Arial", 9),
                              relief="raised", wraplength=180, justify="left",
                              state="disabled")
            button.pack(fill="x", pady=2)
            self.phase_buttons[phase] = button

        self.disable_all_phase_buttons()

    def create_ai_agent_button(self):
        """Create the AI Agent button in the left panel"""
        ai_agent_frame = tk.Frame(self.left_frame, bg="#f0f0f0")
        ai_agent_frame.pack(fill="x", padx=10, pady=(10, 5))

        self.ai_agent_button = tk.Button(
            ai_agent_frame,
            text="Chat",
            command=self.toggle_chat_panel,
            bg="#9C27B0",
            fg="white",
            font=("Arial", 10, "bold"),
            padx=10
        )
        self.ai_agent_button.pack(fill="x")

        # About button
        about_frame = tk.Frame(self.left_frame, bg="#f0f0f0")
        about_frame.pack(fill="x", padx=10, pady=(5, 20))

        self.about_button = tk.Button(
            about_frame,
            text="About",
            command=self.open_about_page,
            bg="#607D8B",
            fg="white",
            font=("Arial", 10),
            padx=10
        )
        self.about_button.pack(fill="x")

    def select_excel_file(self):
        """Handle Excel file selection"""
        file_path = filedialog.askopenfilename(
            title="Select Excel File",
            filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")]
        )

        if file_path:
            self.excel_file_path = file_path
            self.load_excel_data()

    def load_excel_data(self):
        """Load and validate Excel data"""
        try:
            # Update UI to show loading
            file_name = os.path.basename(self.excel_file_path)
            self.file_path_label.config(text=f"Selected: {file_name}")

            # Check sheets and enable buttons
            self._check_sheets_and_enable_buttons()

            # Create persistent step pages
            self._create_persistent_step_pages()
            
            # Show success message
            messagebox.showinfo("Success", f"Successfully loaded {file_name}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load Excel file:\n{str(e)}")
            self.excel_file_path = None
            self.excel_data = None
            self.file_path_label.config(text="No file selected")
            self.disable_all_phase_buttons()

    def _check_sheets_and_enable_buttons(self):
        """Check for sheets in the Excel file and enable corresponding buttons"""
        try:
            xls = pd.ExcelFile(self.excel_file_path)
            sheet_names = xls.sheet_names

            self.disable_all_phase_buttons()

            # Check for 'raw_data'
            if 'raw_data' in sheet_names:
                df = pd.read_excel(xls, sheet_name='raw_data')
                if not df.empty:
                    self.enable_phase_button("Standard raw data")

            # Check for 'step_1_standard_raw_data'
            if 'step_1_standard_raw_data' in sheet_names:
                df = pd.read_excel(xls, sheet_name='step_1_standard_raw_data')
                if not df.empty:
                    self.enable_phase_button("Phase 1- Familiarization")
                    self.enable_phase_button("Phase 2- Coding")

            # Check for 'step_2_phase_1_familiarization'
            if 'step_2_phase_1_familiarization' in sheet_names:
                df = pd.read_excel(xls, sheet_name='step_2_phase_1_familiarization', header=None)
                if not df.empty and pd.notna(df.iloc[0, 0]) and str(df.iloc[0, 0]).strip() != "":
                    self.enable_phase_button("Phase 2- Coding")

            # Check for Phase 2 completion -> enables Phase 3
            if 'step_3_phase_2_coding_coding_table' in sheet_names:
                df = pd.read_excel(xls, sheet_name='step_3_phase_2_coding_coding_table')
                if not df.empty:
                    self.enable_phase_button("Phase 3- Generating Themes")
            elif 'step_3_phase_2_coding' in sheet_names:
                df = pd.read_excel(xls, sheet_name='step_3_phase_2_coding')
                if not df.empty:
                    self.enable_phase_button("Phase 3- Generating Themes")

            # Enable Phase 4 and 5 if Phase 2 coding sheets are present and have data
            coding_parts = [
                ['step_3_phase_2_coding_text'],
                ['step_3_phase_2_coding_evaluated_table', 'step_3_phase_2_coding_evaluated'],
                ['step_3_phase_2_coding_coding_table', 'step_3_phase_2_coding_coding_ta']
            ]
            
            all_parts_present = True
            for part in coding_parts:
                found_part = False
                for sheet in part:
                    if sheet in sheet_names:
                        try:
                            df = pd.read_excel(xls, sheet_name=sheet, header=None)
                            if not df.empty and not (df.shape[0] == 1 and pd.isna(df.iloc[0, 0])):
                                found_part = True
                                break
                        except Exception:
                            pass
                if not found_part:
                    all_parts_present = False
                    break
            
            if all_parts_present:
                self.enable_phase_button("Phase 4- Reviewing Themes")
                self.enable_phase_button("Phase 5- Defining and Naming Themes")

            # Check for 'step_4_phase_3_generating_themes' (Phase 3 completion)
            # Must have all 3 parts to enable Phase 4 & Phase 5
            phase_3_sheets = [
                'step_4_phase_3_generating_theme_part_1',
                'step_4_phase_3_generating_theme_part_2',
                'step_4_phase_3_generating_theme_part_3'
            ]
            
            all_phase_3_sheets_exist = all(sheet in sheet_names for sheet in phase_3_sheets)
            all_phase_3_sheets_have_data = True

            if all_phase_3_sheets_exist:
                for sheet in phase_3_sheets:
                    # Phase 3 sheets are text blocks in A1
                    df = pd.read_excel(xls, sheet_name=sheet, header=None)
                    if df.empty or pd.isna(df.iloc[0, 0]) or str(df.iloc[0, 0]).strip() == "":
                        all_phase_3_sheets_have_data = False
                        break
                
                if all_phase_3_sheets_have_data:
                    self.enable_phase_button("Phase 4- Reviewing Themes")
                    self.enable_phase_button("Phase 5- Defining and Naming Themes")
            
            # Check for legacy single sheet support (backward compatibility)
            elif 'step_4_phase_3_generating_themes' in sheet_names:
                df = pd.read_excel(xls, sheet_name='step_4_phase_3_generating_themes', header=None)
                if not df.empty and pd.notna(df.iloc[0, 0]) and str(df.iloc[0, 0]).strip() != "":
                    self.enable_phase_button("Phase 4- Reviewing Themes")
                    self.enable_phase_button("Phase 5- Defining and Naming Themes")

            # Check for Phase 4 review sheets (all three parts must exist and have data)
            phase_4_sheets = [
                'step_5_phase_4_reviewing_themes_part_1',
                'step_5_phase_4_reviewing_themes_part_2',
                'step_5_phase_4_reviewing_themes_part_3'
            ]
            
            all_phase_4_sheets_exist = all(sheet in sheet_names for sheet in phase_4_sheets)
            all_phase_4_sheets_have_data = True
            
            if all_phase_4_sheets_exist:
                for sheet in phase_4_sheets:
                    try:
                        df = pd.read_excel(xls, sheet_name=sheet, header=None)
                        if df.empty or pd.isna(df.iloc[0, 0]) or str(df.iloc[0, 0]).strip() == "":
                            all_phase_4_sheets_have_data = False
                            break
                    except Exception:
                        all_phase_4_sheets_have_data = False
                        break
                
                if all_phase_4_sheets_have_data:
                    # Enable Phase 5 regardless of verdicts (Pass/Fail)
                    self.enable_phase_button("Phase 5- Defining and Naming Themes")
            
            # Check for Phase 5 completion -> enables Phase 6
            phase_5_sheets = [
                'step_6_phase_5_defining_and_naming_themes_part_1',
                'step_6_phase_5_defining_and_naming_themes_part_2',
                'step_6_phase_5_defining_and_naming_themes_part_3'
            ]
            all_phase_5_sheets_exist = all(sheet in sheet_names for sheet in phase_5_sheets)
            if all_phase_5_sheets_exist:
                all_phase_5_sheets_have_data = True
                for sheet in phase_5_sheets:
                    df = pd.read_excel(xls, sheet_name=sheet, header=None)
                    if df.empty or pd.isna(df.iloc[0, 0]) or str(df.iloc[0, 0]).strip() == "":
                        all_phase_5_sheets_have_data = False
                        break
                if all_phase_5_sheets_have_data:
                    self.enable_phase_button("Phase 6- Writing Up")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to read Excel sheets:\n{str(e)}")
            self.disable_all_phase_buttons()

        except Exception as e:
            messagebox.showerror("Error", f"Failed to read Excel sheets:\n{str(e)}")
            self.disable_all_phase_buttons()

    def open_settings_window(self):
        """Show settings frame in the right panel"""
        self.update_right_panel("Settings")

    def open_about_page(self):
        """Show about frame in the right panel"""
        self.update_right_panel("About")

    def handle_phase_click(self, phase_name):
        """Handle phase button clicks"""
        if self.excel_file_path is None:
            messagebox.showwarning("Warning", "Please select an Excel file first")
            return

        # Update right panel content based on selected phase
        self.update_right_panel(phase_name)

    def update_right_panel(self, phase_name):
        """Update the right panel content based on selected phase"""
        # Try to show a persistent page first
        if self._show_page(phase_name):
            return

        # For pages without persistent panels (placeholders), create temporary content
        persistent_pages = [
            "Home",
            "Standard raw data",
            "Phase 1- Familiarization",
            "Phase 2- Coding",
            "Phase 3- Generating Themes",
            "Phase 4- Reviewing Themes",
            "Phase 5- Defining and Naming Themes",
            "Phase 6- Writing Up",
            "Settings",
            "About",
        ]
        if phase_name not in persistent_pages:
            info_label = tk.Label(self.right_content_frame,
                                 text=f"Implementation for {phase_name} goes here",
                                 font=("Arial", 12), bg="#ffffff")
            info_label.pack(pady=20)


    def _create_persistent_chat_panel(self):
        """Create the persistent chat panel (hidden initially)"""
        self.chat_panel = ChatPanel(self.right_content_frame, app=self, in_main_panel=True)
        # Don't pack it yet - it will be shown when user clicks Chat button

    def _create_persistent_settings_panel(self):
        """Create the persistent settings panel (hidden initially)"""
        settings_frame = SettingsFrame(self.right_content_frame)
        self.page_panels["Settings"] = settings_frame
        # Don't pack it yet - it will be shown when user clicks Settings

        # Create persistent about panel
        about_frame = AboutFrame(self.right_content_frame)
        self.page_panels["About"] = about_frame
        # Don't pack it yet - it will be shown when user clicks About

        # Create persistent home panel
        home_frame = HomeFrame(self.right_content_frame)
        self.page_panels["Home"] = home_frame
        # Don't pack it yet - it will be shown on startup

    def _create_persistent_step_pages(self):
        """Create persistent step pages after Excel data is loaded"""
        # Destroy old step pages if they exist (in case of new file load)
        step_page_keys = [
            "Standard raw data",
            "Phase 1- Familiarization",
            "Phase 2- Coding",
            "Phase 3- Generating Themes",
            "Phase 4- Reviewing Themes",
            "Phase 5- Defining and Naming Themes",
            "Phase 6- Writing Up",
        ]
        for key in step_page_keys:
            if key in self.page_panels:
                self.page_panels[key].destroy()
                del self.page_panels[key]

        # Create persistent RawDataFrame
        try:
            raw_data_df = pd.read_excel(self.excel_file_path, sheet_name='raw_data')
            if not raw_data_df.empty:
                raw_data_frame = RawDataFrame(
                    self.right_content_frame,
                    raw_data_df,
                    app=self,
                    excel_path=self.excel_file_path,
                )
                self.page_panels["Standard raw data"] = raw_data_frame
        except Exception:
            # Handle case where 'raw_data' sheet doesn't exist or is empty
            pass

        # Create persistent Phase1FamiliarizationFrame
        if self.excel_file_path is not None:
            phase1_frame = Phase1FamiliarizationFrame(
                self.right_content_frame,
                app=self,
                excel_path=self.excel_file_path,
            )
            self.page_panels["Phase 1- Familiarization"] = phase1_frame

            # Create persistent Phase2CodingFrame
            phase2_frame = Phase2CodingFrame(
                self.right_content_frame,
                app=self,
                excel_path=self.excel_file_path,
            )
            self.page_panels["Phase 2- Coding"] = phase2_frame

            # Create persistent Phase3GeneratingThemesFrame
            phase3_frame = Phase3GeneratingThemesFrame(
                self.right_content_frame,
                app=self,
                excel_path=self.excel_file_path,
            )
            self.page_panels["Phase 3- Generating Themes"] = phase3_frame

            # Create persistent Phase4ReviewingThemesFrame
            phase4_frame = Phase4ReviewingThemesFrame(
                self.right_content_frame,
                app=self,
                excel_path=self.excel_file_path,
            )
            self.page_panels["Phase 4- Reviewing Themes"] = phase4_frame

            # Create persistent Phase5DefiningAndNamingThemesFrame
            phase5_frame = Phase5DefiningAndNamingThemesFrame(
                self.right_content_frame,
                app=self,
                excel_path=self.excel_file_path,
            )
            self.page_panels["Phase 5- Defining and Naming Themes"] = phase5_frame

            # Create persistent Phase6WritingUpFrame
            phase6_frame = Phase6WritingUpFrame(
                self.right_content_frame,
                app=self,
                excel_path=self.excel_file_path,
            )
            self.page_panels["Phase 6- Writing Up"] = phase6_frame

    def _hide_all_pages(self):
        """Hide all persistent page panels"""
        # Hide chat panel
        if self.chat_panel:
            self.chat_panel.pack_forget()
        
        # Hide all page panels
        for panel in self.page_panels.values():
            panel.pack_forget()
        
        # Hide any title labels or other widgets
        for widget in self.right_content_frame.winfo_children():
            if widget != self.chat_panel and widget not in self.page_panels.values():
                widget.destroy()

    def _show_page(self, page_name):
        """Show a specific persistent page"""
        self._hide_all_pages()
        self.chat_visible = False
        self.current_page_name = page_name

        # Create title for right panel (except for Home page)
        if page_name != "Home":
            right_title = tk.Label(self.right_content_frame, text=f"{page_name}",
                                   font=("Arial", 14, "bold"), bg="#ffffff")
            right_title.pack(pady=10)

        # Show the persistent page panel if it exists
        if page_name in self.page_panels:
            self.page_panels[page_name].pack(fill="both", expand=True)
            return True
        return False

    def toggle_chat_panel(self):
        """Show the Chat panel (do nothing if already visible)"""
        if self.chat_visible:
            # Do nothing if chat is already visible
            return

        # Hide all pages but don't destroy them
        self._hide_all_pages()

        # Show the persistent chat panel
        self.chat_panel.pack(fill="both", expand=True)
        self.chat_visible = True

    def enable_phase_button(self, phase_name):
        """Enable a specific phase button"""
        button = self.phase_buttons.get(phase_name)
        if button:
            button.configure(state="normal")

    def disable_phase_button(self, phase_name):
        """Disable a specific phase button"""
        button = self.phase_buttons.get(phase_name)
        if button:
            button.configure(state="disabled")

    def disable_all_phase_buttons(self):
        """Disable all phase buttons (used before data is loaded)"""
        for button in self.phase_buttons.values():
            button.configure(state="disabled")


def main():
    root = tk.Tk()
    app = ThematicApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
