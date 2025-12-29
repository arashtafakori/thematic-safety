import json
from typing import Any, Dict

def get_step_4_prompt(base_prompt: str, data_payload: Dict[str, Any]) -> str:
    """
    Returns the formatted prompt for step 4, which expects a themes markdown structure.
    """
    instructions = (
        f"{base_prompt}\n\n"
        "You are given the user's tabular data (specifically the coding table from the previous phase) as JSON under the `data` key below.\n"
        "Transform it according to the instructions above and respond with the structured Markdown themes.\n"
    )
    return f"{instructions}\n\ndata = {json.dumps(data_payload, ensure_ascii=False, indent=2)}"

