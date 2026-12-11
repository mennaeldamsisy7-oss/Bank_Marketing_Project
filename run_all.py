from pathlib import Path
import subprocess
import sys


REQUIRED_PACKAGES = ["pandas", "plotly", "streamlit"]


def ensure_packages():
    for pkg in REQUIRED_PACKAGES:
        try:
            __import__(pkg)
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])


def find_dataset(base_dir: Path):
    candidates = [
        base_dir / "Dataset" / "cleaned_data.csv",
        base_dir / "Dataset" / "bank-full.csv",
        base_dir.parent / "Dataset" / "cleaned_data.csv",
        base_dir.parent / "Dataset" / "bank-full.csv",
        base_dir.parent.parent / "Dataset" / "cleaned_data.csv",
        base_dir.parent.parent / "Dataset" / "bank-full.csv",
        base_dir / "cleaned_data.csv",
        base_dir / "bank-full.csv",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def create_sample_dataset(target_csv: Path):
    target_csv.parent.mkdir(parents=True, exist_ok=True)
    sample_content = (
        "age,job,marital,education,default,balance,housing,loan,contact,day,month,duration,campaign,pdays,previous,poutcome,y\n"
        "32,admin.,married,secondary,no,1500,yes,no,cellular,5,may,210,1,-1,0,unknown,no\n"
        "45,technician,single,tertiary,no,3200,no,no,cellular,12,aug,420,2,90,1,success,yes\n"
        "28,student,single,tertiary,no,850,no,no,telephone,18,oct,360,1,-1,0,unknown,yes\n"
        "54,management,married,tertiary,no,5400,yes,no,cellular,22,apr,185,3,120,2,failure,no\n"
        "39,services,divorced,secondary,no,920,yes,yes,cellular,15,jul,295,2,-1,0,unknown,no\n"
        "61,retired,married,secondary,no,4100,no,no,cellular,9,sep,510,1,60,1,success,yes\n"
    )
    target_csv.write_text(sample_content, encoding="utf-8")
    return target_csv


DASHBOARD_CODE = '''from pathlib import Path
import os
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Bank Marketing Dashboard",
    page_icon="📊",
    layout="wide",
)

DATA_FILE = Path(os.environ["DASHBOARD_DATA_FILE"])
MONTH_ORDER = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
AGE_BINS = [17, 25, 35, 45, 55, 65, 120]
AGE_LABELS = ["18-25", "26-35", "36-45", "46-55", "56-65", "65+"]
COLORS = {"yes": "#2E86AB", "no": "#C9CED6"}


@st.cache_data
def load_data(csv_path: str):
    path = Path(csv_path)
    df = pd.read_csv(path, sep=None, engine="python")
    df.columns = df.columns.astype(str).str.strip().str.lower()
    df = df.copy()

    if pd.api.types.is_numeric_dtype(df["y"]):
        df["y"] = df["y"].map({1: "yes", 0: "no"})
    else:
        df["y"] = df["y"].astype(str).str.strip().str.lower()

    for col in ["age", "balance", "day", "duration", "campaign", "pdays", "previous"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df[df["y"].isin(["yes", "no"])].copy()
    df["subscribed"] = (df["y"] == "yes").astype(int)
    df["age_group"] = pd.cut(df["age"], bins=AGE_BINS, labels=AGE_LABELS).astype(str)

    for col in ["job", "marital", "education", "housing", "loan", "contact", "month", "poutcome", "default"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.lower()

    return df, path.name


def rate_by(data, column):
    table = (
        data.groupby(column, observed=True)
        .agg(customers=("y", "size"), subscriptions=("subscribed", "sum"))
        .reset_index()
    )
    table["rate"] = (table["subscriptions"] / table["customers"].replace(0, pd.NA) * 100).fillna(0).round(2)
    return table


def rate_bar(data, column, title, sort=True, order=None):
    table = rate_by(data, column)
    if sort:
        table = table.sort_values("rate", ascending=False)
    fig = px.bar(
        table,
        x=column,
        y="rate",
        text="rate",
        title=title,
        hover_data=["customers", "subscriptions"],
        labels={"rate": "Subscription Rate (%)"},
        category_orders={column: order} if order else None,
        color_discrete_sequence=[COLORS["yes"]],
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    return fig


df, source_name = load_data(str(DATA_FILE))

st.sidebar.header("🔎 Filters")
age_min, age_max = int(df["age"].min()), int(df["age"].max())
age_range = st.sidebar.slider("Age", age_min, age_max, (age_min, age_max))


def multi_filter(column, label):
    options = sorted(df[column].dropna().unique().tolist())
    return st.sidebar.multiselect(label, options, default=options)


selected_job = multi_filter("job", "Job")
selected_marital = multi_filter("marital", "Marital status")
selected_education = multi_filter("education", "Education")
selected_housing = multi_filter("housing", "Housing loan")
selected_loan = multi_filter("loan", "Personal loan")
selected_contact = multi_filter("contact", "Contact type")
month_options = [m for m in MONTH_ORDER if m in df["month"].unique()]
selected_month = st.sidebar.multiselect("Month", month_options, default=month_options)

mask = (
    df["age"].between(*age_range)
    & df["job"].isin(selected_job)
    & df["marital"].isin(selected_marital)
    & df["education"].isin(selected_education)
    & df["housing"].isin(selected_housing)
    & df["loan"].isin(selected_loan)
    & df["contact"].isin(selected_contact)
    & df["month"].isin(selected_month)
)
filtered = df[mask]

st.sidebar.caption(f"Data source: {source_name}")
st.title("📊 Bank Marketing Campaign Dashboard")
st.caption("Interactive analysis of term deposit subscription (y)")

if filtered.empty:
    st.warning("No customers match the selected filters.")
    st.stop()

total_customers = len(filtered)
total_subscriptions = int(filtered["subscribed"].sum())
subscription_rate = total_subscriptions / total_customers * 100

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Customers", f"{total_customers:,}")
k2.metric("Successful Subscriptions", f"{total_subscriptions:,}")
k3.metric("Subscription Rate", f"{subscription_rate:.2f}%")
k4.metric("Average Balance", f"{filtered['balance'].mean():,.0f}")
k5.metric("Avg Contacts / Customer", f"{filtered['campaign'].mean():.2f}")

st.divider()

tab_customer, tab_campaign, tab_loan, tab_data = st.tabs(
    ["👥 Customer Analysis", "📞 Campaign Analysis", "💰 Loan & Balance", "📄 Data"]
)

with tab_customer:
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            px.histogram(filtered, x="age", color="y", nbins=40, barmode="overlay",
                         title="Age Distribution by Subscription", color_discrete_map=COLORS),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            rate_bar(filtered, "age_group", "Subscription Rate by Age Group", sort=False, order=AGE_LABELS),
            use_container_width=True,
        )
    st.plotly_chart(rate_bar(filtered, "job", "Subscription Rate by Job"), use_container_width=True)
    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(rate_bar(filtered, "marital", "Subscription Rate by Marital Status"), use_container_width=True)
    with c4:
        st.plotly_chart(rate_bar(filtered, "education", "Subscription Rate by Education"), use_container_width=True)

with tab_campaign:
    month_table = rate_by(filtered, "month")
    month_table["month"] = pd.Categorical(month_table["month"], MONTH_ORDER, ordered=True)
    month_table = month_table.sort_values("month")
    st.plotly_chart(
        px.bar(month_table, x="month", y="customers", title="Contacts and Subscription Rate by Month",
               hover_data=["subscriptions", "rate"], color="rate", color_continuous_scale="Blues",
               labels={"rate": "Rate (%)"}),
        use_container_width=True,
    )
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(rate_bar(filtered, "contact", "Subscription Rate by Contact Type"), use_container_width=True)
    with c2:
        st.plotly_chart(rate_bar(filtered, "poutcome", "Subscription Rate by Previous Outcome"), use_container_width=True)

    campaign_data = filtered.copy()
    campaign_data["campaign_group"] = campaign_data["campaign"].clip(upper=10).astype(int).astype(str).replace("10", "10+")
    order = [str(i) for i in range(1, 10)] + ["10+"]
    st.plotly_chart(
        rate_bar(campaign_data, "campaign_group", "Subscription Rate by Number of Contacts in This Campaign",
                 sort=False, order=order),
        use_container_width=True,
    )
    st.plotly_chart(
        px.box(filtered, x="y", y="duration", color="y", points=False,
               title="Call Duration (seconds) by Subscription", color_discrete_map=COLORS),
        use_container_width=True,
    )

with tab_loan:
    c1, c2, c3 = st.columns(3)
    with c1:
        st.plotly_chart(rate_bar(filtered, "housing", "Rate by Housing Loan"), use_container_width=True)
    with c2:
        st.plotly_chart(rate_bar(filtered, "loan", "Rate by Personal Loan"), use_container_width=True)
    with c3:
        st.plotly_chart(rate_bar(filtered, "default", "Rate by Credit Default"), use_container_width=True)

    low, high = filtered["balance"].quantile([0.01, 0.99])
    fig_bal = px.box(filtered, x="y", y="balance", color="y", points=False,
                     title="Balance by Subscription (1st–99th percentile view)", color_discrete_map=COLORS)
    fig_bal.update_yaxes(range=[low, high])
    st.plotly_chart(fig_bal, use_container_width=True)

    job_balance = filtered.groupby("job")["balance"].mean().round(0).sort_values(ascending=False).reset_index()
    st.plotly_chart(
        px.bar(job_balance, x="job", y="balance", title="Average Balance by Job",
               color_discrete_sequence=[COLORS["yes"]]),
        use_container_width=True,
    )

with tab_data:
    st.subheader(f"Filtered data ({len(filtered):,} rows)")
    show_columns = [c for c in filtered.columns if c not in ("subscribed", "age_group")]
    st.dataframe(filtered[show_columns], use_container_width=True)
    st.download_button(
        "⬇️ Download filtered data (CSV)",
        filtered[show_columns].to_csv(index=False).encode("utf-8"),
        file_name="filtered_bank_data.csv",
        mime="text/csv",
    )
'''


def main():
    ensure_packages()

    here = Path(__file__).resolve().parent
    dataset_path = find_dataset(here)
    if dataset_path is None:
        dataset_path = create_sample_dataset(here / "Dataset" / "cleaned_data.csv")

    generated_app = here / "_runtime_dashboard_app.py"
    generated_app.write_text(DASHBOARD_CODE, encoding="utf-8")

    env = dict(**__import__("os").environ)
    env["DASHBOARD_DATA_FILE"] = str(dataset_path)

    subprocess.run(
        [sys.executable, "-m", "streamlit", "run", str(generated_app)],
        env=env,
        check=True,
    )


if __name__ == "__main__":
    main()