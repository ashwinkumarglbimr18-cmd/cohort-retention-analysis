"""
P6 - Monthly Cohort Retention Analysis
Author: Ashwin Kumar

Builds user-retention and revenue-retention cohort matrices from the cleaned
Online Retail II dataset (UCI, 2009-2011), plus a per-cohort summary and a
methodology note.

Inputs
------
online_retail_II_cleaned.csv
    Columns: Invoice, StockCode, Description, Quantity, InvoiceDate,
             Price, Customer ID, Country, Revenue

Outputs
-------
cohort_retention_matrix.csv      rows=cohort_month, cols=cohort_index, values=retention %
revenue_retention_matrix.csv     same shape, values=revenue retention % vs cohort_index 0
cohort_summary.csv               cohort_month, cohort_size, total_revenue,
                                 avg_order_value, revenue_per_user, max_observed_index
p6_methodology.txt               human-readable methodology + limitations
"""

from pathlib import Path
import pandas as pd
import numpy as np

WS = Path("/home/user/workspace")
SRC = WS / "online_retail_II_cleaned.csv"

OUT_RETENTION = WS / "cohort_retention_matrix.csv"
OUT_REVENUE   = WS / "revenue_retention_matrix.csv"
OUT_SUMMARY   = WS / "cohort_summary.csv"
OUT_METHOD    = WS / "p6_methodology.txt"


# ---------------------------------------------------------------------------
# 1. Load cleaned dataset
# ---------------------------------------------------------------------------
df = pd.read_csv(SRC, encoding="utf-8", parse_dates=["InvoiceDate"])

# Defensive cast — the cleaning step preserved Customer ID as float; cohort
# logic is cleaner with an integer key.
df["Customer ID"] = df["Customer ID"].astype("int64")


# ---------------------------------------------------------------------------
# 2. Derive cohort fields
#    cohort_month = first purchase month for each customer
#    order_month  = purchase month of each transaction
#    cohort_index = integer months since first purchase
# ---------------------------------------------------------------------------
df["order_month"]  = df["InvoiceDate"].dt.to_period("M")
df["cohort_month"] = df.groupby("Customer ID")["order_month"].transform("min")

# Months elapsed = (year diff) * 12 + (month diff). Period subtraction yields
# a MonthEnd offset; .n gives the integer month count.
df["cohort_index"] = (df["order_month"] - df["cohort_month"]).apply(lambda x: x.n)


# ---------------------------------------------------------------------------
# 3. User retention matrix
#    For each (cohort_month, cohort_index) cell, count distinct active users.
#    Retention % = active_users / cohort_size * 100
# ---------------------------------------------------------------------------
user_counts = (
    df.groupby(["cohort_month", "cohort_index"])["Customer ID"]
      .nunique()
      .reset_index(name="active_users")
)

retention_counts = user_counts.pivot(
    index="cohort_month", columns="cohort_index", values="active_users"
)

# Cohort size = active users at cohort_index 0 (i.e. the acquisition month).
cohort_size = retention_counts[0]

retention_matrix = retention_counts.divide(cohort_size, axis=0) * 100.0
retention_matrix = retention_matrix.round(2)


# ---------------------------------------------------------------------------
# 4. Revenue retention matrix
#    Revenue retention % at index k = revenue_at_k / revenue_at_0 * 100
# ---------------------------------------------------------------------------
rev_counts = (
    df.groupby(["cohort_month", "cohort_index"])["Revenue"]
      .sum()
      .reset_index(name="revenue")
)

revenue_grid = rev_counts.pivot(
    index="cohort_month", columns="cohort_index", values="revenue"
)

cohort_rev0 = revenue_grid[0]
revenue_matrix = revenue_grid.divide(cohort_rev0, axis=0) * 100.0
revenue_matrix = revenue_matrix.round(2)


# ---------------------------------------------------------------------------
# 5. Cohort summary
# ---------------------------------------------------------------------------
# Cohort-level aggregates are computed off the full dataset (every transaction
# the cohort ever generated).
cohort_total_rev = df.groupby("cohort_month")["Revenue"].sum()

# Average order value = revenue per unique invoice (Invoice IDs are not unique
# across customers but they are unique per customer-day).
invoice_revenue = df.groupby(["cohort_month", "Invoice"])["Revenue"].sum().reset_index()
cohort_aov = invoice_revenue.groupby("cohort_month")["Revenue"].mean()

cohort_rev_per_user = cohort_total_rev / cohort_size

max_index_per_cohort = (
    df.groupby("cohort_month")["cohort_index"].max()
)

cohort_summary = pd.DataFrame({
    "cohort_size":        cohort_size,
    "total_revenue":      cohort_total_rev.round(2),
    "avg_order_value":    cohort_aov.round(2),
    "revenue_per_user":   cohort_rev_per_user.round(2),
    "max_observed_index": max_index_per_cohort,
})
cohort_summary = cohort_summary.reset_index().rename(
    columns={"cohort_month": "cohort_month"}
)
# Convert Period to YYYY-MM string for CSV-friendly output
cohort_summary["cohort_month"] = cohort_summary["cohort_month"].astype(str)


# ---------------------------------------------------------------------------
# 6. Tidy index labels (Period -> YYYY-MM string) and save
# ---------------------------------------------------------------------------
def _stringify_period_index(mat: pd.DataFrame) -> pd.DataFrame:
    out = mat.copy()
    out.index = out.index.astype(str)
    out.index.name = "cohort_month"
    out.columns.name = "cohort_index"
    # Sort by cohort_month ascending and integer column order
    out = out.sort_index()
    out = out.reindex(sorted(out.columns), axis=1)
    return out

retention_matrix = _stringify_period_index(retention_matrix)
revenue_matrix   = _stringify_period_index(revenue_matrix)

retention_matrix.to_csv(OUT_RETENTION)
revenue_matrix.to_csv(OUT_REVENUE)
cohort_summary.to_csv(OUT_SUMMARY, index=False)


# ---------------------------------------------------------------------------
# 7. Methodology document
# ---------------------------------------------------------------------------
methodology = f"""\
P6 - MONTHLY COHORT RETENTION: METHODOLOGY
============================================================
Author : Ashwin Kumar
Dataset: Online Retail II (UCI Machine Learning Repository, 2009-2011).
         Real transactional data from a UK-based, registered, online retail
         company that sells unique all-occasion gift-ware. Most customers
         are wholesalers.

DATA CLEANING RULES (applied upstream; carried into this analysis)
------------------------------------------------------------
The cleaned input file is online_retail_II_cleaned.csv, produced by
applying the following rules to the raw UCI file:

  1. Loaded with utf-8 encoding; InvoiceDate parsed as datetime.
  2. Kept columns: Invoice, StockCode, Description, Quantity,
     InvoiceDate, Price, Customer ID, Country.
  3. Dropped rows where Customer ID is null (cannot be assigned to a cohort).
  4. Dropped rows where Quantity <= 0 (returns / cancellations).
  5. Dropped rows where Price <= 0 (manual adjustments / non-revenue lines).
  6. Removed exact duplicate rows.
  7. Added Revenue = Quantity * Price.

Row-count audit:
  Original rows                 : 1,067,371
  Dropped: null Customer ID     :   243,007
  Dropped: Quantity <= 0        :    18,744
  Dropped: Price <= 0           :        71
  Dropped: exact duplicates     :    26,124
  Cleaned rows                  :   779,425

COHORT DEFINITIONS
------------------------------------------------------------
  cohort_month  = the calendar month (YYYY-MM) of a customer's FIRST
                  purchase in the cleaned dataset.
  order_month   = the calendar month of each individual transaction.
  cohort_index  = integer months elapsed between order_month and
                  cohort_month, i.e. (order_month - cohort_month) in months.
                  Index 0 = acquisition month, 1 = month after, etc.

A customer belongs to exactly one cohort_month (their first-purchase month)
and contributes activity to every cohort_index where they transacted.

USER RETENTION FORMULA
------------------------------------------------------------
For each (cohort_month, cohort_index) cell:

  active_users(c, k)   = count of DISTINCT Customer IDs in cohort c that
                         transacted in cohort_index k.
  cohort_size(c)       = active_users(c, 0).
  retention_pct(c, k)  = active_users(c, k) / cohort_size(c) * 100

By construction retention_pct(c, 0) = 100% for every cohort.

REVENUE RETENTION FORMULA
------------------------------------------------------------
For each (cohort_month, cohort_index) cell:

  revenue(c, k)               = sum of Revenue for cohort c at cohort_index k.
  revenue_retention_pct(c, k) = revenue(c, k) / revenue(c, 0) * 100

Revenue retention can exceed 100% when surviving customers spend more in
later months than the cohort spent in its acquisition month - a healthy
sign for any subscription-like or repeat-purchase business.

COHORT SUMMARY
------------------------------------------------------------
For each cohort_month:
  cohort_size        = unique customers acquired in that month.
  total_revenue      = sum of Revenue across all transactions ever made
                       by that cohort.
  avg_order_value    = mean Revenue per unique Invoice ID for that cohort.
  revenue_per_user   = total_revenue / cohort_size.
  max_observed_index = largest cohort_index observed for that cohort, i.e.
                       how many months of forward observation the data
                       provides for that cohort. Earlier cohorts have a
                       longer observation window than later cohorts.

LIMITATIONS
------------------------------------------------------------
  * Returns and cancellations (Quantity <= 0) are excluded, so revenue
    figures are GROSS and not net of refunds.
  * Rows with null Customer ID (~22.8% of raw rows) are excluded; cohort
    analysis requires customer attribution and these rows cannot be
    assigned to a cohort.
  * The retailer is UK-based and skews toward wholesale buyers. Retention
    behaviour for B2B wholesale is structurally different from B2C
    e-commerce: fewer, larger, more repeat-driven customers.
  * The dataset ends in December 2011; cohorts acquired late in the
    window have very short observation horizons (right-censoring).
    cohort_summary.max_observed_index makes this visible per cohort.
  * Currency units in Price/Revenue follow the source (GBP).

DATASET REFERENCE
------------------------------------------------------------
Online Retail II, UCI Machine Learning Repository (2009-2011).
https://archive.ics.uci.edu/dataset/502/online+retail+ii
"""

OUT_METHOD.write_text(methodology, encoding="utf-8")


# ---------------------------------------------------------------------------
# 8. Console summary
# ---------------------------------------------------------------------------
def _avg_at(idx: int) -> float:
    """Average retention across cohorts that have at least `idx` months of
    forward observation. Skips cohorts where the column is NaN (right-
    censored)."""
    if idx not in retention_matrix.columns:
        return float("nan")
    series = retention_matrix[idx].dropna()
    return float(series.mean()) if len(series) else float("nan")

print("=" * 60)
print("COHORT ANALYSIS COMPLETE")
print("=" * 60)
print()
print("First 10 rows of cohort_summary.csv:")
print(cohort_summary.head(10).to_string(index=False))
print()
print(f"cohort_retention_matrix shape : {retention_matrix.shape}")
print(f"revenue_retention_matrix shape: {revenue_matrix.shape}")
print()
print("Average retention across cohorts (right-censored cohorts excluded per index):")
for k in (1, 3, 6, 12):
    print(f"  Month-{k:<2d} : {_avg_at(k):.2f} %")
print()
print(f"Saved -> {OUT_RETENTION.name}")
print(f"Saved -> {OUT_REVENUE.name}")
print(f"Saved -> {OUT_SUMMARY.name}")
print(f"Saved -> {OUT_METHOD.name}")
