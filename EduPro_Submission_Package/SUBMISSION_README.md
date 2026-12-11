# EduPro Submission Package

Project: Instructor Performance and Course Quality Evaluation on EduPro  
Program context: Unified Mentor  
Source: `EduPro Online Platform.xlsx` (four sheets: Users, Teachers, Courses, Transactions)

## Deliverables

1. **Research paper and EDA report**
   - `EduPro_Research_Paper_EDA_Report.docx`
   - `EduPro_Research_Paper_EDA_Report.pdf`
2. **Streamlit live-analytics dashboard project**
   - `EduPro_Streamlit_Dashboard.zip`
3. **Executive summary for government stakeholders**
   - `EduPro_Executive_Summary_Government_Stakeholders.docx`
   - `EduPro_Executive_Summary_Government_Stakeholders.pdf`

## Dashboard launch

Extract `EduPro_Streamlit_Dashboard.zip`, open the extracted folder in VS Code, then run:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

The project contains the workbook, Streamlit app, data-processing module, requirements, and README.

## Key interpretation safeguards

- `TeacherRating` is instructor-level; `CourseRating` is course-level.
- Instructor-course pairs are derived from transaction records and are not a verified official teaching-assignment roster.
- Transaction counts measure recorded activity, not teaching quality.
- Two instructors account for 60.86% of transactions; this concentration must be investigated before any high-stakes use of instructor rankings.
- The workbook has no written reviews, survey satisfaction data, course completion, assessments, learning gains, or longitudinal rating history.
- The workbook does not document the currency or accounting meaning of `Amount`.

## Supporting analysis outputs

CSV tables and a JSON file of recalculated metrics are included in this package for traceability. Charts are embedded in the research report.

All results were recalculated from the supplied workbook. No external data was used.
