# EduPro Instructor Performance & Course Quality Dashboard

An interactive Streamlit dashboard built for the Unified Mentor EduPro project.

## Features

- Instructor performance leaderboard with selectable ranking metric
- Teaching experience vs instructor rating scatter plot
- Teaching experience vs average transaction-linked course rating scatter plot
- Course quality heatmap by category and course level
- Course category and level comparisons
- Expertise-wise instructor and linked-course comparisons
- Expertise, category, level, instructor-rating, and course-rating filters
- CSV downloads for filtered instructor and course tables
- Workbook validation and transaction-reference checks
- Optional upload of a replacement `.xlsx` workbook

## Project structure

```text
EduPro_Streamlit_Dashboard/
├── app.py
├── edupro_data.py
├── requirements.txt
├── README.md
├── .streamlit/
│   └── config.toml
└── EduPro Online Platform.xlsx
```

## Run locally (Windows)

Open this folder in VS Code, then run the following commands in the terminal:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

On Windows, you can alternatively double-click `run_dashboard.bat`. Streamlit will print a local URL, usually `http://localhost:8501`.

## Run locally (macOS/Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

You can also run `./run_dashboard.sh`.

## Data handling and analytical definitions

- `TeacherRating` is an instructor-level field from the Teachers sheet.
- `CourseRating` is a course-level field from the Courses sheet.
- Instructor-course links are derived from distinct `(TeacherID, CourseID)` combinations observed in Transactions. This is not a verified official teaching-assignment roster.
- Average linked course rating is calculated as an unweighted mean across distinct transaction-observed instructor-course pairs for each instructor.
- Transaction count is a measure of recorded transaction activity, not a direct measure of instructor quality.
- Exact expertise alignment compares `Teachers.Expertise` with `Courses.CourseCategory` as text. It is a proxy and not a semantic subject-matter assessment.

## Workbook

The provided `EduPro Online Platform.xlsx` is bundled in this folder so the app runs immediately. Use the sidebar uploader to test a different workbook with the same four-sheet schema:

- `Users`
- `Teachers`
- `Courses`
- `Transactions`

## Notes

The app does not infer learner satisfaction, teaching effectiveness, course completion, or learning gains because those measures are not present in the supplied workbook.
