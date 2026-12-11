from pathlib import Path
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
CLEANED_PATH = PROJECT_DIR / "Dataset" / "cleaned_data.csv"
RAW_PATH = PROJECT_DIR / "Dataset" / "bank-full.csv"

MONTH_ORDER = [
    "jan", "feb", "mar", "apr", "may", "jun",
    "jul", "aug", "sep", "oct", "nov", "dec",
]
AGE_BINS = [17, 25, 35, 45, 55, 65, 120]
AGE_LABELS = ["18-25", "26-35", "36-45", "46-55", "56-65", "65+"]

REQUIRED_COLUMNS = {
    "age", "job", "marital", "education", "default", "balance",
    "housing", "loan", "contact", "day", "month", "duration",
    "campaign", "pdays", "previous", "poutcome", "y",
}


def load_dataset():
    if CLEANED_PATH.exists():
        data = pd.read_csv(CLEANED_PATH, sep=None, engine="python")
        source = "cleaned_data.csv"
    elif RAW_PATH.exists():
        data = pd.read_csv(RAW_PATH, sep=";")
        source = "bank-full.csv (fallback)"
    else:
        raise FileNotFoundError("Dataset file not found in Dataset folder.")

    data.columns = data.columns.astype(str).str.strip().str.lower()
    missing = sorted(REQUIRED_COLUMNS - set(data.columns))
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))

    data = data.copy()

    if pd.api.types.is_numeric_dtype(data["y"]):
        data["y"] = data["y"].map({1: "yes", 0: "no"})
    else:
        data["y"] = data["y"].astype("string").str.strip().str.lower().replace({"1": "yes", "0": "no"})

    numeric_columns = ["age", "balance", "day", "duration", "campaign", "pdays", "previous"]
    for col in numeric_columns:
        data[col] = pd.to_numeric(data[col], errors="coerce")

    data = data[data["y"].isin(["yes", "no"])].copy()
    data["subscribed"] = (data["y"] == "yes").astype(int)
    data["age_group"] = pd.cut(data["age"], bins=AGE_BINS, labels=AGE_LABELS, include_lowest=True)

    text_columns = data.select_dtypes(include=["object", "string"]).columns
    for col in text_columns:
        data[col] = data[col].astype("string").str.strip().str.lower()

    return data, source


def apply_filters(df, age_range=None, jobs=None, months=None, housing=None, loan=None):
    mask = pd.Series(True, index=df.index)

    if age_range is not None:
        mask &= df["age"].between(age_range[0], age_range[1])
    if jobs is not None:
        mask &= df["job"].astype(str).isin([j.lower() for j in jobs])
    if months is not None:
        mask &= df["month"].astype(str).isin([m.lower() for m in months])
    if housing is not None:
        mask &= df["housing"].astype(str).isin([h.lower() for h in housing])
    if loan is not None:
        mask &= df["loan"].astype(str).isin([l.lower() for l in loan])

    return df.loc[mask].copy()


def rate_by(data, column):
    res = (
        data.groupby(column, observed=True, dropna=False)
        .agg(
            customers=("subscribed", "size"),
            subscriptions=("subscribed", "sum"),
        )
        .reset_index()
    )
    res["rate"] = (res["subscriptions"] / res["customers"].replace(0, pd.NA) * 100).fillna(0).round(2)
    return res.sort_values("rate", ascending=False)


def print_summary(filtered_df, source_name, label="All Data"):
    total = len(filtered_df)
    subs = int(filtered_df["subscribed"].sum())
    rate = (subs / total * 100) if total else 0.0
    avg_bal = filtered_df["balance"].mean()
    avg_camp = filtered_df["campaign"].mean()
    missing_total = int(filtered_df.isna().sum().sum())

    print("=" * 60)
    print(f"Report: {label} | Source: {source_name}")
    print("=" * 60)
    print(f"Total Customers       : {total:,}")
    print(f"Successful Subscribed : {subs:,}")
    print(f"Subscription Rate     : {rate:.2f}%")
    print(f"Average Balance       : {avg_bal:,.2f}" if pd.notna(avg_bal) else "Average Balance       : N/A")
    print(f"Avg. Campaign Contacts: {avg_camp:.2f}" if pd.notna(avg_camp) else "Avg. Campaign Contacts: N/A")
    print(f"Total Missing Cells   : {missing_total:,}")
    print("\nTop 5 Jobs by Subscription Rate:")
    print(rate_by(filtered_df, "job").head(5).to_string(index=False))
    print("\nTop 5 Months by Subscription Rate:")
    print(rate_by(filtered_df, "month").head(5).to_string(index=False))
    print()


if __name__ == "__main__":
    df, src = load_dataset()

    print_summary(df, src, label="Unfiltered Dataset")

    subset = apply_filters(
        df,
        age_range=(25, 45),
        jobs=["admin.", "technician", "management"],
        months=["may", "aug"],
    )
    print_summary(subset, src, label="Filtered (Age 25-45, Selected Jobs & Months)")