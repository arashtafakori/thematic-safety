import tkinter as tk


class AboutFrame(tk.Frame):
    """About page that displays creator information."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff")
        self._create_widgets()

    def _create_widgets(self):
        """Create and arrange widgets in the about frame."""
        # Container for centering content
        container = tk.Frame(self, bg="#ffffff")
        container.place(relx=0.5, rely=0.5, anchor="center")

        # Title
        tk.Label(
            container,
            text="Thematic Analysis Safty",
            font=("Arial", 18, "bold"),
            bg="#ffffff",
            fg="#333333",
        ).pack(pady=(0, 30))

        # Product Owner - Business Analyst
        tk.Label(
            container,
            text="Business Analyst: Rosemina Bahrolollom",
            font=("Arial", 16),
            bg="#ffffff",
            fg="#555555",
        ).pack(pady=(0, 20))

        # Developer
        tk.Label(
            container,
            text="Developer: Arash Tafakori",
            font=("Arial", 16),
            bg="#ffffff",
            fg="#555555",
        ).pack(pady=(0, 20))

        # Version or additional info (optional)
        tk.Label(
            container,
            text="© 2025",
            font=("Arial", 10),
            bg="#ffffff",
            fg="#888888",
        ).pack(pady=(20, 0))






