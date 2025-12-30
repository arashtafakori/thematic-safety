import json
from typing import Any, Dict

def get_step_4_prompt(base_prompt: str, data_payload: Dict[str, Any]) -> str:
    """
    Returns the formatted prompt for step 4, which expects a themes markdown structure.
    This version organizes the data for three-part theming:
    1. All codes together (general theming)
    2. Codes grouped by Year
    3. Codes grouped by Year and Department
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
    
    # Organize data for three-part theming
    organized_data = {
        "all_codes": [],
        "by_year": {},
        "by_year_and_department": {}
    }
    
    for item in data_dicts:
        code_name = item.get("Code Name", "")
        year = item.get("Year", "")
        department = item.get("Department", "")
        
        if not code_name:
            continue
            
        # Add to all codes
        organized_data["all_codes"].append(code_name)
        
        # Add to year grouping
        if year:
            if year not in organized_data["by_year"]:
                organized_data["by_year"][year] = []
            organized_data["by_year"][year].append(code_name)
            
            # Add to year and department grouping
            if department:
                if year not in organized_data["by_year_and_department"]:
                    organized_data["by_year_and_department"][year] = {}
                if department not in organized_data["by_year_and_department"][year]:
                    organized_data["by_year_and_department"][year][department] = []
                organized_data["by_year_and_department"][year][department].append(code_name)
    
    instructions = (
        f"{base_prompt}\n\n"
        "You are given the user's coding data organized for three-part theming analysis.\n"
        "The data is structured as follows:\n"
        "1. ALL CODES: All codes from the dataset without grouping\n"
        "2. BY YEAR: Codes grouped by Year\n"
        "3. BY YEAR AND DEPARTMENT: Codes grouped by both Year and Department\n\n"
        "Perform thematic analysis separately for each of these three groupings as specified in the prompt.\n"
        "Transform it according to the instructions above and respond with the structured Markdown themes.\n"
    )
    
    data_structure = {
        "all_codes": organized_data["all_codes"],
        "by_year": organized_data["by_year"],
        "by_year_and_department": organized_data["by_year_and_department"]
    }
    
    return f"{instructions}\n\ndata = {json.dumps(data_structure, ensure_ascii=False, indent=2)}"