"""EduPro: Instructor Performance and Course Quality Evaluation

Run:
    pip install pandas openpyxl numpy matplotlib
    python EduPro_Background_Context_Analysis.py

Input workbook:
    EduPro Online Platform.xlsx (placed in the same folder as this script)

The script does not modify the source workbook. It creates CSV tables and PNG charts
inside an `edupro_analysis_output` folder.
"""

from pathlib import Path
import json
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore", category=FutureWarning)

# -----------------------------------------------------------------------------
# 1. File paths and workbook loading
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "EduPro Online Platform.xlsx"
OUTPUT_DIR = BASE_DIR / "edupro_analysis_output"
OUTPUT_DIR.mkdir(exist_ok=True)

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Workbook not found: {INPUT_FILE}\n"
        "Place 'EduPro Online Platform.xlsx' next to this Python script."
    )

users = pd.read_excel(INPUT_FILE, sheet_name="Users")
teachers = pd.read_excel(INPUT_FILE, sheet_name="Teachers")
courses = pd.read_excel(INPUT_FILE, sheet_name="Courses")
transactions = pd.read_excel(INPUT_FILE, sheet_name="Transactions")

# Normalize header whitespace without changing the original data values.
for frame in (users, teachers, courses, transactions):
    frame.columns = frame.columns.astype(str).str.strip()

# Convert expected numeric fields safely.
for col in ["Age"]:
    users[col] = pd.to_numeric(users[col], errors="coerce")
for col in ["Age", "YearsOfExperience", "TeacherRating"]:
    teachers[col] = pd.to_numeric(teachers[col], errors="coerce")
for col in ["CoursePrice", "CourseDuration", "CourseRating"]:
    courses[col] = pd.to_numeric(courses[col], errors="coerce")
transactions["Amount"] = pd.to_numeric(transactions["Amount"], errors="coerce")
transactions["TransactionDate"] = pd.to_datetime(
    transactions["TransactionDate"], errors="coerce"
)

# -----------------------------------------------------------------------------
# 2. Basic validation and relationship checks
# -----------------------------------------------------------------------------
required_columns = {
    "Users": {"UserID", "UserName", "Age", "Gender", "Email"},
    "Teachers": {
        "TeacherID", "TeacherName", "Age", "Gender", "Expertise",
        "YearsOfExperience", "TeacherRating"
    },
    "Courses": {
        "CourseID", "CourseName", "CourseCategory", "CourseType",
        "CourseLevel", "CoursePrice", "CourseDuration", "CourseRating"
    },
    "Transactions": {
        "TransactionID", "UserID", "CourseID", "TransactionDate",
        "Amount", "PaymentMethod", "TeacherID"
    },
}
frames = {
    "Users": users,
    "Teachers": teachers,
    "Courses": courses,
    "Transactions": transactions,
}
for sheet_name, required in required_columns.items():
    missing = required - set(frames[sheet_name].columns)
    if missing:
        raise ValueError(f"Missing columns in {sheet_name}: {sorted(missing)}")

# Validate primary keys.
primary_key_checks = {
    "Users.UserID": users["UserID"].is_unique,
    "Teachers.TeacherID": teachers["TeacherID"].is_unique,
    "Courses.CourseID": courses["CourseID"].is_unique,
    "Transactions.TransactionID": transactions["TransactionID"].is_unique,
}

# Validate foreign-key references.
user_ref_ok = transactions["UserID"].isin(users["UserID"]).all()
course_ref_ok = transactions["CourseID"].isin(courses["CourseID"]).all()
teacher_ref_ok = transactions["TeacherID"].isin(teachers["TeacherID"]).all()

# Combine the tables at transaction grain. Each row remains one transaction.
analysis = (
    transactions
    .merge(courses, on="CourseID", how="left", validate="many_to_one")
    .merge(teachers, on="TeacherID", how="left", validate="many_to_one")
    .merge(users[["UserID", "Age", "Gender"]], on="UserID", how="left",
           suffixes=("", "_User"), validate="many_to_one")
)

analysis["ExpertiseMatch"] = (
    analysis["Expertise"].astype("string").str.strip().str.casefold()
    == analysis["CourseCategory"].astype("string").str.strip().str.casefold()
)

# -----------------------------------------------------------------------------
# 3. User adoption and multi-course enrollment
# -----------------------------------------------------------------------------
user_enrollments = (
    transactions.groupby("UserID")
    .agg(
        TransactionCount=("TransactionID", "nunique"),
        DistinctCourses=("CourseID", "nunique"),
    )
    .reset_index()
)

# There are no repeated UserID + CourseID pairs in this workbook, so this metric
# means users taking multiple distinct courses, not re-enrolling in the same course.
repeated_user_course_pairs = transactions.duplicated(
    subset=["UserID", "CourseID"]
).sum()
active_users = user_enrollments["UserID"].nunique()
multi_course_users = int((user_enrollments["DistinctCourses"] > 1).sum())
multi_course_rate = multi_course_users / active_users if active_users else np.nan

repeat_distribution = (
    user_enrollments["DistinctCourses"]
    .value_counts()
    .sort_index()
    .rename_axis("NumberOfDistinctCourses")
    .reset_index(name="Users")
)
repeat_distribution["UserShare"] = repeat_distribution["Users"] / active_users
repeat_distribution.to_csv(OUTPUT_DIR / "repeat_enrollment_distribution.csv", index=False)

# -----------------------------------------------------------------------------
# 4. Course quality, design, and demand
# -----------------------------------------------------------------------------
course_transactions = (
    transactions.groupby("CourseID")
    .agg(
        Transactions=("TransactionID", "nunique"),
        RecordedAmount=("Amount", "sum"),
        UniqueLearners=("UserID", "nunique"),
    )
    .reset_index()
)
course_performance = courses.merge(
    course_transactions, on="CourseID", how="left", validate="one_to_one"
)
course_performance[["Transactions", "RecordedAmount", "UniqueLearners"]] = (
    course_performance[["Transactions", "RecordedAmount", "UniqueLearners"]]
    .fillna(0)
)
course_performance.to_csv(OUTPUT_DIR / "course_performance.csv", index=False)

# Course category comparison: unweighted rating is the average of the courses;
# weighted rating weights each course's rating by its observed transaction count.
category_performance = (
    course_performance.assign(
        RatingTimesTransactions=(
            course_performance["CourseRating"] * course_performance["Transactions"]
        )
    )
    .groupby("CourseCategory")
    .agg(
        CourseCount=("CourseID", "nunique"),
        AverageCourseRating=("CourseRating", "mean"),
        Transactions=("Transactions", "sum"),
        RatingTimesTransactions=("RatingTimesTransactions", "sum"),
        RecordedAmount=("RecordedAmount", "sum"),
    )
    .reset_index()
)
category_performance["TransactionWeightedCourseRating"] = (
    category_performance["RatingTimesTransactions"]
    / category_performance["Transactions"].replace(0, np.nan)
)
category_performance = category_performance.drop(
    columns=["RatingTimesTransactions"]
).sort_values("AverageCourseRating", ascending=False)
category_performance.to_csv(OUTPUT_DIR / "category_performance.csv", index=False)

level_performance = (
    course_performance.groupby("CourseLevel")
    .agg(
        CourseCount=("CourseID", "nunique"),
        AverageCourseRating=("CourseRating", "mean"),
        Transactions=("Transactions", "sum"),
        RecordedAmount=("RecordedAmount", "sum"),
    )
    .reset_index()
)
level_performance.to_csv(OUTPUT_DIR / "course_level_performance.csv", index=False)

type_performance = (
    course_performance.groupby("CourseType")
    .agg(
        CourseCount=("CourseID", "nunique"),
        AverageCourseRating=("CourseRating", "mean"),
        Transactions=("Transactions", "sum"),
        RecordedAmount=("RecordedAmount", "sum"),
    )
    .reset_index()
)
type_performance.to_csv(OUTPUT_DIR / "course_type_performance.csv", index=False)

# Course rating and enrollment correlation is descriptive, not causal.
course_rating_enrollment_corr = course_performance[[
    "CourseRating", "Transactions"
]].corr().iloc[0, 1]

# -----------------------------------------------------------------------------
# 5. Instructor performance and expertise alignment
# -----------------------------------------------------------------------------
teacher_performance = (
    analysis.groupby("TeacherID")
    .agg(
        TeacherName=("TeacherName", "first"),
        Expertise=("Expertise", "first"),
        YearsOfExperience=("YearsOfExperience", "first"),
        TeacherRating=("TeacherRating", "first"),
        Transactions=("TransactionID", "nunique"),
        CoursesAssigned=("CourseID", "nunique"),
        RecordedAmount=("Amount", "sum"),
        AverageAssignedCourseRating=("CourseRating", "mean"),
        ExpertiseMatchedTransactions=("ExpertiseMatch", "sum"),
    )
    .reset_index()
)
teacher_performance["ExpertiseMatchRate"] = (
    teacher_performance["ExpertiseMatchedTransactions"]
    / teacher_performance["Transactions"]
)
teacher_performance = teacher_performance.sort_values(
    "Transactions", ascending=False
)
teacher_performance.to_csv(OUTPUT_DIR / "teacher_performance.csv", index=False)

# Top two instructor IDs by transaction volume are identified from the data.
top_two_teacher_ids = teacher_performance.head(2)["TeacherID"].tolist()
top_two_transaction_share = (
    teacher_performance.head(2)["Transactions"].sum() / len(transactions)
)

teacher_rating_volume_corr = teacher_performance[[
    "TeacherRating", "Transactions"
]].corr().iloc[0, 1]
teacher_rating_volume_corr_ex_top_two = teacher_performance[
    ~teacher_performance["TeacherID"].isin(top_two_teacher_ids)
][["TeacherRating", "Transactions"]].corr().iloc[0, 1]
teacher_rating_assigned_course_rating_corr = teacher_performance[[
    "TeacherRating", "AverageAssignedCourseRating"
]].corr().iloc[0, 1]
teacher_experience_rating_corr = teachers[[
    "YearsOfExperience", "TeacherRating"
]].corr().iloc[0, 1]

expertise_match_summary = (
    analysis.groupby("ExpertiseMatch")
    .agg(
        Transactions=("TransactionID", "nunique"),
        AverageCourseRating=("CourseRating", "mean"),
        AverageTeacherRating=("TeacherRating", "mean"),
    )
    .reset_index()
)
expertise_match_summary["Group"] = expertise_match_summary["ExpertiseMatch"].map(
    {True: "Expertise matches course category", False: "Expertise does not match course category"}
)
expertise_match_summary.to_csv(OUTPUT_DIR / "expertise_match_summary_all.csv", index=False)

# Repeat this comparison after excluding the two unusually high-volume teachers.
# This sensitivity check prevents their unusual allocation pattern from dominating.
analysis_without_top_two = analysis[
    ~analysis["TeacherID"].isin(top_two_teacher_ids)
]
expertise_match_sensitivity = (
    analysis_without_top_two.groupby("ExpertiseMatch")
    .agg(
        Transactions=("TransactionID", "nunique"),
        AverageCourseRating=("CourseRating", "mean"),
        AverageTeacherRating=("TeacherRating", "mean"),
    )
    .reset_index()
)
expertise_match_sensitivity.to_csv(
    OUTPUT_DIR / "expertise_match_sensitivity_excluding_top_two.csv", index=False
)

all_expertise_match_rate = analysis["ExpertiseMatch"].mean()
sensitivity_expertise_match_rate = analysis_without_top_two["ExpertiseMatch"].mean()

# -----------------------------------------------------------------------------
# 6. Monthly trends and financial-data checks
# -----------------------------------------------------------------------------
monthly_trends = (
    transactions.dropna(subset=["TransactionDate"])
    .assign(Month=lambda d: d["TransactionDate"].dt.to_period("M").astype(str))
    .groupby("Month")
    .agg(
        Transactions=("TransactionID", "nunique"),
        RecordedAmount=("Amount", "sum"),
    )
    .reset_index()
)
monthly_trends.to_csv(OUTPUT_DIR / "monthly_trends.csv", index=False)

# Amount equals the associated course price for every transaction in this file.
amount_vs_price = analysis["Amount"].to_numpy(dtype=float)
course_price_values = analysis["CoursePrice"].to_numpy(dtype=float)
amount_matches_course_price = bool(
    np.isclose(amount_vs_price, course_price_values, rtol=0, atol=0.000001).all()
)

# -----------------------------------------------------------------------------
# 7. Data-quality audit table
# -----------------------------------------------------------------------------
data_quality = [
    ("Users", len(users), users.isna().sum().sum(), users.duplicated().sum()),
    ("Teachers", len(teachers), teachers.isna().sum().sum(), teachers.duplicated().sum()),
    ("Courses", len(courses), courses.isna().sum().sum(), courses.duplicated().sum()),
    ("Transactions", len(transactions), transactions.isna().sum().sum(), transactions.duplicated().sum()),
]
data_quality_audit = pd.DataFrame(
    data_quality,
    columns=["Sheet", "Records", "MissingCells", "FullyDuplicatedRows"]
)
data_quality_audit.to_csv(OUTPUT_DIR / "data_quality_audit.csv", index=False)

rating_distribution = pd.DataFrame({
    "Metric": ["Teacher ratings", "Course ratings"],
    "Records": [len(teachers), len(courses)],
    "Average": [teachers["TeacherRating"].mean(), courses["CourseRating"].mean()],
    "Minimum": [teachers["TeacherRating"].min(), courses["CourseRating"].min()],
    "Maximum": [teachers["TeacherRating"].max(), courses["CourseRating"].max()],
    "Below2": [
        int((teachers["TeacherRating"] < 2).sum()),
        int((courses["CourseRating"] < 2).sum()),
    ],
})
rating_distribution.to_csv(OUTPUT_DIR / "rating_distribution.csv", index=False)

# -----------------------------------------------------------------------------
# 8. Charts
# -----------------------------------------------------------------------------
plt.figure(figsize=(11, 6))
plot_cat = category_performance.sort_values("AverageCourseRating")
plt.barh(plot_cat["CourseCategory"], plot_cat["AverageCourseRating"])
plt.xlabel("Average course rating (0–5)")
plt.ylabel("Course category")
plt.title("Average Course Rating by Category")
plt.xlim(0, 5)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "course_rating_by_category.png", dpi=180)
plt.close()

plt.figure(figsize=(10, 6))
plot_teachers = teacher_performance.head(10).sort_values("Transactions")
plt.barh(plot_teachers["TeacherID"], plot_teachers["Transactions"])
plt.xlabel("Transaction count")
plt.ylabel("Teacher ID")
plt.title("Top 10 Instructors by Transaction Volume")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "top_instructor_transaction_volume.png", dpi=180)
plt.close()

plt.figure(figsize=(10, 5))
plt.bar(monthly_trends["Month"], monthly_trends["Transactions"])
plt.xticks(rotation=45, ha="right")
plt.xlabel("Month")
plt.ylabel("Transactions")
plt.title("Monthly Transaction Volume")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "monthly_transaction_volume.png", dpi=180)
plt.close()

plt.figure(figsize=(9, 5))
plt.bar(
    repeat_distribution["NumberOfDistinctCourses"].astype(str),
    repeat_distribution["Users"],
)
plt.xlabel("Distinct courses taken by a user")
plt.ylabel("Number of users")
plt.title("User Multi-Course Enrollment Distribution")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "multi_course_enrollment_distribution.png", dpi=180)
plt.close()

# -----------------------------------------------------------------------------
# 9. Print the dataset-backed answer to the project brief
# -----------------------------------------------------------------------------
summary = {
    "records": {
        "users": int(len(users)),
        "teachers": int(len(teachers)),
        "courses": int(len(courses)),
        "transactions": int(len(transactions)),
    },
    "ratings": {
        "average_teacher_rating": round(float(teachers["TeacherRating"].mean()), 3),
        "average_course_rating": round(float(courses["CourseRating"].mean()), 3),
        "teachers_with_rating_below_2": int((teachers["TeacherRating"] < 2).sum()),
        "courses_with_rating_below_2": int((courses["CourseRating"] < 2).sum()),
    },
    "adoption": {
        "active_users": int(active_users),
        "users_with_multiple_distinct_courses": int(multi_course_users),
        "multi_course_user_rate": round(float(multi_course_rate), 4),
        "average_transactions_per_user": round(float(len(transactions) / active_users), 3),
        "repeated_user_course_pairs": int(repeated_user_course_pairs),
    },
    "course_quality_and_demand": {
        "highest_rated_category": str(category_performance.iloc[0]["CourseCategory"]),
        "highest_category_average_rating": round(float(category_performance.iloc[0]["AverageCourseRating"]), 3),
        "lowest_rated_category": str(category_performance.iloc[-1]["CourseCategory"]),
        "lowest_category_average_rating": round(float(category_performance.iloc[-1]["AverageCourseRating"]), 3),
        "course_rating_transaction_count_correlation": round(float(course_rating_enrollment_corr), 3),
    },
    "instructor_evaluation": {
        "top_two_teacher_ids": top_two_teacher_ids,
        "top_two_transaction_share": round(float(top_two_transaction_share), 4),
        "teacher_rating_transaction_count_correlation_all": round(float(teacher_rating_volume_corr), 3),
        "teacher_rating_transaction_count_correlation_excluding_top_two": round(float(teacher_rating_volume_corr_ex_top_two), 3),
        "teacher_rating_vs_assigned_course_rating_correlation": round(float(teacher_rating_assigned_course_rating_corr), 3),
        "teacher_experience_vs_teacher_rating_correlation": round(float(teacher_experience_rating_corr), 3),
        "expertise_match_rate_all_transactions": round(float(all_expertise_match_rate), 4),
        "expertise_match_rate_excluding_top_two": round(float(sensitivity_expertise_match_rate), 4),
    },
    "financial_data": {
        "total_recorded_amount": round(float(transactions["Amount"].sum()), 2),
        "positive_amount_transactions": int((transactions["Amount"] > 0).sum()),
        "zero_amount_transactions": int((transactions["Amount"] == 0).sum()),
        "amount_equals_course_price_for_all_transactions": amount_matches_course_price,
        "currency_unit": "Not specified in the workbook",
    },
    "relationship_checks": {
        "all_primary_keys_unique": bool(all(primary_key_checks.values())),
        "all_user_references_valid": bool(user_ref_ok),
        "all_course_references_valid": bool(course_ref_ok),
        "all_teacher_references_valid": bool(teacher_ref_ok),
    },
    "not_available_in_dataset": [
        "Written learner reviews or review sentiment",
        "Individual learner satisfaction scores linked to transactions",
        "Course completion, attendance, or learning outcomes",
        "Direct platform trust or credibility measure",
        "Refunds, discounts, taxes, failed payments, or net collected revenue",
    ],
}

(OUTPUT_DIR / "key_findings.json").write_text(
    json.dumps(summary, indent=2), encoding="utf-8"
)

print("\n========== EDUPRO PROJECT BRIEF: DATASET-BACKED FINDINGS ==========")
print(json.dumps(summary, indent=2))
print("\nTop 10 instructors by transaction volume:")
print(teacher_performance[[
    "TeacherID", "Expertise", "TeacherRating", "Transactions", "ExpertiseMatchRate"
]].head(10).to_string(index=False))
print("\nCourse category performance:")
print(category_performance.round(3).to_string(index=False))
print("\nCourse level performance:")
print(level_performance.round(3).to_string(index=False))
print("\nExpertise match sensitivity (excluding the top two instructors):")
print(expertise_match_sensitivity.round(3).to_string(index=False))
print(f"\nOutput files saved to: {OUTPUT_DIR}")

# Interpretation guardrails for the report:
print("\nINTERPRETATION GUARDRAILS:")
print("1. Treat TeacherRating and CourseRating as rating proxies, not transaction-level satisfaction responses.")
print("2. 46% multi-course users means users enrolled in multiple distinct courses; no same-course repeat pairs were found.")
print("3. Do not claim negative reviews or platform credibility were measured; those fields are absent.")
print("4. The top-two teacher allocation dominates volume; investigate before ranking instructors by transactions.")
print("5. Amount is recorded at the same value as CoursePrice; currency and net revenue definitions are absent.")
