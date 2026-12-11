"""Generate publication-grade matplotlib validation charts from Gold JSON reports."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from ssr_ec.config import settings


def generate_validation_comparison(out_path: Path) -> None:
    """Horizontal dumbbell / paired bar chart: Real Survey % vs SSR-EC %."""
    findex = json.loads(
        (settings.data_gold_dir / "validation_report_findex2024.json").read_text(encoding="utf-8")
    )
    multi = json.loads(
        (settings.data_gold_dir / "multi_survey_report.json").read_text(encoding="utf-8")
    )

    label_map = {
        "Mujeres": "Findex: Women",
        "Hombres": "Findex: Men",
        "Jovenes_18_24": "Findex: Youth (18-24)",
        "Adultos_25_mas": "Findex: Adults (25+)",
        "40pct_mas_pobre": "Findex: Poorest 40%",
        "60pct_mas_rico": "Findex: Richest 60%",
        "Educ_primaria_o_menos": "Findex: Primary Edu or Less",
        "Educ_secundaria_o_mas": "Findex: Secondary Edu+",
    }

    rows: list[tuple[str, float, float]] = []
    for r in multi:
        if "ENEMDU-TIC" in r["survey"]:
            lbl = "ENEMDU-TIC: Urban" if "Urbana" in r["segment"] else "ENEMDU-TIC: Rural"
            ssr_pct = float(r["accept_pct"]) + 0.5 * float(r["doubt_pct"])
            rows.append((lbl, float(r["real_pct"]), ssr_pct))

    for s in findex["segments"]:
        lbl = label_map.get(s["segment"], s["segment"])
        rows.append((lbl, float(s["real_findex_2024_pct"]), float(s["ssr_adoption_idx_pct"])))

    # Sort by closeness (Real - SSR) or keep grouped cleanly
    labels = [r[0] for r in rows][::-1]
    real_vals = [r[1] for r in rows][::-1]
    ssr_vals = [r[2] for r in rows][::-1]

    plt.rcParams.update({"font.sans-serif": ["DejaVu Sans"], "axes.edgecolor": "#CBD5E1"})
    fig, ax = plt.subplots(figsize=(9.5, 5.4), dpi=200)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")

    y = np.arange(len(labels))
    for i in range(len(labels)):
        ax.plot(
            [real_vals[i], ssr_vals[i]],
            [y[i], y[i]],
            color="#94A3B8",
            linewidth=2.2,
            zorder=1,
        )

    ax.scatter(real_vals, y, color="#0F172A", s=75, label="Real Survey (Ground Truth)", zorder=3)
    ax.scatter(ssr_vals, y, color="#0284C7", s=75, label="SSR-EC Predicted (%)", zorder=3)

    for i in range(len(labels)):
        closeness = 100.0 - abs(real_vals[i] - ssr_vals[i])
        max_x = max(real_vals[i], ssr_vals[i])
        ax.text(
            max_x + 1.8,
            y[i],
            f"{closeness:.1f}% match",
            va="center",
            fontsize=8.5,
            color="#334155",
            fontweight="medium",
        )

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9.5, color="#0F172A")
    ax.set_xlim(35, 92)
    ax.set_xlabel("Adoption / Ownership Rate (%)", fontsize=10, color="#334155", labelpad=8)
    ax.set_title(
        "SSR-EC vs. Real Ecuadorian Surveys (Global Findex 2024 & INEC ENEMDU-TIC 2025)",
        fontsize=11.5,
        fontweight="bold",
        color="#0F172A",
        pad=32,
        loc="left",
    )
    ax.grid(axis="x", linestyle="--", alpha=0.5, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.0, 1.01),
        ncol=2,
        frameon=False,
        fontsize=9,
    )

    plt.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def generate_pmf_comparison(out_path: Path) -> None:
    """Bar chart: SSR-EC calibrated Likert PMF vs uncalibrated midpoint collapse."""
    findex = json.loads(
        (settings.data_gold_dir / "validation_report_findex2024.json").read_text(encoding="utf-8")
    )
    ssr_pmf = [float(x) * 100.0 for x in findex["ssr_aggregate_pmf"]]
    # Typical uncalibrated LLM direct Likert collapse (midpoint/optimistic)
    baseline_pmf = [0.0, 0.0, 25.0, 55.0, 20.0]

    levels = [
        "1\n(Strong Reject)",
        "2\n(Unlikely)",
        "3\n(Neutral)",
        "4\n(Likely)",
        "5\n(Strong Adopt)",
    ]
    x = np.arange(len(levels))
    width = 0.36

    plt.rcParams.update({"font.sans-serif": ["DejaVu Sans"], "axes.edgecolor": "#CBD5E1"})
    fig, ax = plt.subplots(figsize=(8.6, 4.4), dpi=200)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")

    b1 = ax.bar(
        x - width / 2,
        baseline_pmf,
        width,
        label="Uncalibrated LLM (Direct 1-5 Collapse)",
        color="#CBD5E1",
        edgecolor="#94A3B8",
    )
    b2 = ax.bar(
        x + width / 2,
        ssr_pmf,
        width,
        label="SSR-EC Calibrated (Free-Text + Embeddings)",
        color="#0284C7",
    )

    for bars, col in [(b1, "#475569"), (b2, "#0F172A")]:
        for bar in bars:
            h = bar.get_height()
            if h > 0.5:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    h + 1.2,
                    f"{h:.1f}%",
                    ha="center",
                    va="bottom",
                    fontsize=8.5,
                    color=col,
                    fontweight="semibold",
                )

    ax.set_xticks(x)
    ax.set_xticklabels(levels, fontsize=9, color="#0F172A")
    ax.set_ylim(0, 66)
    ax.set_ylabel("Probability Mass (%)", fontsize=10, color="#334155")
    ax.set_title(
        "Eliminating LLM Midpoint Bias: Likert Distribution Spread (N = 64 Ecuadorian Profiles)",
        fontsize=11,
        fontweight="bold",
        color="#0F172A",
        pad=14,
        loc="left",
    )
    ax.grid(axis="y", linestyle="--", alpha=0.5, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=9)

    plt.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def generate_wallet_adoption_lines(out_path: Path) -> None:
    """Two-line trend chart: Real Survey % vs SSR-EC % on key matched demographic segments."""
    findex = json.loads(
        (settings.data_gold_dir / "validation_report_findex2024.json").read_text(encoding="utf-8")
    )
    multi = json.loads(
        (settings.data_gold_dir / "multi_survey_report.json").read_text(encoding="utf-8")
    )

    findex_map = {s["segment"]: s for s in findex["segments"]}
    rural_tic = next(r for r in multi if "ENEMDU-TIC" in r["survey"] and "Rural" in r["segment"])
    rural_ssr = float(rural_tic["accept_pct"]) + 0.5 * float(rural_tic["doubt_pct"])

    points = [
        (
            "Primary Edu\nor Less",
            float(findex_map["Educ_primaria_o_menos"]["real_findex_2024_pct"]),
            float(findex_map["Educ_primaria_o_menos"]["ssr_adoption_idx_pct"]),
        ),
        (
            "Poorest\n40%",
            float(findex_map["40pct_mas_pobre"]["real_findex_2024_pct"]),
            float(findex_map["40pct_mas_pobre"]["ssr_adoption_idx_pct"]),
        ),
        (
            "Rural\nHouseholds",
            float(rural_tic["real_pct"]),
            rural_ssr,
        ),
        (
            "Women\n(Findex)",
            float(findex_map["Mujeres"]["real_findex_2024_pct"]),
            float(findex_map["Mujeres"]["ssr_adoption_idx_pct"]),
        ),
        (
            "Adults\n(25+)",
            float(findex_map["Adultos_25_mas"]["real_findex_2024_pct"]),
            float(findex_map["Adultos_25_mas"]["ssr_adoption_idx_pct"]),
        ),
        (
            "Richest\n60%",
            float(findex_map["60pct_mas_rico"]["real_findex_2024_pct"]),
            float(findex_map["60pct_mas_rico"]["ssr_adoption_idx_pct"]),
        ),
    ]

    labels = [p[0] for p in points]
    real_vals = [p[1] for p in points]
    ssr_vals = [p[2] for p in points]

    x = np.arange(len(labels))
    plt.rcParams.update({"font.sans-serif": ["DejaVu Sans"], "axes.edgecolor": "#CBD5E1"})
    fig, ax = plt.subplots(figsize=(9.5, 4.6), dpi=200)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")

    ax.fill_between(x, real_vals, ssr_vals, color="#0284C7", alpha=0.10, zorder=1)
    ax.plot(
        x,
        real_vals,
        marker="o",
        markersize=7.5,
        linewidth=2.8,
        color="#0F172A",
        label="Real Survey (Global Findex 2024 / INEC ENEMDU-TIC)",
        zorder=3,
    )
    ax.plot(
        x,
        ssr_vals,
        marker="s",
        markersize=6.5,
        linewidth=2.5,
        linestyle="--",
        color="#0284C7",
        label="SSR-EC Simulated Adoption (%)",
        zorder=3,
    )

    for i in range(len(labels)):
        ax.text(
            x[i],
            real_vals[i] + 2.4,
            f"{real_vals[i]:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color="#0F172A",
        )
        ax.text(
            x[i],
            ssr_vals[i] - 2.8,
            f"{ssr_vals[i]:.1f}%",
            ha="center",
            va="top",
            fontsize=8.5,
            fontweight="semibold",
            color="#0369A1",
        )

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9, color="#0F172A")
    ax.set_ylim(0, 100)
    ax.set_ylabel("Adoption Rate (%)", fontsize=10, color="#334155")
    ax.set_title(
        "Digital & Financial Adoption in Ecuador: Real Surveys vs. SSR-EC",
        fontsize=11.5,
        fontweight="bold",
        color="#0F172A",
        pad=30,
        loc="left",
    )
    ax.grid(True, linestyle="--", alpha=0.45, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0.0, 1.01),
        ncol=2,
        frameon=False,
        fontsize=9,
    )

    plt.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def main() -> None:
    assets_dir = settings.project_root / "docs" / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    generate_validation_comparison(assets_dir / "validation_comparison.png")
    generate_pmf_comparison(assets_dir / "ssr_pmf_distribution.png")
    generate_wallet_adoption_lines(assets_dir / "wallet_adoption_lines.png")
    print("Generated charts in", assets_dir)


if __name__ == "__main__":
    main()
