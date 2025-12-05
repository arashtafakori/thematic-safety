import threading
import tkinter as tk
from tkinter import messagebox, ttk

from services.gemini_service import GeminiService


class RawDataFrame(tk.Frame):
    def __init__(self, parent, data):
        super().__init__(parent, bg="#ffffff")
        self.data = data
        self.chat_visible = False
        self.chat_built = False
        self.request_in_progress = False
        self.gemini_service = None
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

        # Prepare chat panel but don't show yet
        self.chat_panel = tk.Frame(
            self.content_container,
            bg="#f5f3ff",
            width=280,
            relief="groove",
            borderwidth=1,
        )
        self.chat_panel.pack_propagate(False)

    def toggle_chat_panel(self):
        """Show or hide the AI agent panel."""
        if self.chat_visible:
            self.chat_panel.pack_forget()
            self.ai_button.config(text="AI Agent")
            self.chat_visible = False
            return

        if not self.chat_built:
            self._build_chat_panel()

        self.chat_panel.pack(side="right", fill="y", padx=(10, 0))
        self.ai_button.config(text="Close AI Agent")
        self.chat_visible = True

    def _build_chat_panel(self):
        """Create the chat UI once."""
        header = tk.Label(
            self.chat_panel,
            text="AI Agent",
            font=("Arial", 12, "bold"),
            bg="#f5f3ff",
        )
        header.pack(pady=(10, 5))

        # Messages area
        self.messages_text = tk.Text(
            self.chat_panel,
            wrap="word",
            bg="#ffffff",
            fg="#333333",
            state="disabled",
            height=15,
        )
        self.messages_text.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Input area
        input_frame = tk.Frame(self.chat_panel, bg="#f5f3ff")
        input_frame.pack(fill="x", padx=10, pady=(0, 10))

        self.prompt_entry = tk.Entry(input_frame)
        self.prompt_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.prompt_entry.bind("<Return>", self.send_prompt)

        send_button = tk.Button(
            input_frame,
            text="Send",
            command=self.send_prompt,
            bg="#4CAF50",
            fg="white",
        )
        send_button.pack(side="right")
        self.send_button = send_button

        self.chat_built = True

    def send_prompt(self, event=None):
        """Handle sending a prompt to the AI agent (placeholder implementation)."""
        prompt = self.prompt_entry.get().strip()
        if not prompt:
            return

        if self.request_in_progress:
            return

        self._append_message("You", prompt)
        self.prompt_entry.delete(0, "end")

        self.request_in_progress = True
        if hasattr(self, "send_button"):
            self.send_button.config(state="disabled", text="Sending...")

        thread = threading.Thread(target=self._run_gemini_prompt, args=(prompt,), daemon=True)
        thread.start()

    def _append_message(self, author: str, message: str):
        """Append a message to the chat history."""
        if not hasattr(self, "messages_text"):
            return

        self.messages_text.configure(state="normal")
        self.messages_text.insert("end", f"{author}: {message}\n\n")
        self.messages_text.see("end")
        self.messages_text.configure(state="disabled")

    def _run_gemini_prompt(self, prompt: str):
        """Execute the Gemini call in a worker thread."""
        try:
            self._ensure_gemini_service()
            response = self.gemini_service.generate_content(prompt)
            text = self._extract_response_text(response)
            self.after(0, lambda: self._handle_ai_response(text))
        except Exception as exc:
            self.after(0, lambda: self._handle_ai_response(str(exc), is_error=True))

    def _ensure_gemini_service(self):
        """Instantiate the Gemini service if needed."""
        if self.gemini_service is None:
            self.gemini_service = GeminiService()

    def _extract_response_text(self, response):
        """Safely extract plain text from the Gemini response payload."""
        try:
            candidates = response.get("candidates", [])
            for candidate in candidates:
                content = candidate.get("content", {})
                parts = content.get("parts", [])
                texts = [part.get("text", "") for part in parts if isinstance(part, dict)]
                combined = "\n".join(t.strip() for t in texts if t.strip())
                if combined:
                    return combined
        except AttributeError:
            pass

        return "Unable to parse Gemini response."

    def _handle_ai_response(self, text: str, is_error: bool = False):
        """Update UI with the AI response and reset state."""
        self.request_in_progress = False
        if hasattr(self, "send_button"):
            self.send_button.config(state="normal", text="Send")

        author = "AI"
        if is_error:
            author = "AI (error)"
            messagebox.showerror("AI Agent", text)

        self._append_message(author, text)
