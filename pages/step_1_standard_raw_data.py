import tkinter as tk
from tkinter import ttk

from .chat import ChatPanel


class RawDataFrame(tk.Frame):
    def __init__(self, parent, data):
        super().__init__(parent, bg="#ffffff")
        self.data = data
        self.chat_visible = False
        self.chat_built = False
        self.chat_panel: ChatPanel | None = None
        self.create_widgets()

    def create_widgets(self):
        """Display raw Excel data and AI agent toggle."""
        if self.data is None:
            return

        # Top bar with AI Agent button
        top_bar = tk.Frame(self, bg="#ffffff")
        top_bar.pack(fill="x", padx=10, pady=(10, 0))

        tk.Label(
            top_bar,
            text="Standard raw data",
            font=("Arial", 14, "bold"),
            bg="#ffffff",
        ).pack(side="left")

        self.ai_button = tk.Button(
            top_bar,
            text="AI Agent",
            command=self.toggle_chat_panel,
            bg="#673AB7",
            fg="white",
            relief="raised",
            padx=12,
            pady=4,
        )
        self.ai_button.pack(side="right")

        # Container for main content and optional chat panel
        self.content_container = tk.Frame(self, bg="#ffffff")
        self.content_container.pack(fill="both", expand=True, padx=10, pady=10)

        self.main_content = tk.Frame(self.content_container, bg="#ffffff")
        self.main_content.pack(side="left", fill="both", expand=True)

        # Create frame for data display
        data_frame = tk.Frame(self.main_content, bg="#ffffff")
        data_frame.pack(fill="both", expand=True)

        # Create Treeview for data display
        columns = list(self.data.columns)
        tree = ttk.Treeview(data_frame, columns=columns, show="headings", height=20)

        # Define headings and column properties
        tree.heading("Year", text="Year")
        tree.column("Year", width=40, stretch=tk.NO)

        tree.heading("Department", text="Department")
        tree.column("Department", width=100, stretch=tk.NO)

        tree.heading("Quote", text="Quote")
        tree.column("Quote", width=300)  # Will take remaining space

        # Configure tags for alternating row colors
        tree.tag_configure("oddrow", background="white")
        tree.tag_configure("evenrow", background="#f0f0f0")

        # Add data to treeview
        for index, row in self.data.iterrows():
            tag = "evenrow" if index % 2 == 0 else "oddrow"
            tree.insert("", "end", values=list(row), tags=(tag,))

        # Add scrollbar
        scrollbar = ttk.Scrollbar(data_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        # Pack widgets
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Add summary info
        summary_frame = tk.Frame(self.main_content, bg="#ffffff")
        summary_frame.pack(fill="x", pady=5)

        summary_text = f"Total complaints: {len(self.data)} | "
        summary_text += f"Years covered: {self.data['Year'].min()} - {self.data['Year'].max()} | "
        summary_text += f"Departments: {self.data['Department'].nunique()}"

        summary_label = tk.Label(
            summary_frame,
            text=summary_text,
            font=("Arial", 10),
            bg="#ffffff",
            fg="#666",
        )
        summary_label.pack(anchor="w")

        # Chat panel will be created lazily when first opened

    def toggle_chat_panel(self):
        """Show or hide the AI agent panel."""
        if self.chat_visible:
            if self.chat_panel is not None:
                self.chat_panel.pack_forget()
            self.ai_button.config(text="AI Agent")
            self.chat_visible = False
            return

        if not self.chat_built:
            self._build_chat_panel()

        if self.chat_panel is not None:
            self.chat_panel.pack(side="right", fill="y", padx=(10, 0))
        self.ai_button.config(text="Close AI Agent")
        self.chat_visible = True

    def _build_chat_panel(self):
        """Create the chat UI once."""
        if self.chat_panel is None:
            self.chat_panel = ChatPanel(self.content_container)
        self.chat_built = True
