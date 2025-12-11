import tkinter as tk
from tkinter import filedialog, messagebox
import pandas as pd
import os
from tkinter import ttk

from pages.settings_page import SettingsFrame
from pages.step_1_standard_raw_data_page import RawDataFrame
from pages.step_2_phase_1_familiarization_page import Phase1FamiliarizationFrame


class ThematicApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Thematic")
        self.root.geometry("1000x700")
        self.root.resizable(True, True)

        # Variables to store data
        self.excel_file_path = None
        self.excel_data = None

        # Create main layout
        self.create_layout()

        # Initialize UI components
        self.create_title()
        self.create_settings_button()
        self.create_file_selection()
        self.create_phase_section()

    def create_layout(self):
        """Create the main 2-column layout"""
        # First column (200px width)
        self.left_frame = tk.Frame(self.root, width=200, bg="#f0f0f0", relief="solid", borderwidth=1)
        self.left_frame.pack(side="left", fill="y")
        self.left_frame.pack_propagate(False)  # Prevent frame from shrinking

        # Second column (remaining width)
        self.right_frame = tk.Frame(self.root, bg="#ffffff")
        self.right_frame.pack(side="right", fill="both", expand=True)

    def create_title(self):
        """Create the app title"""
        title_frame = tk.Frame(self.left_frame, bg="#f0f0f0")
        title_frame.pack(fill="x", padx=10, pady=10)

        title_label = tk.Label(title_frame, text="Thematic",
                              font=("Arial", 16, "bold"), bg="#f0f0f0")
        title_label.pack()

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
            # Read Excel file
            df = pd.read_excel(self.excel_file_path)

            # Validate structure (should have exactly 3 columns)
            if len(df.columns) != 3:
                messagebox.showerror("Error", "Excel file must have exactly 3 columns")
                return

            # Check if columns have appropriate names/types
            expected_columns = ['Year', 'Department', 'Quote']
            df.columns = expected_columns

            self.excel_data = df

            # Update UI
            file_name = os.path.basename(self.excel_file_path)
            self.file_path_label.config(text=f"Selected: {file_name}")

            # Show success message
            messagebox.showinfo("Success",
                               f"Loaded {len(df)} rows of complaint data\n"
                               f"Years: {df['Year'].min()} - {df['Year'].max()}")

            # Enable Phase 1 (Standard raw data) button
            self.disable_all_phase_buttons()
            self.enable_phase_button("Standard raw data")
            self.update_right_panel("Standard raw data")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load Excel file:\n{str(e)}")
            self.excel_file_path = None
            self.excel_data = None
            self.file_path_label.config(text="No file selected")
            self.disable_all_phase_buttons()

    def open_settings_window(self):
        """Show settings frame in the right panel"""
        self.update_right_panel("Settings")

    def handle_phase_click(self, phase_name):
        """Handle phase button clicks"""
        if self.excel_data is None:
            messagebox.showwarning("Warning", "Please select an Excel file first")
            return

        # Update right panel content based on selected phase
        self.update_right_panel(phase_name)

    def update_right_panel(self, phase_name):
        """Update the right panel content based on selected phase"""
        # Clear right panel
        for widget in self.right_frame.winfo_children():
            widget.destroy()

        # Create title for right panel
        right_title = tk.Label(self.right_frame, text=f"{phase_name}",
                               font=("Arial", 14, "bold"), bg="#ffffff")
        right_title.pack(pady=10)

        if phase_name == "Standard raw data":
            self.show_raw_data()
        elif phase_name == "Phase 1- Familiarization":
            self.show_phase1_familiarization()
        elif phase_name == "Settings":
            self.show_settings()
        else:
            # Placeholder for other phases
            info_label = tk.Label(self.right_frame,
                                 text=f"Implementation for {phase_name} goes here",
                                 font=("Arial", 12), bg="#ffffff")
            info_label.pack(pady=20)

    def show_raw_data(self):
        """Display raw Excel data in the right panel"""
        # Clear right panel before showing new data
        for widget in self.right_frame.winfo_children():
            if isinstance(widget, tk.Label) and widget.cget("text") not in ["Settings", "Standard raw data"]:
                continue
            widget.destroy()

        if self.excel_data is not None:
            raw_data_frame = RawDataFrame(
                self.right_frame,
                self.excel_data,
                app=self,
                excel_path=self.excel_file_path,
            )
            raw_data_frame.pack(fill="both", expand=True)
        else:
            # Optionally, show a message when no data is loaded
            no_data_label = tk.Label(self.right_frame, text="No data loaded. Please select a valid Excel file.",
                                     font=("Arial", 12), bg="#ffffff")
            no_data_label.pack(pady=20)

    def show_phase1_familiarization(self):
        """Display Phase 1 familiarization frame"""
        for widget in self.right_frame.winfo_children():
            if isinstance(widget, tk.Label) and widget.cget("text") not in [
                "Settings",
                "Standard raw data",
                "Phase 1- Familiarization",
            ]:
                continue
            widget.destroy()

        if self.excel_file_path is None:
            messagebox.showwarning("Warning", "Please select an Excel file first.")
            return

        frame = Phase1FamiliarizationFrame(
            self.right_frame,
            app=self,
            excel_path=self.excel_file_path,
        )
        frame.pack(fill="both", expand=True)

    def show_settings(self):
        """Show the settings frame in the right panel"""
        settings_frame = SettingsFrame(self.right_frame)
        settings_frame.pack(fill="both", expand=True)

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

