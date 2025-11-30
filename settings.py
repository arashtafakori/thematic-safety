import tkinter as tk


class SettingsFrame(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg="#ffffff")
        self.create_widgets()

    def create_widgets(self):
        """Create and arrange widgets in the settings frame"""
        tk.Label(self, text="Settings Panel",
                 font=("Arial", 14), bg="#ffffff").pack(pady=20)
