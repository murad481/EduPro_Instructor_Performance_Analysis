from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from edupro_data import build_analysis, filtered_analysis, load_workbook

APP_DIR = Path(__file__).resolve().parent
DEFAULT_WORKBOOK = APP_DIR / "EduPro Online Platform.xlsx"

st.set_page_config(
    page_title="EduPro | Instructor & Course Quality",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# Styling
# -----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.6rem; padding-bottom: 2.2rem; max-width: 1500px;}
    [data-testid="stSidebar"] {background: #f6f8fc;}
    .hero {padding: 1.35rem 1.55rem; border-radius: 18px; background: linear-gradient(115deg,#10244b 0%,#174ea6 58%,#2877d9 100%); color: white; margin-bottom: 1.1rem;}
    .hero h1 {font-size: 2rem; line-height: 1.15; margin: 0 0 .35rem 0; color: white;}
    .hero p {margin: 0; color: #e4edff; font-size: .98rem;}
    .section-kicker {font-size: .75rem; letter-spacing: .10em; text-transform: uppercase; color: #4775bb; font-weight: 700; margin-bottom: .3rem;}
    .insight {padding: .85rem 1rem; border: 1px solid #dbe6f5; border-left: 4px solid #2877d9; border-radius: 10px; background: #f7faff; margin: .4rem 0 .8rem 0;}
    .warning {padding: .85rem 1rem; border: 1px solid #f1d7a8; border-left: 4px solid #d99018; border-radius: 10px; background: #fffaf0; margin: .4rem 0 .8rem 0;}
    div[data-testid="stMetric"] {background: #ffffff; border: 1px solid #e6ebf3; padding: .8rem 1rem; border-radius: 12px; box-shadow: 0 1px 2px rgba(20,40,80,.04);}
    div[data-testid="stMetricLabel"] {color: #66758c;}
    h2, h3 {color: #14213d;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner="Loading and validating EduPro workbook...")
def cached_analysis(file_bytes: bytes | None, file_path: str | None):
    source = file_bytes if file_bytes is not None else file_path
    sheets = load_workbook(source)
    return build_analysis(sheets)


def fmt_num(value, digits=2):
    if pd.isna(value):
        return "—"
    return f"{value:,.{digits}f}"


def style_fig(fig, height=420):
    fig.update_layout(
        height=height,
        margin=dict(l=12, r=12, t=55, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial, sans-serif", color="#34445d"),
        title=dict(x=0.02, xanchor="left", font=dict(size=17, color="#172744")),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=True, gridcolor="#edf1f7", zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#edf1f7", zeroline=False)
    return fig


def empty_chart_message(message="No records match the current filters."):
    st.info(message)


# -----------------------------------------------------------------------------
# Load workbook (bundled by default; optional upload for a different version)
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🎓 EduPro Analytics")
    st.caption("Instructor performance & course quality")
    uploaded_workbook = st.file_uploader(
        "Use another EduPro workbook", type=["xlsx"], help="Leave empty to use the workbook bundled with this app."
    )

    if uploaded_workbook is not None:
        workbook_bytes = uploaded_workbook.getvalue()
        workbook_path = None
    elif DEFAULT_WORKBOOK.exists():
        workbook_bytes = None
        workbook_path = str(DEFAULT_WORKBOOK)
    else:
        workbook_bytes = None
        workbook_path = None

    if workbook_path is None and workbook_bytes is None:
        st.error("EduPro Online Platform.xlsx was not found. Upload the workbook to continue.")
        st.stop()

try:
    analysis = cached_analysis(workbook_bytes, workbook_path)
except Exception as exc:
    st.error(f"Could not load the workbook: {exc}")
    st.stop()

teachers_all = analysis["teachers"]
courses_all = analysis["courses"]
quality = analysis["quality"]

# -----------------------------------------------------------------------------
# Sidebar filters
# -----------------------------------------------------------------------------
with st.sidebar:
    st.divider()
    st.markdown("### Interactive filters")
    expertise_options = sorted(teachers_all["Expertise"].dropna().unique().tolist())
    category_options = sorted(courses_all["CourseCategory"].dropna().unique().tolist())
    level_options = sorted(courses_all["CourseLevel"].dropna().unique().tolist())

    selected_expertise = st.multiselect("Instructor expertise", expertise_options, default=expertise_options)
    selected_categories = st.multiselect("Course category", category_options, default=category_options)
    selected_levels = st.multiselect("Course level", level_options, default=level_options)

    teacher_rating_range = st.slider(
        "Instructor rating range", min_value=1.0, max_value=5.0,
        value=(1.0, 5.0), step=0.05, help="Filters instructors using TeacherRating."
    )
    course_rating_range = st.slider(
        "Course rating range", min_value=1.0, max_value=5.0,
        value=(1.0, 5.0), step=0.05, help="Filters courses using CourseRating."
    )

    st.divider()
    st.caption("Filters apply across the instructor, course, and transaction-linked views.")

filtered = filtered_analysis(
    analysis,
    expertise=selected_expertise,
    categories=selected_categories,
    levels=selected_levels,
    teacher_rating_range=teacher_rating_range,
    course_rating_range=course_rating_range,
)

teachers = filtered["teachers"]
courses = filtered["courses"]
pairs = filtered["pairs"]
transactions = filtered["transactions"]
teacher_metrics = filtered["teacher_metrics"]

# -----------------------------------------------------------------------------
# Header
# -----------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero">
      <div class="section-kicker" style="color:#b9d3ff">UNIFIED MENTOR · DATA ANALYTICS PROJECT</div>
      <h1>Instructor Performance &amp; Course Quality</h1>
      <p>Explore instructor ratings, teaching experience, course quality, expertise alignment, and transaction-linked enrollment activity.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.caption(
    f"Showing {len(teachers):,} of {len(teachers_all):,} instructors · "
    f"{len(courses):,} of {len(courses_all):,} courses · "
    f"{len(transactions):,} of {quality['transactions']:,} transactions"
)

# Main tabs
overview_tab, instructor_tab, course_tab, expertise_tab, quality_tab = st.tabs(
    ["Overview", "Instructor leaderboard", "Course quality", "Expertise insights", "Data quality"]
)

# -----------------------------------------------------------------------------
# Overview
# -----------------------------------------------------------------------------
with overview_tab:
    st.markdown("<div class='section-kicker'>Platform snapshot</div>", unsafe_allow_html=True)
    metric_cols = st.columns(4)
    metric_cols[0].metric("Instructors", f"{len(teachers):,}")
    metric_cols[1].metric("Average instructor rating", fmt_num(teachers["TeacherRating"].mean()) if not teachers.empty else "—")
    metric_cols[2].metric("Courses", f"{len(courses):,}")
    metric_cols[3].metric("Average course rating", fmt_num(courses["CourseRating"].mean()) if not courses.empty else "—")
    activity_cols = st.columns(2)
    activity_cols[0].metric("Transactions in current view", f"{len(transactions):,}")
    activity_cols[1].metric("Distinct instructor-course links", f"{len(pairs):,}")

    left, right = st.columns(2)
    with left:
        if not teachers.empty:
            fig = px.histogram(
                teachers, x="TeacherRating", nbins=12,
                title="Instructor rating distribution",
                labels={"TeacherRating": "Instructor rating", "count": "Number of instructors"},
                color_discrete_sequence=["#2877d9"],
            )
            fig.update_traces(hovertemplate="Rating: %{x:.2f}<br>Instructors: %{y}<extra></extra>")
            st.plotly_chart(style_fig(fig, 360), use_container_width=True, config={"displayModeBar": False})
        else:
            empty_chart_message()
    with right:
        if not courses.empty:
            fig = px.histogram(
                courses, x="CourseRating", nbins=12,
                title="Course rating distribution",
                labels={"CourseRating": "Course rating", "count": "Number of courses"},
                color_discrete_sequence=["#16a085"],
            )
            st.plotly_chart(style_fig(fig, 360), use_container_width=True, config={"displayModeBar": False})
        else:
            empty_chart_message()

    left, right = st.columns([1.05, 1])
    with left:
        if not transactions.empty:
            monthly = transactions.dropna(subset=["TransactionDate"]).copy()
            monthly["Month"] = monthly["TransactionDate"].dt.to_period("M").astype(str)
            monthly = monthly.groupby("Month").size().reset_index(name="Transactions")
            fig = px.line(
                monthly, x="Month", y="Transactions", markers=True,
                title="Monthly transaction activity",
                color_discrete_sequence=["#2877d9"],
            )
            st.plotly_chart(style_fig(fig, 350), use_container_width=True, config={"displayModeBar": False})
        else:
            empty_chart_message()
    with right:
        st.markdown("#### Quick observations")
        if not teacher_metrics.empty:
            top_teacher = teacher_metrics.sort_values("TeacherRating", ascending=False).iloc[0]
            st.markdown(
                f"<div class='insight'><b>Highest instructor rating in current view</b><br>"
                f"{top_teacher['TeacherName']} · {top_teacher['TeacherRating']:.2f}/5</div>",
                unsafe_allow_html=True,
            )
        if not courses.empty:
            best_category = courses.groupby("CourseCategory")["CourseRating"].mean().sort_values(ascending=False)
            if not best_category.empty:
                st.markdown(
                    f"<div class='insight'><b>Highest-rated category in current view</b><br>"
                    f"{best_category.index[0]} · {best_category.iloc[0]:.2f}/5 average</div>",
                    unsafe_allow_html=True,
                )
        st.markdown(
            "<div class='warning'><b>Interpretation note</b><br>TeacherRating is an instructor-level field; "
            "CourseRating is a course-level field. Enrollment counts are activity measures, not direct measures of teaching quality.</div>",
            unsafe_allow_html=True,
        )

# -----------------------------------------------------------------------------
# Instructor leaderboard and experience analysis
# -----------------------------------------------------------------------------
with instructor_tab:
    st.markdown("<div class='section-kicker'>Instructor performance</div>", unsafe_allow_html=True)
    if teacher_metrics.empty:
        empty_chart_message()
    else:
        sort_label = st.selectbox(
            "Rank instructors by",
            ["Instructor rating", "Transaction count", "Average linked course rating", "Teaching experience"],
            key="leaderboard_sort",
        )
        sort_map = {
            "Instructor rating": "TeacherRating",
            "Transaction count": "TransactionCount",
            "Average linked course rating": "AvgLinkedCourseRating",
            "Teaching experience": "YearsOfExperience",
        }
        leaderboard = teacher_metrics.sort_values(sort_map[sort_label], ascending=False, na_position="last").copy()
        leaderboard_view = leaderboard[[
            "TeacherID", "TeacherName", "Expertise", "YearsOfExperience", "TeacherRating",
            "AvgLinkedCourseRating", "TransactionCount", "UniqueLearners", "LinkedCourseCount",
        ]].rename(columns={
            "YearsOfExperience": "Experience (years)",
            "TeacherRating": "Instructor rating",
            "AvgLinkedCourseRating": "Avg linked course rating",
            "TransactionCount": "Transactions",
            "UniqueLearners": "Unique learners",
            "LinkedCourseCount": "Linked courses",
        })
        st.dataframe(
            leaderboard_view.style.format({
                "Experience (years)": "{:.0f}", "Instructor rating": "{:.2f}",
                "Avg linked course rating": "{:.2f}", "Transactions": "{:,.0f}",
                "Unique learners": "{:,.0f}", "Linked courses": "{:,.0f}",
            }, na_rep="—"),
            use_container_width=True, hide_index=True,
        )
        st.download_button(
            "Download filtered instructor leaderboard (CSV)",
            leaderboard_view.to_csv(index=False).encode("utf-8"),
            file_name="edupro_filtered_instructor_leaderboard.csv",
            mime="text/csv",
        )

        corr_cols = st.columns(3)
        pearson_teacher = teacher_metrics[["YearsOfExperience", "TeacherRating"]].corr(method="pearson").iloc[0, 1] if len(teacher_metrics) > 1 else np.nan
        linked_for_corr = teacher_metrics.dropna(subset=["AvgLinkedCourseRating"])
        pearson_linked = linked_for_corr[["YearsOfExperience", "AvgLinkedCourseRating"]].corr(method="pearson").iloc[0, 1] if len(linked_for_corr) > 1 else np.nan
        pearson_quality = linked_for_corr[["TeacherRating", "AvgLinkedCourseRating"]].corr(method="pearson").iloc[0, 1] if len(linked_for_corr) > 1 else np.nan
        corr_cols[0].metric("Experience ↔ instructor rating", fmt_num(pearson_teacher, 3))
        corr_cols[1].metric("Experience ↔ linked course rating", fmt_num(pearson_linked, 3))
        corr_cols[2].metric("Instructor ↔ linked course rating", fmt_num(pearson_quality, 3))

        left, right = st.columns(2)
        with left:
            fig = px.scatter(
                teacher_metrics, x="YearsOfExperience", y="TeacherRating",
                color="Expertise", hover_name="TeacherName",
                hover_data={"TeacherID": True, "TransactionCount": True, "YearsOfExperience": True},
                title="Teaching experience vs instructor rating",
                labels={"YearsOfExperience": "Teaching experience (years)", "TeacherRating": "Instructor rating"},
            )
            fig.update_yaxes(range=[0.8, 5.2])
            st.plotly_chart(style_fig(fig, 430), use_container_width=True, config={"displayModeBar": False})
        with right:
            linked = teacher_metrics.dropna(subset=["AvgLinkedCourseRating"])
            if not linked.empty:
                fig = px.scatter(
                    linked, x="YearsOfExperience", y="AvgLinkedCourseRating",
                    color="Expertise", hover_name="TeacherName",
                    hover_data={"TeacherID": True, "LinkedCourseCount": True},
                    title="Experience vs average linked course rating",
                    labels={"YearsOfExperience": "Teaching experience (years)", "AvgLinkedCourseRating": "Average linked course rating"},
                )
                fig.update_yaxes(range=[0.8, 5.2])
                st.plotly_chart(style_fig(fig, 430), use_container_width=True, config={"displayModeBar": False})
            else:
                empty_chart_message("No linked course ratings are available for the current filters.")

        st.markdown(
            "<div class='warning'><b>How to read this leaderboard</b><br>Instructor rating comes directly from the Teachers sheet. "
            "Average linked course rating is the unweighted mean across distinct transaction-observed instructor-course pairs. "
            "Transaction count measures recorded activity and should not be treated as instructor quality.</div>",
            unsafe_allow_html=True,
        )

# -----------------------------------------------------------------------------
# Course quality heatmap and course explorer
# -----------------------------------------------------------------------------
with course_tab:
    st.markdown("<div class='section-kicker'>Course quality</div>", unsafe_allow_html=True)
    if courses.empty:
        empty_chart_message()
    else:
        pivot = courses.pivot_table(
            index="CourseCategory", columns="CourseLevel", values="CourseRating", aggfunc="mean"
        )
        ordered_levels = [level for level in ["Beginner", "Intermediate", "Advanced"] if level in pivot.columns]
        ordered_levels += [level for level in pivot.columns if level not in ordered_levels]
        pivot = pivot[ordered_levels]
        z = pivot.to_numpy(dtype=float)
        text_values = np.where(np.isnan(z), "—", np.vectorize(lambda v: f"{v:.2f}")(np.nan_to_num(z, nan=-1)))
        fig = go.Figure(data=go.Heatmap(
            z=z, x=pivot.columns.tolist(), y=pivot.index.tolist(),
            colorscale="blues", zmin=1, zmax=5,
            text=text_values, texttemplate="%{text}",
            colorbar=dict(title="Rating"),
            hovertemplate="Category: %{y}<br>Level: %{x}<br>Average rating: %{z:.2f}<extra></extra>",
        ))
        fig.update_layout(title="Course quality heatmap · category × level", xaxis_title="Course level", yaxis_title="Course category")
        st.plotly_chart(style_fig(fig, max(430, 34 * len(pivot.index) + 150)), use_container_width=True, config={"displayModeBar": False})

        left, right = st.columns(2)
        with left:
            category_avg = courses.groupby("CourseCategory", as_index=False).agg(
                AverageRating=("CourseRating", "mean"), Courses=("CourseID", "nunique")
            ).sort_values("AverageRating")
            fig = px.bar(
                category_avg, x="AverageRating", y="CourseCategory", orientation="h",
                text=category_avg["AverageRating"].map(lambda x: f"{x:.2f}"),
                title="Average rating by course category",
                labels={"AverageRating": "Average course rating", "CourseCategory": "Category"},
                color="AverageRating", color_continuous_scale="blues", range_color=[1, 5],
            )
            st.plotly_chart(style_fig(fig, 430), use_container_width=True, config={"displayModeBar": False})
        with right:
            level_avg = courses.groupby("CourseLevel", as_index=False).agg(
                AverageRating=("CourseRating", "mean"), Courses=("CourseID", "nunique")
            )
            fig = px.bar(
                level_avg, x="CourseLevel", y="AverageRating", text=level_avg["AverageRating"].map(lambda x: f"{x:.2f}"),
                title="Average rating by course level", color="AverageRating", color_continuous_scale="teal",
                range_color=[1, 5], labels={"CourseLevel": "Course level", "AverageRating": "Average course rating"},
            )
            st.plotly_chart(style_fig(fig, 430), use_container_width=True, config={"displayModeBar": False})

        course_view = courses[["CourseID", "CourseName", "CourseCategory", "CourseLevel", "CourseType", "CoursePrice", "CourseDuration", "CourseRating"]].sort_values("CourseRating", ascending=False)
        st.markdown("#### Course explorer")
        st.dataframe(course_view.style.format({"CoursePrice": "{:,.2f}", "CourseDuration": "{:,.1f}", "CourseRating": "{:.2f}"}), use_container_width=True, hide_index=True)
        st.download_button(
            "Download filtered courses (CSV)", course_view.to_csv(index=False).encode("utf-8"),
            file_name="edupro_filtered_courses.csv", mime="text/csv",
        )

# -----------------------------------------------------------------------------
# Expertise insights
# -----------------------------------------------------------------------------
with expertise_tab:
    st.markdown("<div class='section-kicker'>Expertise-wise performance</div>", unsafe_allow_html=True)
    exp = filtered["expertise_summary"]
    if exp.empty:
        empty_chart_message()
    else:
        left, right = st.columns(2)
        with left:
            exp_order = exp.sort_values("AvgTeacherRating", ascending=True)
            fig = px.bar(
                exp_order, x="AvgTeacherRating", y="Expertise", orientation="h",
                text=exp_order["AvgTeacherRating"].map(lambda x: f"{x:.2f}"),
                title="Average instructor rating by expertise",
                labels={"AvgTeacherRating": "Average instructor rating", "Expertise": "Expertise"},
                color="AvgTeacherRating", color_continuous_scale="blues", range_color=[1, 5],
            )
            st.plotly_chart(style_fig(fig, 440), use_container_width=True, config={"displayModeBar": False})
        with right:
            exp_course = exp.dropna(subset=["AvgLinkedCourseRating"]).sort_values("AvgLinkedCourseRating")
            if not exp_course.empty:
                fig = px.bar(
                    exp_course, x="AvgLinkedCourseRating", y="Expertise", orientation="h",
                    text=exp_course["AvgLinkedCourseRating"].map(lambda x: f"{x:.2f}"),
                    title="Average linked course rating by expertise",
                    labels={"AvgLinkedCourseRating": "Average linked course rating", "Expertise": "Expertise"},
                    color="AvgLinkedCourseRating", color_continuous_scale="teal", range_color=[1, 5],
                )
                st.plotly_chart(style_fig(fig, 440), use_container_width=True, config={"displayModeBar": False})
            else:
                empty_chart_message("No transaction-linked course ratings for the current filters.")

        exp_display = exp.rename(columns={
            "InstructorCount": "Instructors", "AvgTeacherRating": "Avg instructor rating",
            "AvgExperienceYears": "Avg experience (years)", "AvgLinkedCourseRating": "Avg linked course rating",
            "AvgTransactionsPerInstructor": "Avg transactions / instructor",
            "AvgExpertiseMatchPct": "Avg exact category match rate",
        })
        st.dataframe(exp_display.style.format({
            "Avg instructor rating": "{:.2f}", "Avg experience (years)": "{:.1f}",
            "Avg linked course rating": "{:.2f}", "Avg transactions / instructor": "{:,.1f}",
            "Avg exact category match rate": "{:.1%}",
        }, na_rep="—"), use_container_width=True, hide_index=True)

        match_by_exp = pairs.groupby("Expertise", as_index=False).agg(
            AssignmentPairs=("CourseID", "count"), ExactCategoryMatches=("ExpertiseMatch", "sum"),
            ExactMatchRate=("ExpertiseMatch", "mean"),
        ).sort_values("ExactMatchRate")
        if not match_by_exp.empty:
            fig = px.bar(
                match_by_exp, x="ExactMatchRate", y="Expertise", orientation="h",
                text=match_by_exp["ExactMatchRate"].map(lambda x: f"{x:.0%}"),
                title="Exact expertise-to-category match rate",
                labels={"ExactMatchRate": "Share of transaction-linked pairs with exact text match", "Expertise": "Instructor expertise"},
                color="ExactMatchRate", color_continuous_scale="blues", range_color=[0, 1],
            )
            st.plotly_chart(style_fig(fig, 430), use_container_width=True, config={"displayModeBar": False})
        st.markdown(
            "<div class='warning'><b>Taxonomy caveat</b><br>Expertise alignment is measured by exact text matching between Teachers.Expertise "
            "and Courses.CourseCategory. This is only a proxy. Related disciplines may use different labels, and transaction links are not a verified teaching-allocation roster.</div>",
            unsafe_allow_html=True,
        )

# -----------------------------------------------------------------------------
# Data quality / limitations
# -----------------------------------------------------------------------------
with quality_tab:
    st.markdown("<div class='section-kicker'>Data integrity and interpretation</div>", unsafe_allow_html=True)
    qcols = st.columns(4)
    qcols[0].metric("Unmatched user references", f"{quality['invalid_transaction_user_refs']:,}")
    qcols[1].metric("Unmatched teacher references", f"{quality['invalid_transaction_teacher_refs']:,}")
    qcols[2].metric("Unmatched course references", f"{quality['invalid_transaction_course_refs']:,}")
    qcols[3].metric("Joined transaction rows", f"{quality['transaction_rows_after_join']:,}")

    duplicate_frame = pd.DataFrame(
        [{"Sheet": sheet, "Duplicate key rows": count, "Missing cells": quality["missing_values"][sheet]}
         for sheet, count in quality["duplicate_primary_keys"].items()]
    )
    st.markdown("#### Primary-key and missing-value checks")
    st.dataframe(duplicate_frame, use_container_width=True, hide_index=True)

    counts = analysis["teacher_metrics"].sort_values("TransactionCount", ascending=False).head(10)
    fig = px.bar(
        counts.sort_values("TransactionCount"), x="TransactionCount", y="TeacherName", orientation="h",
        title="Ten instructors with the most recorded transactions",
        labels={"TransactionCount": "Transactions", "TeacherName": "Instructor"},
        color="TransactionCount", color_continuous_scale="blues",
    )
    st.plotly_chart(style_fig(fig, 430), use_container_width=True, config={"displayModeBar": False})

    top_two_pct = quality["top_two_teacher_transaction_share"] * 100
    st.markdown(
        f"<div class='warning'><b>Transaction concentration</b><br>The top two instructors account for "
        f"<b>{top_two_pct:.2f}%</b> of all transactions. Enrollment volume is therefore highly concentrated and should not be interpreted as a clean measure of teaching quality.</div>",
        unsafe_allow_html=True,
    )
    st.markdown("#### Dataset limitations")
    st.markdown(
        "- The workbook has one TeacherRating per instructor and one CourseRating per course; it does not contain repeated learner-level ratings over time.\n"
        "- Transactions associate instructors and courses, but there is no separate official instructor-course assignment table.\n"
        "- There are no written reviews, course completion outcomes, attendance records, or learning-gain measures.\n"
        "- Rating association and transaction volume do not establish causation or teaching effectiveness."
    )

    with st.expander("View source workbook summary"):
        st.json({key: value for key, value in quality.items() if key != "duplicate_primary_keys"})
        st.write("Duplicate primary keys", quality["duplicate_primary_keys"])

st.divider()
st.caption("EduPro Instructor Performance & Course Quality Dashboard · Built with Streamlit, Pandas and Plotly")
