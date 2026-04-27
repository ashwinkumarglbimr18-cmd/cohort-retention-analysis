"""
P6 - Cohort Retention Charts
Author: Ashwin Kumar

Produces three hiring-manager-friendly charts from the cohort outputs:

  1. cohort_retention_heatmap.png
  2. revenue_retention_heatmap.png
  3. cohort_quality.png

Inputs (workspace):
  cohort_retention_matrix.csv
  revenue_retention_matrix.csv
  cohort_summary.csv
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

# ---------------------------------------------------------------------------
# Paths and design tokens
# ---------------------------------------------------------------------------
WS = Path("/home/user/workspace")

RETENTION_CSV = WS / "cohort_retention_matrix.csv"
REVENUE_CSV   = WS / "revenue_retention_matrix.csv"
SUMMARY_CSV   = WS / "cohort_summary.csv"

OUT_C1 = WS / "cohort_retention_heatmap.png"
OUT_C2 = WS / "revenue_retention_heatmap.png"
OUT_C3 = WS / "cohort_quality.png"

TEAL  = "#01696F"
GRAY  = "#7A7974"
INK   = "#28251D"
RULE  = "#D4D1CA"
BG    = "#FFFFFF"
FAINT = "#BAB9B4"
FOOTER = "Ashwin Kumar"

plt.rcParams.update({
    "font.family":       "DejaVu Sans",
    "font.size":         10,
    "axes.edgecolor":    RULE,
    "axes.labelcolor":   INK,
    "axes.titlecolor":   INK,
    "xtick.color":       INK,
    "ytick.color":       INK,
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "figure.facecolor":  BG,
    "axes.facecolor":    BG,
    "savefig.facecolor": BG,
    "savefig.dpi":       300,
})

# White -> Teal colormap for heatmaps
WHITE_TEAL = LinearSegmentedColormap.from_list(
    "white_teal", ["#FFFFFF", "#D5E8E9", "#7FB6BB", "#3E8C92", TEAL]
)


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
ret = pd.read_csv(RETENTION_CSV, index_col="cohort_month")
rev = pd.read_csv(REVENUE_CSV,   index_col="cohort_month")
summary = pd.read_csv(SUMMARY_CSV)

# Make sure column order is integer-sorted
ret.columns = ret.columns.astype(int)
rev.columns = rev.columns.astype(int)
ret = ret.reindex(sorted(ret.columns), axis=1).sort_index()
rev = rev.reindex(sorted(rev.columns), axis=1).sort_index()


# ---------------------------------------------------------------------------
# Helper: draw a heatmap with cell labels, NaN cells left blank/white
# ---------------------------------------------------------------------------
def draw_heatmap(
    matrix: pd.DataFrame,
    *,
    title: str,
    subtitle: str,
    out_path: Path,
    vmax: float,
    cbar_label: str,
):
    n_rows, n_cols = matrix.shape
    fig, ax = plt.subplots(figsize=(15, 8))

    # Mask NaN (right-censored cells); imshow paints them with cmap "bad" color
    masked = np.ma.masked_invalid(matrix.to_numpy(dtype=float))
    cmap = WHITE_TEAL.copy()
    cmap.set_bad(color=BG)  # white for missing

    im = ax.imshow(
        masked,
        aspect="auto",
        cmap=cmap,
        vmin=0,
        vmax=vmax,
        interpolation="nearest",
    )

    # Cell labels
    for i in range(n_rows):
        for j in range(n_cols):
            v = matrix.iat[i, j]
            if pd.isna(v):
                continue
            # Pick text color based on cell darkness
            txt_color = "white" if v >= vmax * 0.55 else INK
            ax.text(
                j, i, f"{v:.1f}",
                ha="center", va="center",
                fontsize=7.2, color=txt_color,
            )

    # Axes
    ax.set_xticks(range(n_cols))
    ax.set_xticklabels([str(c) for c in matrix.columns], fontsize=9)
    ax.set_yticks(range(n_rows))
    ax.set_yticklabels([str(i) for i in matrix.index], fontsize=9)
    ax.set_xlabel("Months since first purchase (cohort index)", fontsize=10, color=INK)
    ax.set_ylabel("Acquisition month (cohort)", fontsize=10, color=INK)

    # Light gridlines between cells
    ax.set_xticks(np.arange(-0.5, n_cols, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, n_rows, 1), minor=True)
    ax.grid(which="minor", color=BG, linewidth=1.0)
    ax.tick_params(which="minor", length=0)
    ax.tick_params(axis="both", which="major", length=0)

    # Titles
    fig.suptitle(title, fontsize=15, fontweight="bold", color=INK, x=0.07, ha="left", y=0.965)
    fig.text(0.07, 0.915, subtitle, fontsize=10.5, color=GRAY, ha="left")

    # Colorbar
    cbar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.015)
    cbar.set_label(cbar_label, fontsize=9, color=INK)
    cbar.outline.set_edgecolor(RULE)
    cbar.ax.tick_params(labelsize=8, color=RULE, labelcolor=INK)

    # Footer
    fig.text(0.99, 0.012, FOOTER, fontsize=8, color=FAINT, ha="right")

    fig.tight_layout(rect=[0.04, 0.03, 1, 0.90])
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor=BG)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 1 - User retention heatmap
# ---------------------------------------------------------------------------
draw_heatmap(
    ret,
    title="Cohort User Retention by Acquisition Month",
    subtitle=("Dec 2009 wholesale founder cohort holds ~35%+ at Month 12; "
              "later B2C-skewed cohorts follow a shallower curve"),
    out_path=OUT_C1,
    vmax=100,
    cbar_label="Retention %",
)

# ---------------------------------------------------------------------------
# Chart 2 - Revenue retention heatmap
# ---------------------------------------------------------------------------
draw_heatmap(
    rev,
    title="Cohort Revenue Retention by Acquisition Month",
    subtitle=("Surviving customers spend 25.4% of their Month-0 revenue every "
              "Month 12 — retention customers are compounding spenders"),
    out_path=OUT_C2,
    vmax=150,
    cbar_label="Revenue retention %",
)


# ---------------------------------------------------------------------------
# Chart 3 - Cohort quality (TWO PANELS sharing x-axis to avoid dual-axis clutter)
#   Top    : bars  - cohort_size (teal)
#   Bottom : line  - revenue_per_user (gray, with markers)
# ---------------------------------------------------------------------------
summary_sorted = summary.sort_values("cohort_month").reset_index(drop=True)
x_labels = summary_sorted["cohort_month"].tolist()
x_pos    = np.arange(len(x_labels))
sizes    = summary_sorted["cohort_size"].to_numpy()
rpu      = summary_sorted["revenue_per_user"].to_numpy()

fig, (ax_top, ax_bot) = plt.subplots(
    2, 1, figsize=(14, 8.2), sharex=True,
    gridspec_kw={"height_ratios": [1.25, 1.0], "hspace": 0.18},
)

# --- Top panel: bars (cohort size) ---
ax_top.bar(x_pos, sizes, width=0.72, color=TEAL, edgecolor="none", zorder=2)
ax_top.set_ylabel("Cohort size (customers)", color=INK, fontsize=10.5)
ax_top.tick_params(axis="y", colors=INK)
ax_top.set_ylim(0, max(sizes) * 1.20)
ax_top.grid(axis="y", color=RULE, linewidth=0.6, alpha=0.7, zorder=0)
ax_top.set_axisbelow(True)
for spine in ("top", "right"):
    ax_top.spines[spine].set_visible(False)
ax_top.spines["left"].set_color(RULE)
ax_top.spines["bottom"].set_color(RULE)

# Bar value labels - above each bar, INK
for xi, s in zip(x_pos, sizes):
    ax_top.text(xi, s + max(sizes) * 0.018, f"{int(s):,}",
                ha="center", va="bottom", fontsize=8.5, color=INK, zorder=4)

# Annotate the Dec 2009 bar (text in upper-right empty area, gentle arrow down)
if "2009-12" in x_labels:
    i0 = x_labels.index("2009-12")
    ax_top.annotate(
        "Dec 2009: 955 customers · £8,917/user",
        xy=(i0 + 0.35, sizes[i0]),
        xytext=(i0 + 3.0, max(sizes) * 1.12),
        fontsize=10.5, color=INK, fontweight="semibold",
        ha="left", va="center",
        arrowprops=dict(arrowstyle="->", color=INK, lw=1.0,
                        connectionstyle="arc3,rad=0.18"),
        zorder=5,
    )

# --- Bottom panel: line (revenue per user) ---
ax_bot.plot(x_pos, rpu, color=GRAY, linewidth=2.0, marker="o",
            markersize=6, markerfacecolor=GRAY, markeredgecolor="white",
            markeredgewidth=1.2, zorder=3)
ax_bot.set_ylabel("Revenue per user (£)", color=INK, fontsize=10.5)
ax_bot.tick_params(axis="y", colors=INK)
ax_bot.set_ylim(0, max(rpu) * 1.18)
ax_bot.grid(axis="y", color=RULE, linewidth=0.6, alpha=0.7, zorder=0)
ax_bot.set_axisbelow(True)
for spine in ("top", "right"):
    ax_bot.spines[spine].set_visible(False)
ax_bot.spines["left"].set_color(RULE)
ax_bot.spines["bottom"].set_color(RULE)
ax_bot.set_xticks(x_pos)
ax_bot.set_xticklabels(x_labels, fontsize=8.5, rotation=35, ha="right")
# Format y-axis with thousands separator
ax_bot.yaxis.set_major_formatter(
    plt.FuncFormatter(lambda v, _: f"{int(v):,}")
)
ax_top.yaxis.set_major_formatter(
    plt.FuncFormatter(lambda v, _: f"{int(v):,}")
)

# RPU value labels - whole pounds above markers
for xi, v in zip(x_pos, rpu):
    ax_bot.text(xi, v + max(rpu) * 0.055, f"£{v:,.0f}",
                ha="center", va="bottom", fontsize=7.8, color=INK, zorder=4)

# Title block
fig.suptitle("Cohort Quality: Dec 2009 Founder Cohort Carries 49% of Lifetime Revenue",
             fontsize=15, fontweight="bold", color=INK, x=0.06, ha="left", y=0.975)
fig.text(0.06, 0.935,
         "Top: customers acquired per month   ·   Bottom: lifetime revenue per acquired customer",
         fontsize=10.5, color=GRAY, ha="left")

# Footer
fig.text(0.99, 0.012, FOOTER, fontsize=8, color=FAINT, ha="right")

fig.subplots_adjust(left=0.07, right=0.98, top=0.90, bottom=0.10, hspace=0.20)
fig.savefig(OUT_C3, dpi=300, bbox_inches="tight", facecolor=BG)
plt.close(fig)


# ---------------------------------------------------------------------------
# Print saved filenames
# ---------------------------------------------------------------------------
print("Saved files:")
for p in (OUT_C1, OUT_C2, OUT_C3, WS / "p6_charts.py"):
    print(f"  {p}")
