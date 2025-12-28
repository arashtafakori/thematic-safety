import tkinter as tk


class HomeFrame(tk.Frame):
    """Home page that displays when the app starts."""

    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff")
        self._create_widgets()

    def _create_widgets(self):
        """Create and arrange widgets in the home frame."""
        # Container for centering content
        container = tk.Frame(self, bg="#ffffff")
        container.place(relx=0.5, rely=0.5, anchor="center")

        # Welcome title
        tk.Label(
            container,
            text="Welcome to Thematic",
            font=("Arial", 24, "bold"),
            bg="#ffffff",
            fg="#333333",
        ).pack(pady=(0, 20))

        # Subtitle
        tk.Label(
            container,
            text="A Thematic Analysis Tool",
            font=("Arial", 14),
            bg="#ffffff",
            fg="#555555",
        ).pack(pady=(0, 30))

        # Instructions
        instructions = [
            "1. Configure your API key in Settings",
            "2. Select an Excel file with your data",
            "3. Follow the Braun & Clarke steps",
        ]

        for instruction in instructions:
            tk.Label(
                container,
                text=instruction,
                font=("Arial", 11),
                bg="#ffffff",
                fg="#666666",
            ).pack(anchor="w", pady=3)

        # Footer
        tk.Label(
            container,
            text="Get started by selecting an Excel file from the left panel",
            font=("Arial", 10, "italic"),
            bg="#ffffff",
            fg="#888888",
        ).pack(pady=(40, 0))






