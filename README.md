# Thematic - Patient Complaint Analysis Application

A Python desktop application for analyzing patient complaints in hospitals using thematic analysis methodology.

## Features

- **Excel File Import**: Load patient complaint data from Excel files
- **Braun & Clarke Thematic Analysis**: Step-by-step workflow for thematic analysis
- **Data Visualization**: View raw data and analysis results
- **User-friendly Interface**: Intuitive 2-column layout with phase navigation

## Requirements

- Python 3.7+
- pandas
- openpyxl

## Installation

1. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. Run the application:
```bash
python main.py
```

2. Click "Choose File" to select an Excel file containing patient complaint data
3. The Excel file should have 3 columns:
   - **Year**: The year of the complaint (e.g., "2012")
   - **Department**: The hospital department (e.g., "داروخانه")
   - **Quote**: The complaint text (e.g., "توضیحات پزشک در مورد بیماری کم می باشد.")

4. Use the "Braun & Clarke Steps" buttons to navigate through the analysis phases

## Development

To run in debug mode:
1. Open the project in VS Code
2. Ensure you have selected a Python interpreter (Ctrl+Shift+P → "Python: Select Interpreter")
3. Go to Run and Debug (Ctrl+Shift+D)
4. Select "Python: Thematic App" configuration
5. Press F5 or click the Run button

## Project Structure

- `main.py`: Main application file
- `requirements.txt`: Python dependencies
- `.vscode/launch.json`: VS Code debugging configuration
- `README.md`: This documentation file

## Sample Data Format

The Excel file should contain patient complaint data in this format:

| Year | Department | Quote |
|------|------------|--------|
| 2012 | داروخانه | توضیحات پزشک در مورد بیماری کم می باشد. |
| 2013 | آزمایشگاه | زمان انتظار برای نوبت طولانی است. |
| 2014 | اورژانس | برخورد پرسنل مناسب نبود. |

## Analysis Phases

The application follows Braun & Clarke's 6-phase thematic analysis approach:

1. **Standard raw data**: View and explore the raw complaint data
2. **Phase 1 - Familiarization**: Read and re-read the data
3. **Phase 2 - Coding**: Code interesting features systematically
4. **Phase 3 - Generating Themes**: Collate codes into potential themes
5. **Phase 4 - Reviewing Themes**: Check themes against the dataset
6. **Phase 5 - Defining and Naming Themes**: Define and name themes
7. **Phase 6 - Writing Up**: Produce the final report
