import json
from tkinter import messagebox
from typing import Any, Dict, List, Optional

from .base_prompt_page import BasePromptPage


class StandardRawPromptPage(BasePromptPage):
    """Prompt page for Step 1, expecting a single table in response."""

    def __init__(self, parent, config_path, parent_frame=None):
        super().__init__(parent, config_path, parent_frame, expect_table=True)

    def _generate_final_prompt(self) -> Optional[str]:
        prompt_text = self.prompt_text.get("1.0", "end-1c").strip()
        if not prompt_text:
            messagebox.showwarning("Prompt", "Please provide a prompt.", parent=self)
            return None

        data_payload = self._collect_table_data()
        if not data_payload["columns"]:
            messagebox.showwarning("Prompt", "No column definitions were found for the Data table.", parent=self)
            self._log("Aborted generation: no columns detected in Data tab.")
            return None

        if not data_payload["rows"]:
            messagebox.showwarning("Prompt", "There is no data available in the Data tab.", parent=self)
            self._log("Aborted generation: no rows detected in Data tab.")
            return None

        return self._compose_prompt(prompt_text, data_payload)

    def _compose_prompt(self, base_prompt: str, data_payload: Dict[str, Any]) -> str:
        instructions = (
            f"{base_prompt}\n\n"
            "You are given the user's tabular data as JSON under the `data` key below.\n"
            "Transform it according to the instructions above and respond ONLY with valid JSON "
            "that matches this schema:\n"
            "{\n"
            '  "columns": ["Column A", "Column B", ...],\n'
            '  "rows": [\n'
            '    ["value11", "value12", ...],\n'
            '    ["value21", "value22", ...]\n'
            "  ]\n"
            "}\n"
            "Do not include extra commentary, code fences, or Markdown."
        )
        return f"{instructions}\n\ndata = {json.dumps(data_payload, ensure_ascii=False, indent=2)}"

    def _handle_success(self, response_text: str, request_id: int):
        self.request_in_progress = False
        if self._active_request_id == request_id:
            self._active_request_id = None
        self._set_run_button_mode("idle")
        self._request_thread = None
        self._reset_timer()

        try:
            columns, rows = self._parse_table_from_response(response_text)
            if hasattr(self.parent_frame, "_populate_processed_table"):
                self.parent_frame._populate_processed_table(rows, columns)
            self._log("Processed data table updated successfully.")
        except Exception as exc:
            messagebox.showerror("Prompt", f"Unable to load processed data: {exc}")
            self._log(f"Failed to update processed data table: {exc}")

    def _collect_table_data(self) -> Dict[str, Any]:
        # Implementation to collect data from the parent frame's table
        columns = list(getattr(self.parent_frame, "table_columns", []))
        rows: List[Dict[str, Any]] = []
        serializable_rows: List[Dict[str, Any]] = []

        def _to_serializable(value: Any):
            if isinstance(value, (str, int, float, bool)) or value is None:
                return value
            return str(value)

        parent_data = getattr(self.parent_frame, "data", None)
        if parent_data is not None:
            try:
                rows = parent_data.to_dict(orient="records")
            except AttributeError:
                pass

        if not rows:
            tree = getattr(self.parent_frame, "data_tree", None)
            if tree is not None and columns:
                for row_id in tree.get_children():
                    values = tree.item(row_id, "values")
                    row = {columns[i]: values[i] for i in range(min(len(columns), len(values)))}
                    rows.append(row)

        if not columns and rows:
            columns = list(rows[0].keys())

        for row in rows:
            sanitized = {str(k): _to_serializable(v) for k, v in row.items()}
            serializable_rows.append(sanitized)

        return {"columns": columns, "rows": serializable_rows}

    def _parse_table_from_response(self, text: str):
        payload = self._extract_json_payload(text)
        columns = payload.get("columns")
        rows = payload.get("rows")

        if not isinstance(columns, list) or not columns:
            raise ValueError("The AI response did not include a 'columns' list.")
        if not isinstance(rows, list):
            raise ValueError("The AI response did not include a 'rows' list.")

        normalized_rows: List[List[str]] = []
        for row in rows:
            if isinstance(row, dict):
                normalized_rows.append([str(row.get(col, "")) for col in columns])
            elif isinstance(row, (list, tuple)):
                normalized_rows.append([str(row[i]) if i < len(row) else "" for i in range(len(columns))])
            else:
                normalized_rows.append([str(row)])

        return [str(col) for col in columns], normalized_rows

    def _extract_json_payload(self, text: str) -> Dict[str, Any]:
        # Extracts JSON from a string, handling markdown code fences.
        stripped = text.strip()
        try:
            payload = json.loads(stripped)
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass

        match = __import__('re').search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, __import__('re').DOTALL)
        if match:
            snippet = match.group(1)
            try:
                payload = json.loads(snippet)
                if isinstance(payload, dict):
                    return payload
            except json.JSONDecodeError:
                pass
        raise ValueError("The AI response was not valid JSON.")
