#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "scipy", "plotnine", "openpyxl", "statsmodels"]
# ///
"""
Analyze between-lab differences in VQEG MM2 subjective data using SUREAL output.

Three hypotheses from the paper:
  H1: Between-lab differences in subject parameters (bias, inconsistency)
  H2: Response style differences (scale usage patterns)
  H3: Content-dependent lab effects

Reads SUREAL output from output/combined/output.json and raw ratings from the
Excel source file. Generates plots into plots/.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from plotnine import (
    aes,
    coord_flip,
    element_text,
    geom_bar,
    geom_boxplot,
    geom_jitter,
    geom_text,
    geom_tile,
    geom_vline,
    ggplot,
    guides,
    labs,
    position_stack,
    scale_color_manual,
    scale_fill_gradient2,
    scale_fill_manual,
    theme,
    theme_minimal,
)
from scipy import stats

LAB_NAMES = {
    "1": "NTIA Lab",
    "2": "NTIA Cafe",
    "3": "Intel",
    "4": "IRCCyN BT500",
    "5": "IRCCyN Tablet",
    "6": "Technicolor Dark",
    "7": "Technicolor Patio",
    "8": "AGH Lab",
    "9": "AGH Hallway",
    "10": "Opticom",
}

LAB_INFO = {
    "1": {"name": "NTIA Lab", "environment": "Controlled", "country": "USA"},
    "2": {"name": "NTIA Cafe", "environment": "Public", "country": "USA"},
    "3": {"name": "Intel", "environment": "Controlled", "country": "USA"},
    "4": {"name": "IRCCyN BT500", "environment": "Controlled", "country": "France"},
    "5": {"name": "IRCCyN Tablet", "environment": "Public", "country": "France"},
    "6": {"name": "Technicolor Dark", "environment": "Controlled", "country": "France"},
    "7": {"name": "Technicolor Patio", "environment": "Public", "country": "France"},
    "8": {"name": "AGH Lab", "environment": "Controlled", "country": "Poland"},
    "9": {"name": "AGH Hallway", "environment": "Public", "country": "Poland"},
    "10": {"name": "Opticom", "environment": "Controlled", "country": "Germany"},
}

ENV_COLORS = {"Controlled": "#2E86AB", "Public": "#E94F37"}

FIGURE_WIDTH = 8
FIGURE_HEIGHT = 5
BASE_FONT_SIZE = 13


def load_sureal_results(output_dir: Path) -> pd.DataFrame:
    """Load SUREAL results and extract observer parameters."""
    with open(output_dir / "output.json") as f:
        data = json.load(f)

    observers = []
    for obs in data["observers"]:
        subj_id = obs["observer"]
        lab_id = subj_id.split("_")[0][1:]
        p910 = obs["models"]["P910"]
        observers.append(
            {
                "subject_id": subj_id,
                "lab_id": lab_id,
                "lab_name": LAB_NAMES.get(lab_id, lab_id),
                "environment": LAB_INFO.get(lab_id, {}).get("environment", "Unknown"),
                "country": LAB_INFO.get(lab_id, {}).get("country", "Unknown"),
                "bias": p910["observer_bias"],
                "inconsistency": p910["observer_inconsistency"],
            }
        )

    return pd.DataFrame(observers)


def analyze_h1(df: pd.DataFrame, plots_dir: Path):
    """H1: Between-lab differences in subject parameters."""
    print("H1: Subject Parameters by Laboratory")

    summary = (
        df.groupby(["lab_id", "lab_name"])
        .agg({"bias": ["mean", "std", "count"], "inconsistency": ["mean", "std"]})
        .round(3)
    )
    summary.columns = ["bias_mean", "bias_std", "n", "incon_mean", "incon_std"]
    summary = summary.reset_index()
    print(summary.to_string(index=False))

    lab_ids = sorted(df["lab_id"].unique(), key=int)
    bias_by_lab = [df[df["lab_id"] == lab]["bias"].values for lab in lab_ids]
    incon_by_lab = [df[df["lab_id"] == lab]["inconsistency"].values for lab in lab_ids]

    h_bias, p_bias = stats.kruskal(*bias_by_lab)
    h_incon, p_incon = stats.kruskal(*incon_by_lab)

    print(f"Kruskal-Wallis Bias: H={h_bias:.2f}, p={p_bias:.6f}")
    print(f"Kruskal-Wallis Inconsistency: H={h_incon:.2f}, p={p_incon:.6f}")

    # Order labs by mean bias for all plots
    summary = summary.sort_values("bias_mean")
    lab_order = summary["lab_name"].tolist()

    # Bias boxplot
    df_bias = df.copy()
    df_bias["lab_name"] = pd.Categorical(
        df_bias["lab_name"], categories=lab_order, ordered=True
    )

    p_bias_plot = (
        ggplot(df_bias, aes(x="lab_name", y="bias"))
        + geom_boxplot(aes(fill="environment"), alpha=0.7, outlier_shape="")
        + geom_jitter(aes(color="environment"), height=0.15, alpha=0.5, size=2)
        + geom_vline(xintercept=0, linetype="dashed", color="red", alpha=0.7)
        + scale_fill_manual(values=ENV_COLORS)
        + scale_color_manual(values=ENV_COLORS)
        + labs(x="", y="Subject Bias", fill="Environment")
        + coord_flip()
        + theme_minimal(base_size=BASE_FONT_SIZE)
        + theme(
            figure_size=(FIGURE_WIDTH, FIGURE_HEIGHT),
            legend_position="top",
            axis_text=element_text(size=BASE_FONT_SIZE, color="black"),
        )
        + guides(color=False)
    )
    p_bias_plot.save(plots_dir / "table2_bias.png", dpi=150)

    # Inconsistency boxplot
    df_incon = df.copy()
    df_incon["lab_name"] = pd.Categorical(
        df_incon["lab_name"], categories=lab_order, ordered=True
    )

    p_incon_plot = (
        ggplot(df_incon, aes(x="lab_name", y="inconsistency"))
        + geom_boxplot(aes(fill="environment"), alpha=0.7, outlier_shape="")
        + geom_jitter(aes(color="environment"), height=0.15, alpha=0.5, size=2)
        + scale_fill_manual(values=ENV_COLORS)
        + scale_color_manual(values=ENV_COLORS)
        + labs(x="", y="Subject Inconsistency", fill="Environment")
        + coord_flip()
        + theme_minimal(base_size=BASE_FONT_SIZE)
        + theme(
            figure_size=(FIGURE_WIDTH, FIGURE_HEIGHT),
            legend_position="top",
            axis_text=element_text(size=BASE_FONT_SIZE, color="black"),
        )
        + guides(color=False)
    )
    p_incon_plot.save(plots_dir / "table2_inconsistency.png", dpi=150)

    print("Saved: table2_bias.png, table2_inconsistency.png")
    return {
        "h_bias": h_bias,
        "p_bias": p_bias,
        "h_incon": h_incon,
        "p_incon": p_incon,
        "lab_order": lab_order,
    }


def load_raw_ratings(excel_path: Path, clip_names_ref: list) -> pd.DataFrame:
    """Load raw ratings from Excel for response style analysis."""
    from convert_mm2_to_sureal import LAB_INFO as LAB_INFO_CONVERT
    from convert_mm2_to_sureal import read_lab_data

    all_ratings = []
    for lab_id in LAB_INFO_CONVERT.keys():
        df, clip_col, subject_cols = read_lab_data(excel_path, lab_id, clip_names_ref)
        for subj_col in subject_cols:
            for _, row in df.iterrows():
                score = row[subj_col]
                if pd.notna(score):
                    all_ratings.append(
                        {
                            "lab_id": lab_id,
                            "lab_name": LAB_NAMES.get(lab_id, lab_id),
                            "subject_id": f"L{lab_id}_{subj_col}",
                            "clip": row[clip_col],
                            "score": int(score),
                        }
                    )

    return pd.DataFrame(all_ratings)


def analyze_h2(ratings_df: pd.DataFrame, plots_dir: Path, lab_order: list):
    """H2: Response style differences."""
    print("\nH2: Scale Usage by Laboratory")

    subject_stats = []
    for (lab_id, subj_id), group in ratings_df.groupby(["lab_id", "subject_id"]):
        scores = group["score"].values
        counts = np.bincount(scores, minlength=6)[1:6]
        props = counts / len(scores)

        entropy = -np.sum(props[props > 0] * np.log2(props[props > 0]))
        subject_stats.append(
            {
                "lab_id": lab_id,
                "lab_name": LAB_NAMES.get(lab_id, lab_id),
                "subject_id": subj_id,
                "entropy": entropy,
                "extreme_prop": props[0] + props[4],
                "middle_prop": props[2],
                "prop_1": props[0],
                "prop_2": props[1],
                "prop_3": props[2],
                "prop_4": props[3],
                "prop_5": props[4],
            }
        )

    df_style = pd.DataFrame(subject_stats)

    lab_ids = sorted(df_style["lab_id"].unique(), key=int)
    entropy_by_lab = [
        df_style[df_style["lab_id"] == lab]["entropy"].values for lab in lab_ids
    ]
    extreme_by_lab = [
        df_style[df_style["lab_id"] == lab]["extreme_prop"].values for lab in lab_ids
    ]
    middle_by_lab = [
        df_style[df_style["lab_id"] == lab]["middle_prop"].values for lab in lab_ids
    ]

    h_entropy, p_entropy = stats.kruskal(*entropy_by_lab)
    h_extreme, p_extreme = stats.kruskal(*extreme_by_lab)
    h_middle, p_middle = stats.kruskal(*middle_by_lab)

    print(f"Kruskal-Wallis Entropy: H={h_entropy:.2f}, p={p_entropy:.4f}")
    print(f"Kruskal-Wallis Extreme: H={h_extreme:.2f}, p={p_extreme:.4f}")
    print(f"Kruskal-Wallis Middle: H={h_middle:.2f}, p={p_middle:.4f}")

    # Stacked bar chart of scale usage
    scale_summary = (
        df_style.groupby("lab_id")[["prop_1", "prop_2", "prop_3", "prop_4", "prop_5"]]
        .mean()
        .round(3)
    )
    scale_long = scale_summary.reset_index().melt(
        id_vars=["lab_id"],
        value_vars=["prop_1", "prop_2", "prop_3", "prop_4", "prop_5"],
        var_name="rating",
        value_name="proportion",
    )
    acr_labels = {
        "prop_1": "Bad",
        "prop_2": "Poor",
        "prop_3": "Fair",
        "prop_4": "Good",
        "prop_5": "Excellent",
    }
    scale_long["rating"] = scale_long["rating"].map(acr_labels)
    scale_long["lab_name"] = scale_long["lab_id"].map(LAB_NAMES)
    scale_long["lab_name"] = pd.Categorical(
        scale_long["lab_name"], categories=lab_order, ordered=True
    )
    scale_long["rating"] = pd.Categorical(
        scale_long["rating"],
        categories=["Bad", "Poor", "Fair", "Good", "Excellent"],
        ordered=True,
    )

    rating_colors = {
        "Bad": "#d73027",
        "Poor": "#fc8d59",
        "Fair": "#fee090",
        "Good": "#91bfdb",
        "Excellent": "#4575b4",
    }

    p_stacked = (
        ggplot(scale_long, aes(x="lab_name", y="proportion", fill="rating"))
        + geom_bar(stat="identity", position=position_stack(reverse=True), width=0.8)
        + scale_fill_manual(values=rating_colors)
        + labs(x="", y="Proportion of Ratings", fill="Rating")
        + coord_flip()
        + theme_minimal(base_size=BASE_FONT_SIZE)
        + theme(
            figure_size=(FIGURE_WIDTH, FIGURE_HEIGHT * 0.8),
            legend_position="top",
            axis_text=element_text(size=BASE_FONT_SIZE, color="black"),
        )
    )
    p_stacked.save(plots_dir / "table3_scale_usage_stacked.png", dpi=150)
    print("Saved: table3_scale_usage_stacked.png")


def analyze_h3(ratings_df: pd.DataFrame, plots_dir: Path, lab_order: list):
    """H3: Content-dependent lab effects."""
    print("\nH3: Content-Dependent Lab Effects")

    from convert_mm2_to_sureal import get_content_names, parse_clip_info
    from statsmodels.stats.multitest import multipletests

    content_names = get_content_names()

    ratings_df = ratings_df.copy()
    ratings_df["content_id"] = ratings_df["clip"].apply(
        lambda c: (info := parse_clip_info(c)) and info["content_id"]
    )
    ratings_df = ratings_df.dropna(subset=["content_id"])
    ratings_df["content_id"] = ratings_df["content_id"].astype(int)
    ratings_df["content_name"] = ratings_df["content_id"].map(content_names)

    content_results = []
    for content_id in sorted(ratings_df["content_id"].unique()):
        content_data = ratings_df[ratings_df["content_id"] == content_id]
        lab_ids = sorted(content_data["lab_id"].unique(), key=int)
        scores_by_lab = [
            content_data[content_data["lab_id"] == lab]["score"].values
            for lab in lab_ids
        ]
        valid = [s for s in scores_by_lab if len(s) > 0]
        if len(valid) > 1:
            h, p = stats.kruskal(*valid)
            content_results.append(
                {
                    "content_id": content_id,
                    "content_name": content_names.get(content_id, f"C{content_id}"),
                    "H": h,
                    "p": p,
                }
            )

    df_content = pd.DataFrame(content_results)
    _, p_adjusted, _, _ = multipletests(df_content["p"].values, method="fdr_bh")
    df_content["p_adjusted"] = p_adjusted
    df_content["significant"] = df_content["p_adjusted"] < 0.05
    df_content["sig_label"] = df_content["p_adjusted"].apply(
        lambda p: "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
    )

    for _, row in df_content.iterrows():
        print(
            f"  {row['content_name']}: H={row['H']:.2f}, p_adj={row['p_adjusted']:.4f} {row['sig_label']}"
        )

    n_sig = df_content["significant"].sum()
    print(
        f"{n_sig}/{len(df_content)} contents with significant lab effects (FDR-corrected)"
    )

    # Bar chart of H statistics
    df_content = df_content.sort_values("H", ascending=True)
    df_content["content_name"] = pd.Categorical(
        df_content["content_name"],
        categories=df_content["content_name"].tolist(),
        ordered=True,
    )

    p_content = (
        ggplot(df_content, aes(x="content_name", y="H", fill="significant"))
        + geom_bar(stat="identity", width=0.7)
        + geom_text(aes(label="sig_label"), ha="left", nudge_y=1, size=BASE_FONT_SIZE)
        + scale_fill_manual(
            values={True: "#e41a1c", False: "#999999"},
            labels={True: "p < 0.05", False: "n.s."},
        )
        + labs(x="", y="Kruskal-Wallis H Statistic", fill="Significance")
        + coord_flip()
        + theme_minimal(base_size=BASE_FONT_SIZE)
        + theme(
            figure_size=(FIGURE_WIDTH, FIGURE_HEIGHT),
            legend_position="top",
            axis_text=element_text(size=BASE_FONT_SIZE, color="black"),
        )
    )
    p_content.save(plots_dir / "table4_content_effects.png", dpi=150)

    # Heatmap of mean ratings by lab and content
    pivot = (
        ratings_df.groupby(["lab_name", "content_name"])["score"].mean().reset_index()
    )
    pivot.columns = ["lab_name", "content_name", "mean_score"]
    pivot["lab_name"] = pd.Categorical(
        pivot["lab_name"], categories=lab_order, ordered=True
    )
    pivot["label"] = pivot["mean_score"].round(2).astype(str)

    p_heatmap = (
        ggplot(pivot, aes(x="content_name", y="lab_name", fill="mean_score"))
        + geom_tile(color="white", size=0.3)
        + geom_text(aes(label="label"), size=BASE_FONT_SIZE - 3, color="black")
        + scale_fill_gradient2(low="#d73027", mid="#ffffbf", high="#1a9850", midpoint=3)
        + labs(x="Content", y="", fill="Mean\nRating")
        + theme_minimal(base_size=BASE_FONT_SIZE)
        + theme(
            axis_text_x=element_text(
                rotation=45, ha="right", size=BASE_FONT_SIZE - 1, color="black"
            ),
            axis_text_y=element_text(size=BASE_FONT_SIZE, color="black"),
            figure_size=(FIGURE_WIDTH + 2, FIGURE_HEIGHT),
            legend_position="right",
        )
    )
    p_heatmap.save(plots_dir / "table4_content_heatmap.png", dpi=150)
    print("Saved: table4_content_effects.png, table4_content_heatmap.png")


def main():
    project_dir = Path(__file__).parent.parent
    output_dir = project_dir / "output"
    plots_dir = project_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    print("Loading SUREAL results...")
    df_subjects = load_sureal_results(output_dir / "combined")

    h1_results = analyze_h1(df_subjects, plots_dir)

    print("\nLoading raw ratings...")
    excel_path = project_dir / "data" / "vqegMM6_subjective_data.xlsx"
    df_ref = pd.read_excel(excel_path, sheet_name="1")
    clip_names_ref = list(df_ref[df_ref.columns[0]].head(60))
    ratings_df = load_raw_ratings(excel_path, clip_names_ref)

    lab_order = h1_results["lab_order"]
    analyze_h2(ratings_df, plots_dir, lab_order)
    analyze_h3(ratings_df, plots_dir, lab_order)

    print("\nDone.")


if __name__ == "__main__":
    main()
