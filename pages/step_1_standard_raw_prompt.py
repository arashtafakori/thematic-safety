import json
from typing import Any, Dict

def get_step_1_prompt(base_prompt: str, data_payload: Dict[str, Any]) -> str:
    """
    Returns the formatted prompt for step 1, which expects a simple table response.
    """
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



