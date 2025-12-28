import json
from typing import Any, Dict


def get_default_prompt(base_prompt: str, data_payload: Dict[str, Any]) -> str:
    """
    Returns the formatted prompt for the default case, which expects a Markdown response.
    """
    instructions = (
        f"{base_prompt}\n\n"
        "You are given the user's tabular data as JSON under the `data` key below.\n"
        "Use it to craft a comprehensive response. You may respond in Markdown "
        "with headings, lists, or tables as appropriate. Do not wrap the entire "
        "response in code fences unless explicitly requested."
    )
    return f"{instructions}\n\ndata = {json.dumps(data_payload, ensure_ascii=False, indent=2)}"



