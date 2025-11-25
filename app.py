import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# ------------------------------------------------------------
# PAGE CONFIG
# ------------------------------------------------------------
st.set_page_config(
    page_title="Social Media Dashboard",
    layout="wide",
)

st.title("Social Media Performance Dashboard")

# ------------------------------------------------------------
# DATA LOADING & PREP
# ------------------------------------------------------------
FILE_PATH = "SM metrics.xlsx"  # keep this file in the same folder as app.py

@st.cache_data(show_spinner=True)
def load_data(path: str):
    xl = pd.ExcelFile(path)

    organic = pd.read_excel(path, sheet_name="Organic")
    boosted = pd.read_excel(path, sheet_name="Boosted")
    common = pd.read_excel(path, sheet_name="Common")

    # --- Standardize column names ---
    organic = organic.rename(
        columns={
            "Reach": "Organic Reach",
            "Likes": "Organic Likes",
            "Shares": "Organic Shares",
            "Saves": "Organic Saves",
            "Comments": "Organic Comments",
            "Follows": "Organic Follows",
        }
    )

    boosted = boosted.rename(
        columns={
            "Reach": "Boosted Reach",
            "Likes and reactions": "Boosted Likes",
            "Shares": "Boosted Shares",
            "Saves": "Boosted Saves",
            "Comments": "Boosted Comments",
            "Follows": "Boosted Follows",
            "Cost per reach": "Cost per Reach",
            "Cost per impression": "Cost per Impression",
            "Cost per visit": "Cost per Visit",
        }
    )

    common = common.rename(
        columns={
            "Total Reach": "Total Reach",
            "Impressions": "Impressions",
            "Profile/Website visit": "Profile/Website Visit",
        }
    )

    key_cols = ["Month", "Date", "Type", "Category", "Link"]

    # Ensure Date is parsed as datetime where possible
    for df in (organic, boosted, common):
        if "Date" in df.columns:
            df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    # Outer merge across all three sheets
    merged = (
        organic.merge(boosted, on=key_cols, how="outer")
        .merge(common, on=key_cols, how="outer")
    )

    # Convert any numeric-looking columns explicitly to numeric
    numeric_cols = [
        c
        for c in merged.columns
        if c
        not in [
            "Month",
            "Date",
            "Type",
            "Category",
            "Link",
        ]
    ]
    for col in numeric_cols:
        merged[col] = pd.to_numeric(merged[col], errors="coerce")

    # Engagement metrics
    merged["Organic Engagement"] = (
        merged["Organic Likes"].fillna(0)
        + merged["Organic Shares"].fillna(0)
        + merged["Organic Saves"].fillna(0)
        + merged["Organic Comments"].fillna(0)
    )

    merged["Boosted Engagement"] = (
        merged["Boosted Likes"].fillna(0)
        + merged["Boosted Shares"].fillna(0)
        + merged["Boosted Saves"].fillna(0)
        + merged["Boosted Comments"].fillna(0)
    )

    merged["Total Engagement"] = (
        merged["Organic Engagement"].fillna(0)
        + merged["Boosted Engagement"].fillna(0)
    )

    # Engagement rate metrics (guard against zero/NaN)
    merged["Organic ER (%)"] = np.where(
        merged["Organic Reach"] > 0,
        merged["Organic Engagement"] / merged["Organic Reach"] * 100,
        np.nan,
    )

    merged["Boosted ER (%)"] = np.where(
        merged["Boosted Reach"] > 0,
        merged["Boosted Engagement"] / merged["Boosted Reach"] * 100,
        np.nan,
    )

    merged["Total ER (%)"] = np.where(
        merged["Total Reach"] > 0,
        merged["Total Engagement"] / merged["Total Reach"] * 100,
        np.nan,
    )

    return merged


df = load_data(FILE_PATH)

if df.empty:
    st.error("No data loaded. Please check that 'SM metrics.xlsx' exists.")
    st.stop()

# ------------------------------------------------------------
# SIDEBAR FILTERS
# ------------------------------------------------------------
st.sidebar.header("Filters")

# ========== MONTH FILTER (MULTI-SELECT) ==========
months = sorted(df["Month"].dropna().unique().tolist())

selected_months = st.sidebar.multiselect(
    "Month",
    months,
    default=months
)

# ========== TYPE FILTER ==========
types = sorted(df["Type"].dropna().unique().tolist())
selected_types = st.sidebar.multiselect(
    "Type",
    types,
    default=types
)

# ========== CATEGORY FILTER ==========
categories = sorted(df["Category"].dropna().unique().tolist())
selected_categories = st.sidebar.multiselect(
    "Category",
    categories,
    default=categories
)

# ========== APPLY FILTERS ==========
filtered_df = df[
    df["Month"].isin(selected_months)
    & df["Type"].isin(selected_types)
    & df["Category"].isin(selected_categories)
].copy()

if filtered_df.empty:
    st.warning("No data found for selected filters.")
    st.stop()

# ------------------------------------------------------------
# HELPER: AGGREGATION BY DATE
# ------------------------------------------------------------
def sum_by_date(data: pd.DataFrame, value_cols):
    grouped = (
        data.groupby("Date")[value_cols]
        .sum()
        .reset_index()
        .sort_values("Date")
    )
    return grouped

def mean_by_date(data: pd.DataFrame, value_cols):
    grouped = (
        data.groupby("Date")[value_cols]
        .mean()
        .reset_index()
        .sort_values("Date")
    )
    return grouped

# ------------------------------------------------------------
# TABS
# ------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs(["Organic", "Boosted", "Overall", "Help / Guide"])

# ------------------------------------------------------------
# TAB 1: ORGANIC
# ------------------------------------------------------------
with tab1:
    st.subheader("Organic Performance")

    organic_df = filtered_df[filtered_df["Organic Reach"].notna()].copy()

    total_org_reach = organic_df["Organic Reach"].sum()
    total_org_eng = organic_df["Organic Engagement"].sum()
    total_org_follows = organic_df["Organic Follows"].sum()
    avg_org_er = organic_df["Organic ER (%)"].mean()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Organic Reach", f"{int(total_org_reach):,}")
    c2.metric("Total Organic Engagement", f"{int(total_org_eng):,}")
    c3.metric("Organic Follows", f"{int(total_org_follows):,}")
    c4.metric(
        "Avg Organic ER (%)",
        f"{avg_org_er:.2f}%" if not np.isnan(avg_org_er) else "N/A",
    )

    # Organic Reach Trend
    if not organic_df.empty:
        org_trend = sum_by_date(organic_df, ["Organic Reach", "Organic Engagement"])
        # Category-wise Organic Reach Over Time (multi-line)
        cat_time_org = (
            organic_df.groupby(["Date", "Category"])["Organic Reach"]
            .sum()
            .reset_index()
            .sort_values("Date")
        )

        fig_org_trend = px.line(
            cat_time_org,
            x="Date",
            y="Organic Reach",
            color="Category",
            title="Organic Reach Over Time (Category-wise)",
        )

        # Remove repeating year labels
        fig_org_trend.update_xaxes(
            dtick="M1",
            tickformat="%b",
            ticklabelmode="period"  # shows "Jan 04", "Feb 12" etc.
        )

        # Make lines slightly thicker
        fig_org_trend.update_traces(line=dict(width=2))

        st.plotly_chart(fig_org_trend, use_container_width=True)

        # ------------------------------------------------------------
        # Organic Engagement Over Time (Category-wise)
        # ------------------------------------------------------------
        eng_time_org = (
            organic_df.groupby(["Date", "Category"])["Organic Engagement"]
            .sum()
            .reset_index()
            .sort_values("Date")
        )

        fig_org_eng = px.line(
            eng_time_org,
            x="Date",
            y="Organic Engagement",
            color="Category",
            title="Organic Engagement Over Time (Category-wise)",
        )

        fig_org_eng.update_xaxes(
            dtick="M1",
            tickformat="%b",
            ticklabelmode="period"
        )

        fig_org_eng.update_traces(line=dict(width=2))

        st.plotly_chart(fig_org_eng, use_container_width=True)


        # Category-wise Organic Reach
        cat_org = (
            organic_df.groupby("Category")["Organic Reach"]
            .sum()
            .reset_index()
            .sort_values("Organic Reach", ascending=False)
        )
        fig_cat_org = px.bar(
            cat_org,
            x="Category",
            y="Organic Reach",
            title="Organic Reach by Category",
        )
        st.plotly_chart(fig_cat_org, use_container_width=True)

        # Type-wise Organic Reach
        type_org = (
            organic_df.groupby("Type")["Organic Reach"]
            .sum()
            .reset_index()
            .sort_values("Organic Reach", ascending=False)
        )
        fig_type_org = px.bar(
            type_org,
            x="Type",
            y="Organic Reach",
            title="Organic Reach by Type (Reel / Static / Carousel)",
        )
        st.plotly_chart(fig_type_org, use_container_width=True)

        # Top organic posts
        top_org = organic_df.sort_values("Organic Reach", ascending=False)[
            [
                "Date",
                "Type",
                "Category",
                "Link",
                "Organic Reach",
                "Organic Engagement",
                "Organic ER (%)",
                "Organic Follows",
            ]
        ].head(20)
        st.markdown("#### Top Organic Posts (by Reach)")
        st.dataframe(top_org, use_container_width=True)
    else:
        st.info("No organic data for selected filters.")

# ------------------------------------------------------------
# TAB 2: BOOSTED / PAID
# ------------------------------------------------------------
with tab2:
    st.subheader("Boosted / Paid Performance")

    # Filter boosted rows
    boosted_df = filtered_df[filtered_df["Boosted Reach"].notna()].copy()

    if boosted_df.empty:
        st.info("No boosted data for selected filters.")
        st.stop()

    # Clean column names (removes hidden characters)
    boosted_df.columns = (
        boosted_df.columns
        .str.strip()
        .str.replace("\n", "", regex=True)
    )

    # ------------------------------
    # METRICS
    # ------------------------------
    total_boost_reach = boosted_df["Boosted Reach"].sum()
    total_boost_eng = boosted_df["Boosted Engagement"].sum()
    total_boost_follows = boosted_df["Boosted Follows"].sum()
    avg_boost_er = boosted_df["Boosted ER (%)"].mean()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Boosted Reach", f"{int(total_boost_reach):,}")
    c2.metric("Total Boosted Engagement", f"{int(total_boost_eng):,}")
    c3.metric("Boosted Follows", f"{int(total_boost_follows):,}")
    c4.metric("Avg Boosted ER (%)", f"{avg_boost_er:.2f}%" if not np.isnan(avg_boost_er) else "N/A")

    # ------------------------------------------------------------
    # SAFETY: Ensure Category exists
    # ------------------------------------------------------------
    if "Category" not in boosted_df.columns:
        st.error("Column 'Category' missing from boosted dataset.")
        st.write("Available columns:", boosted_df.columns.tolist())
        st.stop()

    # ------------------------------------------------------------
    # BOOSTED REACH OVER TIME (CATEGORY-WISE)
    # ------------------------------------------------------------
    cat_time_boost = (
        boosted_df.groupby(["Date", "Category"])["Boosted Reach"]
        .sum()
        .reset_index()
        .sort_values("Date")
    )

    fig_boost_trend = px.line(
        cat_time_boost,
        x="Date",
        y="Boosted Reach",
        color="Category",
        title="Boosted Reach Over Time (Category-wise)",
    )
    fig_boost_trend.update_xaxes(dtick="M1", tickformat="%b")
    fig_boost_trend.update_traces(line=dict(width=2))
    st.plotly_chart(fig_boost_trend, use_container_width=True)

    # ------------------------------------------------------------
    # BOOSTED ENGAGEMENT OVER TIME (CATEGORY-WISE)
    # ------------------------------------------------------------
    if "Boosted Engagement" in boosted_df.columns:
        boost_eng_time = (
            boosted_df.groupby(["Date", "Category"])["Boosted Engagement"]
            .sum()
            .reset_index()
            .sort_values("Date")
        )

        fig_boost_eng = px.line(
            boost_eng_time,
            x="Date",
            y="Boosted Engagement",
            color="Category",
            title="Boosted Engagement Over Time (Category-wise)",
        )
        fig_boost_eng.update_xaxes(dtick="M1", tickformat="%b")
        st.plotly_chart(fig_boost_eng, use_container_width=True)
    else:
        st.warning("'Boosted Engagement' column missing.")

    # ------------------------------------------------------------
    # BOOSTED CPM OVER TIME (ONLY METRIC WE SHOW)
    # ------------------------------------------------------------

    if "CPM" in boosted_df.columns:

        cpm_trend = (
            boosted_df.groupby("Date")["CPM"]
            .mean()
            .reset_index()
            .sort_values("Date")
        )

        fig_cpm = px.line(
            cpm_trend,
            x="Date",
            y="CPM",
            title="CPM Over Time",
        )

        fig_cpm.update_traces(mode="lines+markers", line=dict(width=2))

        fig_cpm.update_xaxes(
            dtick="M1",
            tickformat="%b",
            ticklabelmode="period"
        )

        fig_cpm.update_layout(
            yaxis_title="CPM",
            xaxis_title="Date",
            height=450,
        )

        st.plotly_chart(fig_cpm, use_container_width=True)

    else:
        st.warning("CPM column not found in dataset.")

    # ------------------------------------------------------------
    # CATEGORY-WISE BOOSTED REACH (BAR CHART)
    # ------------------------------------------------------------
    cat_boost = (
        boosted_df.groupby("Category")["Boosted Reach"]
        .sum()
        .reset_index()
        .sort_values("Boosted Reach", ascending=False)
    )

    fig_cat_boost = px.bar(
        cat_boost,
        x="Category",
        y="Boosted Reach",
        title="Boosted Reach by Category",
    )
    st.plotly_chart(fig_cat_boost, use_container_width=True)

    # ------------------------------------------------------------
    # TOP BOOSTED POSTS TABLE
    # ------------------------------------------------------------
    top_boost_cols = [
        "Date",
        "Type",
        "Category",
        "Link",
        "Boosted Reach",
        "Boosted Engagement",
        "Boosted ER (%)",
        "Boosted Follows",
        "Cost per reach",
        "Cost per impression",
        "CPM",
        "Cost per visit",
    ]

    valid_cols = [c for c in top_boost_cols if c in boosted_df.columns]

    top_boost = (
        boosted_df.sort_values("Boosted Reach", ascending=False)[valid_cols]
        .head(20)
    )

    st.markdown("#### Top Boosted Posts (by Reach)")
    st.dataframe(top_boost, use_container_width=True)

# ------------------------------------------------------------
# TAB 3: OVERALL BRAND (TOTAL)
# ------------------------------------------------------------
with tab3:

    st.subheader("Overall Brand Performance")

    # ------------------------------------------------------------
    # CLEAN COLUMN NAMES (safe)
    # ------------------------------------------------------------
    def normalize_cols(df):
        df.columns = (
            df.columns.astype(str)
            .str.strip()
            .str.replace("\n", " ", regex=True)
            .str.replace(r"\s+", " ", regex=True)
            .str.replace("/", "_", regex=False)
            .str.lower()
        )
        return df

    overall_df = normalize_cols(filtered_df.copy())

    # ------------------------------------------------------------
    # SAFE COLUMN NAMES (post-clean)
    # ------------------------------------------------------------
    col_reach = "total reach"
    col_impressions = "impressions"
    col_visits = "profile_website visit"
    col_eng = "total engagement"
    col_er = "total er (%)"

    # ------------------------------------------------------------
    # METRICS
    # ------------------------------------------------------------
    total_reach = overall_df[col_reach].sum()
    total_impressions = overall_df[col_impressions].sum()
    total_profile_visits = overall_df[col_visits].sum()
    total_engagement = overall_df[col_eng].sum()
    avg_total_er = overall_df[col_er].mean()

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Reach", f"{int(total_reach):,}")
    c2.metric("Total Impressions", f"{int(total_impressions):,}")
    c3.metric("Profile / Website Visits", f"{int(total_profile_visits):,}")
    c4.metric("Total Engagement", f"{int(total_engagement):,}")
    c5.metric(
        "Avg Total ER (%)",
        f"{avg_total_er:.2f}%" if not np.isnan(avg_total_er) else "N/A",
    )

    # ------------------------------------------------------------
    # TOTAL REACH OVER TIME (CATEGORY-WISE)
    # ------------------------------------------------------------
    st.markdown("### Category-wise Total Reach Trend")

    reach_time = (
        overall_df.groupby(["date", "category"])[col_reach]
        .sum()
        .reset_index()
        .sort_values("date")
    )

    fig_total = px.line(
        reach_time,
        x="date",
        y=col_reach,
        color="category",
        title="Total Reach Over Time (Category-wise)",
    )

    fig_total.update_xaxes(dtick="M1", tickformat="%b", ticklabelmode="period")
    fig_total.update_traces(line=dict(width=2))
    st.plotly_chart(fig_total, use_container_width=True)

    # ------------------------------------------------------------
    # TOTAL IMPRESSIONS OVER TIME (CATEGORY-WISE)
    # ------------------------------------------------------------
    if col_impressions in overall_df.columns:
        imp_time = (
            overall_df.groupby(["date", "category"])[col_impressions]
            .sum()
            .reset_index()
            .sort_values("date")
        )

        fig_imp = px.line(
            imp_time,
            x="date",
            y=col_impressions,
            color="category",
            title="Total Impressions Over Time (Category-wise)",
        )

        fig_imp.update_xaxes(dtick="M1", tickformat="%b", ticklabelmode="period")
        fig_imp.update_traces(line=dict(width=2))
        st.plotly_chart(fig_imp, use_container_width=True)
    else:
        st.warning("'Impressions' column not found in Common sheet.")

    # ------------------------------------------------------------
    # PROFILE / WEBSITE VISITS OVER TIME (CATEGORY-WISE)
    # ------------------------------------------------------------
    if col_visits in overall_df.columns:
        visit_time = (
            overall_df.groupby(["date", "category"])[col_visits]
            .sum()
            .reset_index()
            .sort_values("date")
        )

        fig_visits = px.line(
            visit_time,
            x="date",
            y=col_visits,
            color="category",
            title="Profile / Website Visits Over Time (Category-wise)",
        )

        fig_visits.update_xaxes(dtick="M1", tickformat="%b", ticklabelmode="period")
        fig_visits.update_traces(line=dict(width=2))
        st.plotly_chart(fig_visits, use_container_width=True)
    else:
        st.warning("'Profile/Website visit' column not found in Common sheet.")

    # ------------------------------------------------------------
    # CATEGORY-WISE TOTAL REACH (BAR)
    # ------------------------------------------------------------
    st.markdown("### Category-wise Total Reach")

    cat_total = (
        overall_df.groupby("category")[col_reach]
        .sum()
        .reset_index()
        .sort_values(col_reach, ascending=False)
    )

    fig_cat_total = px.bar(
        cat_total,
        x="category",
        y=col_reach,
        title="Total Reach by Category",
    )
    st.plotly_chart(fig_cat_total, use_container_width=True)

    # ------------------------------------------------------------
    # TYPE-WISE TOTAL REACH (BAR)
    # ------------------------------------------------------------
    st.markdown("### Type-wise Total Reach")

    type_total = (
        overall_df.groupby("type")[col_reach]
        .sum()
        .reset_index()
        .sort_values(col_reach, ascending=False)
    )

    fig_type_total = px.bar(
        type_total,
        x="type",
        y=col_reach,
        title="Total Reach by Type",
    )
    st.plotly_chart(fig_type_total, use_container_width=True)

    # ------------------------------------------------------------
    # OPTIONAL RAW TABLE
    # ------------------------------------------------------------
    show_table = st.checkbox("Show merged raw data", value=False)
    if show_table:
        st.dataframe(overall_df, use_container_width=True)

# ------------------------------------------------------------
# TAB 4: HELP / EXPLANATION
# ------------------------------------------------------------
with tab4:
    st.subheader("Dashboard Guide & Definitions")

    st.markdown("""
    This dashboard is divided into **three analytical views** based on how your social media content performs.

    ---

    ## 1. Organic Tab
    Shows only **non-paid** performance:
    - Organic Reach  
    - Organic Likes, Comments, Shares, Saves  
    - Organic Follows  
    - Organic Engagement Rate (ER%)

    **ER% (Organic)** = (Organic Engagement ÷ Organic Reach) × 100

    Use this tab to understand how strong your **content quality** is without boosting.

    ---

    ## 2. Boosted / Paid Tab
    Shows only **boosted performance**, including:
    - Boosted Reach  
    - Boosted Likes, Shares, Comments  
    - Boosted Follows  
    - CPM, Cost per Reach, Cost per Impression  
    - Cost per Visit  

    **CPM** = Cost per 1000 Reach  
    **Cost per Reach** = Cost ÷ Boosted Reach  
    **Cost per Visit** = Cost ÷ Profile/Website Visits  

    Use this tab to understand **ad efficiency and ROI**.

    ---

    ## 3. Overall / Total Tab
    Combines Organic + Boosted:
    - Total Reach  
    - Total Impressions  
    - Total Engagement  
    - Profile/Website Visits  
    - Total ER%  

    **Total ER%** = (Total Engagement ÷ Total Reach) × 100  
    Total Engagement = Organic Engagement + Boosted Engagement

    Use this tab to understand **overall brand health**.

    ---

    ## Why Category-wise Multi-Line Graphs?
    These show how each category performs over time on the same graph.
    You can visually compare:
    - Which category peaks  
    - Which category dips  
    - Which category grows consistently  
    """)