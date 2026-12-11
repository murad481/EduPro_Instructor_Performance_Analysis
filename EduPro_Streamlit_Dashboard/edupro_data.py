"""Data loading and analytical helpers for the EduPro Streamlit dashboard."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import BinaryIO, Union

import numpy as np
import pandas as pd

WorkbookSource = Union[str, Path, bytes, bytearray, BinaryIO]

REQUIRED_COLUMNS = {
    "Users": {"UserID", "Age", "Gender"},
    "Teachers": {
        "TeacherID", "TeacherName", "Age", "Gender", "Expertise",
        "YearsOfExperience", "TeacherRating",
    },
    "Courses": {
        "CourseID", "CourseName", "CourseCategory", "CourseType",
        "CourseLevel", "CoursePrice", "CourseDuration", "CourseRating",
    },
    "Transactions": {
        "TransactionID", "UserID", "CourseID", "TeacherID",
        "TransactionDate", "Amount", "PaymentMethod",
    },
}


def _excel_source(source: WorkbookSource):
    if isinstance(source, (bytes, bytearray)):
        return BytesIO(source)
    return source


def load_workbook(source: WorkbookSource) -> dict[str, pd.DataFrame]:
    """Load the four expected sheets and validate their schemas."""
    sheets = pd.read_excel(_excel_source(source), sheet_name=None, engine="openpyxl")
    missing_sheets = set(REQUIRED_COLUMNS) - set(sheets)
    if missing_sheets:
        raise ValueError(f"Workbook is missing required sheets: {', '.join(sorted(missing_sheets))}")

    result: dict[str, pd.DataFrame] = {}
    for sheet_name, required in REQUIRED_COLUMNS.items():
        frame = sheets[sheet_name].copy()
        missing_columns = required - set(frame.columns)
        if missing_columns:
            raise ValueError(
                f"Sheet '{sheet_name}' is missing required columns: "
                f"{', '.join(sorted(missing_columns))}"
            )
        result[sheet_name] = frame

    # Normalize key text and core numeric/date fields without silently filling values.
    for sheet_name, key_columns in {
        "Users": ["UserID", "Gender"],
        "Teachers": ["TeacherID", "TeacherName", "Gender", "Expertise"],
        "Courses": ["CourseID", "CourseName", "CourseCategory", "CourseLevel", "CourseType"],
        "Transactions": ["TransactionID", "UserID", "CourseID", "TeacherID", "PaymentMethod"],
    }.items():
        for column in key_columns:
            result[sheet_name][column] = result[sheet_name][column].astype("string").str.strip()

    for column in ["Age", "YearsOfExperience", "TeacherRating"]:
        result["Teachers"][column] = pd.to_numeric(result["Teachers"][column], errors="coerce")
    for column in ["Age"]:
        result["Users"][column] = pd.to_numeric(result["Users"][column], errors="coerce")
    for column in ["CoursePrice", "CourseDuration", "CourseRating"]:
        result["Courses"][column] = pd.to_numeric(result["Courses"][column], errors="coerce")
    result["Transactions"]["Amount"] = pd.to_numeric(result["Transactions"]["Amount"], errors="coerce")
    result["Transactions"]["TransactionDate"] = pd.to_datetime(
        result["Transactions"]["TransactionDate"], errors="coerce"
    )
    return result


def build_analysis(sheets: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame | dict]:
    """Build transaction-level and distinct instructor-course analytical tables.

    TeacherRating is retained as an instructor-level attribute. CourseRating is
    retained as a course-level attribute. Neither is substituted for the other.
    """
    users = sheets["Users"].copy()
    teachers = sheets["Teachers"].copy()
    courses = sheets["Courses"].copy()
    transactions = sheets["Transactions"].copy()

    # Referential integrity checks before merges.
    valid_user_ids = set(users["UserID"].dropna())
    valid_teacher_ids = set(teachers["TeacherID"].dropna())
    valid_course_ids = set(courses["CourseID"].dropna())

    invalid_tx_user = int((~transactions["UserID"].isin(valid_user_ids)).sum())
    invalid_tx_teacher = int((~transactions["TeacherID"].isin(valid_teacher_ids)).sum())
    invalid_tx_course = int((~transactions["CourseID"].isin(valid_course_ids)).sum())

    # One transaction-level row per transaction.
    tx_enriched = (
        transactions
        .merge(teachers, on="TeacherID", how="left", validate="many_to_one")
        .merge(courses, on="CourseID", how="left", validate="many_to_one")
        .merge(users[["UserID", "Age", "Gender"]], on="UserID", how="left", validate="many_to_one", suffixes=("", "_User"))
    )

    # Distinct transaction-observed teacher-course links. These are not a
    # verified official teaching-allocation table; they are derived from transactions.
    pair_columns = [
        "TeacherID", "TeacherName", "Expertise", "YearsOfExperience", "TeacherRating",
        "CourseID", "CourseName", "CourseCategory", "CourseLevel", "CourseRating",
    ]
    teacher_course_pairs = tx_enriched[pair_columns].drop_duplicates(
        subset=["TeacherID", "CourseID"]
    ).copy()
    teacher_course_pairs["ExpertiseMatch"] = (
        teacher_course_pairs["Expertise"].str.casefold()
        == teacher_course_pairs["CourseCategory"].str.casefold()
    )

    transaction_counts = (
        transactions.groupby("TeacherID", dropna=False)
        .agg(TransactionCount=("TransactionID", "nunique"),
             UniqueLearners=("UserID", "nunique"))
        .reset_index()
    )
    pair_metrics = (
        teacher_course_pairs.groupby("TeacherID", dropna=False)
        .agg(
            LinkedCourseCount=("CourseID", "nunique"),
            AvgLinkedCourseRating=("CourseRating", "mean"),
            ExpertiseMatchPct=("ExpertiseMatch", "mean"),
        )
        .reset_index()
    )
    teacher_metrics = (
        teachers
        .merge(transaction_counts, on="TeacherID", how="left", validate="one_to_one")
        .merge(pair_metrics, on="TeacherID", how="left", validate="one_to_one")
    )
    for column in ["TransactionCount", "UniqueLearners", "LinkedCourseCount"]:
        teacher_metrics[column] = teacher_metrics[column].fillna(0).astype(int)

    # Each instructor contributes one row to expertise-level averages. This avoids
    # giving higher-transaction instructors extra weight in the expertise summary.
    expertise_summary = (
        teacher_metrics.groupby("Expertise", dropna=False)
        .agg(
            InstructorCount=("TeacherID", "nunique"),
            AvgTeacherRating=("TeacherRating", "mean"),
            MedianTeacherRating=("TeacherRating", "median"),
            AvgExperienceYears=("YearsOfExperience", "mean"),
            AvgLinkedCourseRating=("AvgLinkedCourseRating", "mean"),
            AvgTransactionsPerInstructor=("TransactionCount", "mean"),
            AvgExpertiseMatchPct=("ExpertiseMatchPct", "mean"),
        )
        .reset_index()
        .sort_values("AvgTeacherRating", ascending=False)
    )

    quality_by_category = (
        courses.groupby("CourseCategory", dropna=False)
        .agg(CourseCount=("CourseID", "nunique"), AvgCourseRating=("CourseRating", "mean"),
             MedianCourseRating=("CourseRating", "median"))
        .reset_index()
        .sort_values("AvgCourseRating", ascending=False)
    )

    duplicate_ids = {
        "Users": int(users["UserID"].duplicated().sum()),
        "Teachers": int(teachers["TeacherID"].duplicated().sum()),
        "Courses": int(courses["CourseID"].duplicated().sum()),
        "Transactions": int(transactions["TransactionID"].duplicated().sum()),
    }
    top_two_share = float(
        teacher_metrics["TransactionCount"].nlargest(2).sum()
        / max(int(transactions["TransactionID"].nunique()), 1)
    )
    missing_values = {name: int(frame.isna().sum().sum()) for name, frame in {"Users": users, "Teachers": teachers, "Courses": courses, "Transactions": transactions}.items()}
    quality = {
        "users": len(users),
        "teachers": len(teachers),
        "courses": len(courses),
        "transactions": len(transactions),
        "transaction_rows_after_join": len(tx_enriched),
        "distinct_teacher_course_pairs": len(teacher_course_pairs),
        "invalid_transaction_user_refs": invalid_tx_user,
        "invalid_transaction_teacher_refs": invalid_tx_teacher,
        "invalid_transaction_course_refs": invalid_tx_course,
        "duplicate_primary_keys": duplicate_ids,
        "missing_values": missing_values,
        "top_two_teacher_transaction_share": top_two_share,
    }
    return {
        "users": users,
        "teachers": teachers,
        "courses": courses,
        "transactions": transactions,
        "tx_enriched": tx_enriched,
        "teacher_course_pairs": teacher_course_pairs,
        "teacher_metrics": teacher_metrics,
        "expertise_summary": expertise_summary,
        "quality_by_category": quality_by_category,
        "quality": quality,
    }


def filtered_analysis(
    analysis: dict,
    expertise: list[str] | None = None,
    categories: list[str] | None = None,
    levels: list[str] | None = None,
    teacher_rating_range: tuple[float, float] = (1.0, 5.0),
    course_rating_range: tuple[float, float] = (1.0, 5.0),
) -> dict[str, pd.DataFrame]:
    """Apply dashboard filters consistently to teachers, courses and links."""
    teachers = analysis["teachers"].copy()
    courses = analysis["courses"].copy()

    if expertise is not None:
        teachers = teachers[teachers["Expertise"].isin(expertise)]
    teachers = teachers[teachers["TeacherRating"].between(*teacher_rating_range, inclusive="both")]

    if categories is not None:
        courses = courses[courses["CourseCategory"].isin(categories)]
    if levels is not None:
        courses = courses[courses["CourseLevel"].isin(levels)]
    courses = courses[courses["CourseRating"].between(*course_rating_range, inclusive="both")]

    teacher_ids = set(teachers["TeacherID"])
    course_ids = set(courses["CourseID"])
    pairs = analysis["teacher_course_pairs"]
    pairs = pairs[pairs["TeacherID"].isin(teacher_ids) & pairs["CourseID"].isin(course_ids)].copy()

    tx = analysis["tx_enriched"]
    tx = tx[tx["TeacherID"].isin(teacher_ids) & tx["CourseID"].isin(course_ids)].copy()

    transaction_counts = (
        tx.groupby("TeacherID").agg(
            TransactionCount=("TransactionID", "nunique"),
            UniqueLearners=("UserID", "nunique"),
        ).reset_index()
    )
    pair_metrics = (
        pairs.groupby("TeacherID").agg(
            LinkedCourseCount=("CourseID", "nunique"),
            AvgLinkedCourseRating=("CourseRating", "mean"),
            ExpertiseMatchPct=("ExpertiseMatch", "mean"),
        ).reset_index()
    )
    teacher_metrics = (
        teachers.merge(transaction_counts, on="TeacherID", how="left")
        .merge(pair_metrics, on="TeacherID", how="left")
    )
    for column in ["TransactionCount", "UniqueLearners", "LinkedCourseCount"]:
        teacher_metrics[column] = teacher_metrics[column].fillna(0).astype(int)

    expertise_summary = (
        teacher_metrics.groupby("Expertise", dropna=False)
        .agg(
            InstructorCount=("TeacherID", "nunique"),
            AvgTeacherRating=("TeacherRating", "mean"),
            AvgExperienceYears=("YearsOfExperience", "mean"),
            AvgLinkedCourseRating=("AvgLinkedCourseRating", "mean"),
            AvgTransactionsPerInstructor=("TransactionCount", "mean"),
            AvgExpertiseMatchPct=("ExpertiseMatchPct", "mean"),
        ).reset_index().sort_values("AvgTeacherRating", ascending=False)
    )
    category_summary = (
        courses.groupby("CourseCategory", dropna=False)
        .agg(CourseCount=("CourseID", "nunique"), AvgCourseRating=("CourseRating", "mean"))
        .reset_index().sort_values("AvgCourseRating", ascending=False)
    )
    return {
        "teachers": teachers,
        "courses": courses,
        "pairs": pairs,
        "transactions": tx,
        "teacher_metrics": teacher_metrics,
        "expertise_summary": expertise_summary,
        "category_summary": category_summary,
    }
