import json
from typing import Any, Dict

def get_step_6_prompt(base_prompt: str, data_payload: Dict[str, Any], part_number: int = 1) -> str:
    """
    Returns the formatted prompt for Step 6 (Phase 5: Defining and Naming Themes).
    
    Args:
        base_prompt: The user-defined prompt text from the UI.
        data_payload: Dictionary containing data. We expect 'theme_text' key 
                      containing the Markdown text of themes from Phase 3 (or 4).
        part_number: The part number being processed (1, 2, or 3).
    """
    theme_text = data_payload.get("theme_text", "")
    
    if not theme_text:
        return f"{base_prompt}\n\n[NO DATA PROVIDED FOR ANALYSIS]"

    # Construct the final prompt
    formatted_prompt = (
        f"{base_prompt}\n\n"
        f"=== INPUT DATA (THEMES TO BE ANALYZED - PART {part_number}) ===\n"
        f"{theme_text}\n\n"
        "=== FINAL INSTRUCTIONS ===\n"
        "Finalize each theme by crafting a story, setting boundaries, and selecting evidence.\n"
        "Follow the 'Required Output Format' strictly for each theme.\n"
    )
    
    return formatted_prompt

