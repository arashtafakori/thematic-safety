import tkinter as tk
from tkinter import filedialog, messagebox
import pandas as pd
import os
from tkinter import ttk

from settings import SettingsFrame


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

        self.phase_buttons = []

        for i, phase in enumerate(phases):
            button = tk.Button(phase_frame, text=phase,
                              command=lambda p=phase: self.handle_phase_click(p),
                              bg="#FF9800", fg="white", font=("Arial", 9),
                              relief="raised", wraplength=180, justify="left")
            button.pack(fill="x", pady=2)
            self.phase_buttons.append(button)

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

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load Excel file:\n{str(e)}")
            self.excel_file_path = None
            self.excel_data = None
            self.file_path_label.config(text="No file selected")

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
        if self.excel_data is None:
            return

        # Create frame for data display
        data_frame = tk.Frame(self.right_frame, bg="#ffffff")
        data_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Create Treeview for data display
        columns = list(self.excel_data.columns)
        tree = ttk.Treeview(data_frame, columns=columns, show="headings", height=20)

        # Define headings
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=150)

        # Add data to treeview
        for index, row in self.excel_data.iterrows():
            tree.insert("", "end", values=list(row))

        # Add scrollbar
        scrollbar = ttk.Scrollbar(data_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        # Pack widgets
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Add summary info
        summary_frame = tk.Frame(self.right_frame, bg="#ffffff")
        summary_frame.pack(fill="x", padx=10, pady=5)

        summary_text = f"Total complaints: {len(self.excel_data)} | "
        summary_text += f"Years covered: {self.excel_data['Year'].min()} - {self.excel_data['Year'].max()} | "
        summary_text += f"Departments: {self.excel_data['Department'].nunique()}"

        summary_label = tk.Label(summary_frame, text=summary_text,
                                font=("Arial", 10), bg="#ffffff", fg="#666")
        summary_label.pack(anchor="w")


    def show_settings(self):
        """Show the settings frame in the right panel"""
        settings_frame = SettingsFrame(self.right_frame)
        settings_frame.pack(fill="both", expand=True)


def main():
    root = tk.Tk()
    app = ThematicApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

