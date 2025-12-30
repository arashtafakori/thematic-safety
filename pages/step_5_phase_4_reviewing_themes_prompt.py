import json
from typing import Any, Dict

def get_step_5_prompt(base_prompt: str, data_payload: Dict[str, Any], part_number: int = 1) -> str:
    """
    Returns the formatted prompt for Step 5 (Phase 4: Reviewing Themes).
    
    Args:
        base_prompt: The user-defined prompt text from the UI.
        data_payload: Dictionary containing data. We expect 'theme_text' key 
                      containing the Markdown text of themes from Phase 3.
        part_number: The part number being processed (1, 2, or 3).
    """
    theme_text = data_payload.get("theme_text", "")
    
    # If no theme text is found, fallback to generic instructions or previous logic
    if not theme_text:
        return f"{base_prompt}\n\n[NO DATA PROVIDED FOR REVIEW]"

    # Construct the final prompt
    formatted_prompt = (
        f"{base_prompt}\n\n"
        f"=== INPUT DATA (CANDIDATE THEMES FROM PHASE 3 - PART {part_number}) ===\n"
        f"{theme_text}\n\n"
        "=== INSTRUCTIONS ===\n"
        "Review the themes provided above based on the criteria defined in the prompt.\n"
        "Ensure you output the review in the requested format, specifically including the 'Verdict:' line.\n"
    )
    
    return formatted_prompt
