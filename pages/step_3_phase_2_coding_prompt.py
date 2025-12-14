import json
from typing import Any, Dict

def get_step_3_prompt(base_prompt: str, data_payload: Dict[str, Any]) -> str:
    """
    Returns the formatted prompt for step 3, which expects an explanation and two tables.
    """
    instructions = (
        f"{base_prompt}\n\n"
        "You are given the user's tabular data as JSON under the `data` key below.\n"
        "Transform it according to the instructions above and respond ONLY with valid JSON "
        "that matches this schema:\n"
        "{\n"
        '  "explanation": "Your text explanation here (can be Markdown)",\n'
        '  "evaluated_data_table": {\n'
        '    "columns": ["Column from Data Tab", "Another Column", ...],\n'
        '    "rows": [\n'
        '      ["evaluated value", "...", ...],\n'
        '      ["...", "...", ...]\n'
        "    ]\n"
        "  },\n"
        '  "coding_table": {\n'
        '    "columns": ["Unique Code ID", "Code Name", "Description", ...],\n'
        '    "rows": [\n'
        '      ["1", "Code A", "Description for A", ...],\n'
        '      ["2", "Code B", "Description for B", ...]\n'
        "    ]\n"
        "  }\n"
        "}\n"
        "IMPORTANT: The 'coding_table' must contain a column with a unique number/ID for each code.\n"
        "Do not include extra commentary, code fences, or Markdown."
    )
    return f"{instructions}\n\ndata = {json.dumps(data_payload, ensure_ascii=False, indent=2)}"
