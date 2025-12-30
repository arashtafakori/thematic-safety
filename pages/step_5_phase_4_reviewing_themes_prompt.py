import json
from typing import Any, Dict, List

def get_step_5_prompt(base_prompt: str, data_payload: Dict[str, Any]) -> str:
    """
    Returns the formatted prompt for step 5 (Phase 4: Reviewing Themes).
    This version organizes the data for reviewing candidate themes from Phase 3.
    """
    # Extract columns and rows from the data payload
    columns = data_payload.get("columns", [])
    rows = data_payload.get("rows", [])
    
    # Convert rows to dictionaries for easier processing
    data_dicts = []
    for row in rows:
        if isinstance(row, dict):
            data_dicts.append(row)
        elif isinstance(row, (list, tuple)):
            data_dicts.append({columns[i]: row[i] if i < len(row) else "" for i in range(len(columns))})
    
    # Organize data by themes (assuming themes are in the data from Phase 3)
    # We need to extract themes, their codes, and quotes
    themes_data = []
    
    # Try to find theme-related columns
    theme_columns = [col for col in columns if 'theme' in col.lower() or 'Theme' in col]
    code_columns = [col for col in columns if 'code' in col.lower() or 'Code' in col]
    quote_columns = [col for col in columns if 'quote' in col.lower() or 'Quote' in col]
    
    # If we have explicit theme data, organize it
    if theme_columns and code_columns:
        # Group by theme
        themes_dict = {}
        for item in data_dicts:
            theme_name = ""
            for col in theme_columns:
                if col in item and item[col]:
                    theme_name = item[col]
                    break
            
            if not theme_name:
                continue
                
            if theme_name not in themes_dict:
                themes_dict[theme_name] = {
                    "codes": [],
                    "quotes": []
                }
            
            # Add codes
            for col in code_columns:
                if col in item and item[col]:
                    themes_dict[theme_name]["codes"].append(item[col])
            
            # Add quotes
            for col in quote_columns:
                if col in item and item[col]:
                    themes_dict[theme_name]["quotes"].append(item[col])
        
        # Convert to list format
        for theme_name, theme_data in themes_dict.items():
            themes_data.append({
                "theme_name": theme_name,
                "codes": list(set(theme_data["codes"])),  # Remove duplicates
                "quotes": list(set(theme_data["quotes"]))  # Remove duplicates
            })
    else:
        # Fallback: create dummy themes for testing
        themes_data = [
            {
                "theme_name": "Theme 1: Communication Challenges",
                "codes": ["Code A", "Code B", "Code C"],
                "quotes": ["Patient quote about communication issue 1", "Patient quote about communication issue 2"]
            },
            {
                "theme_name": "Theme 2: Emotional Support Needs",
                "codes": ["Code D", "Code E", "Code F"],
                "quotes": ["Patient quote about emotional need 1", "Patient quote about emotional need 2"]
            }
        ]
    
    instructions = (
        f"{base_prompt}\n\n"
        "You are given candidate themes from Phase 3 (Generating Themes) that need to be reviewed.\n"
        "Each theme includes its name, associated codes, and supporting patient quotes.\n"
        "Your task is to critically evaluate each theme against the review criteria specified in the prompt.\n\n"
        "IMPORTANT: For each theme, you MUST provide a structured review with the following sections:\n"
        "1. === PHASE 4 REVIEW: [Theme Name] ===\n"
        "2. 🔍 1. Coherence & Alignment Check\n"
        "3. ✍️ 2. Name & Description Refinement\n"
        "4. 🗺️ 3. Structural Recommendations (Splits & Merges)\n"
        "5. 🧪 4. Evaluative Summary\n\n"
        "CRITICAL: For the Coherence & Alignment Check, you MUST include a 'Verdict:' line with exactly one of:\n"
        "- 'Verdict: Pass' (if the theme is coherent and well-supported)\n"
        "- 'Verdict: Needs Revision' (if the theme needs refinement)\n"
        "- 'Verdict: Reject' (if the theme should be discarded)\n\n"
        "The overall review is considered SUCCESSFUL only if ALL themes receive 'Verdict: Pass'.\n"
        "If ANY theme has 'Verdict: Needs Revision' or 'Verdict: Reject', the review has FAILED.\n"
        "Respond with the complete structured review for each theme.\n"
    )
    
    data_structure = {
        "themes": themes_data,
        "total_themes": len(themes_data),
        "review_criteria": [
            "Internal Coherence: Are codes/quotes homogeneous and supportive of the central idea?",
            "Thematic Boundary: Is the theme distinct from others?",
            "Oncology Sensitivity: Does it capture oncology-specific experiences?",
            "Subtheme Potential: Should it be split for better nuance?"
        ]
    }
    
    return f"{instructions}\n\ndata = {json.dumps(data_structure, ensure_ascii=False, indent=2)}"
