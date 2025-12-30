import json
from typing import Any, Dict

def get_step_4_prompt(base_prompt: str, data_payload: Dict[str, Any], part_number: int = None) -> str:
    """
    Returns the formatted prompt for step 4.
    
    If part_number is provided (1, 2, or 3), it generates a prompt specific to that part
    with only the relevant data and instructions.
    
    If part_number is None, it generates the full prompt with all data (legacy behavior).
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
    
    # Organize data
    organized_data = {}
    
    # We always iterate to build the structure, but we'll filter what we include in the final JSON
    all_codes = []
    by_year = {}
    by_year_and_department = {}
    
    for item in data_dicts:
        code_name = item.get("Code Name", "")
        year = item.get("Year", "")
        department = item.get("Department", "")
        
        if not code_name:
            continue
            
        # Add to all codes
        all_codes.append(code_name)
        
        # Add to year grouping
        if year:
            if year not in by_year:
                by_year[year] = []
            by_year[year].append(code_name)
            
            # Add to year and department grouping
            if department:
                if year not in by_year_and_department:
                    by_year_and_department[year] = {}
                if department not in by_year_and_department[year]:
                    by_year_and_department[year][department] = []
                by_year_and_department[year][department].append(code_name)
    
    # Select data based on part_number
    if part_number == 1:
        organized_data = {"all_codes": all_codes}
        part_instruction = (
            "⚠️ IMPORTANT: You are currently performing ONLY PART 1 of the analysis.\n"
            "Focus ONLY on 'GENERAL THEMING (ALL CODES)'.\n"
            "Ignore instructions for Part 2 and Part 3.\n"
            "Your response should ONLY contain the '=== PART 1: GENERAL THEMING (ALL CODES) ===' section."
        )
    elif part_number == 2:
        organized_data = {"by_year": by_year}
        part_instruction = (
            "⚠️ IMPORTANT: You are currently performing ONLY PART 2 of the analysis.\n"
            "Focus ONLY on 'YEAR-BASED THEMING'.\n"
            "Ignore instructions for Part 1 and Part 3.\n"
            "Your response should ONLY contain the '=== PART 2: YEAR-BASED THEMING ===' section."
        )
    elif part_number == 3:
        organized_data = {"by_year_and_department": by_year_and_department}
        part_instruction = (
            "⚠️ IMPORTANT: You are currently performing ONLY PART 3 of the analysis.\n"
            "Focus ONLY on 'YEAR-AND-DEPARTMENT THEMING'.\n"
            "Ignore instructions for Part 1 and Part 2.\n"
            "Your response should ONLY contain the '=== PART 3: YEAR-AND-DEPARTMENT THEMING ===' section."
        )
    else:
        # Default / Full
        organized_data = {
            "all_codes": all_codes,
            "by_year": by_year,
            "by_year_and_department": by_year_and_department
        }
        part_instruction = ""

    instructions = (
        f"{base_prompt}\n\n"
        "You are given the user's coding data organized for thematic analysis.\n"
        f"{part_instruction}\n"
        "Transform it according to the instructions above and respond with the structured Markdown themes.\n"
    )
    
    return f"{instructions}\n\ndata = {json.dumps(organized_data, ensure_ascii=False, indent=2)}"
