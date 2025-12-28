import json
from typing import Any, Dict

def get_step_2_prompt(base_prompt: str, data_payload: Dict[str, Any]) -> str:
    """
    Returns the formatted prompt for step 2, which expects an explanation and a table.
    """
    instructions = (
        f"{base_prompt}\n\n"
        "You are given the user's tabular data as JSON under the `data` key below.\n"
        "Transform it according to the instructions above and respond ONLY with valid JSON "
        "that matches this schema:\n"
        "{\n"
        '  "explanation": "Your text explanation here (can be Markdown)",\n'
        '  "coding_table": {\n'
        '    "columns": ["New Column A", "New Column B", ...],\n'
        '    "rows": [\n'
        '      ["valueA1", "valueB1", ...],\n'
        '      ["valueA2", "valueB2", ...]\n'
        "    ]\n"
        "  }\n"
        "}\n"
        "Do not include extra commentary, code fences, or Markdown."
    )
    return f"{instructions}\n\ndata = {json.dumps(data_payload, ensure_ascii=False, indent=2)}"



