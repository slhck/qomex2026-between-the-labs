#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "scipy", "plotnine", "numpy"]
# ///
"""
Analyze the pooling confound in SUREAL analysis.

Compares per-lab SUREAL analyses (each lab analyzed separately, mean bias = 0
per lab) with the pooled analysis (all 213 subjects together, mean bias = 0
globally).
Reads SUREAL output from output/combined/ and output/lab{1..10}/.
Generates plots into plots/.
"""

import json
from pathlib import Path

import pandas as pd
from plotnine import (
    aes,
    coord_flip,
    element_text,
    geom_bar,
    geom_boxplot,
    geom_errorbar,
    geom_hline,
    ggplot,
    labs,
    position_dodge,
    scale_fill_manual,
    theme,
    theme_minimal,
)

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

FIGURE_WIDTH = 8
FIGURE_HEIGHT = 5
BASE_FONT_SIZE = 13


def load_quality_scores(output_path: Path) -> dict:
    """Load quality scores from SUREAL output."""
    with open(output_path / "output.json") as f:
        data = json.load(f)

    scores = {}
    for video in data["dis_videos"]:
        name = video["dis_video_name"]
        if "\\" in name:
            name = name.split("\\")[-1]
        scores[name] = video["models"]["P910"]["quality_score"]
    return scores


def load_observer_params(output_path: Path) -> pd.DataFrame:
    """Load observer bias and inconsistency from SUREAL output."""
    with open(output_path / "output.json") as f:
        data = json.load(f)

    observers = []
    for obs in data["observers"]:
        p910 = obs["models"]["P910"]
        observers.append(
            {
                "observer": obs["observer"],
                "bias": p910["observer_bias"],
                "inconsistency": p910["observer_inconsistency"],
            }
        )
    return pd.DataFrame(observers)


def main():
    project_dir = Path(__file__).parent.parent
    output_dir = project_dir / "output"
    plots_dir = project_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    print("Pooling Confound Analysis")

    # Load pooled and per-lab quality scores
    pooled_scores = load_quality_scores(output_dir / "combined")
    per_lab_scores = {}
    for lab_id in range(1, 11):
        lab_path = output_dir / f"lab{lab_id}"
        if lab_path.exists():
            per_lab_scores[str(lab_id)] = load_quality_scores(lab_path)

    # Compare per-lab vs pooled quality scores
    comparison_data = []
    for video_name in pooled_scores.keys():
        pooled_score = pooled_scores[video_name]
        for lab_id, lab_scores in per_lab_scores.items():
            if video_name in lab_scores:
                comparison_data.append(
                    {
                        "video": video_name,
                        "lab_id": lab_id,
                        "lab_name": LAB_NAMES[lab_id],
                        "pooled_score": pooled_score,
                        "per_lab_score": lab_scores[video_name],
                        "difference": lab_scores[video_name] - pooled_score,
                    }
                )

    df_compare = pd.DataFrame(comparison_data)

    lab_offsets = df_compare.groupby("lab_id").agg(
        {"difference": ["mean", "std"], "lab_name": "first"}
    )
    lab_offsets.columns = ["mean_offset", "std_offset", "lab_name"]
    lab_offsets = lab_offsets.reset_index()

    # Load pooled observer params and calculate mean bias per lab
    pooled_observers = load_observer_params(output_dir / "combined")
    pooled_observers["lab_id"] = pooled_observers["observer"].apply(
        lambda x: x.split("_")[0][1:]
    )
    pooled_lab_bias = pooled_observers.groupby("lab_id")["bias"].mean().reset_index()
    pooled_lab_bias.columns = ["lab_id", "pooled_mean_bias"]
    merged = lab_offsets.merge(pooled_lab_bias, on="lab_id")

    # Variance decomposition
    per_lab_bias_stats = []
    for lab_id in range(1, 11):
        lab_path = output_dir / f"lab{lab_id}"
        if lab_path.exists():
            obs = load_observer_params(lab_path)
            per_lab_bias_stats.append(
                {
                    "lab_id": str(lab_id),
                    "lab_name": LAB_NAMES[str(lab_id)],
                    "n_subjects": len(obs),
                    "bias_std": obs["bias"].std(),
                }
            )

    df_per_lab_bias = pd.DataFrame(per_lab_bias_stats)

    within_lab_var = (df_per_lab_bias["bias_std"] ** 2).mean()
    between_lab_var = merged["mean_offset"].var()
    icc = between_lab_var / (between_lab_var + within_lab_var)

    print(f"Within-lab variance:  {within_lab_var:.4f} (SD={within_lab_var**0.5:.4f})")
    print(
        f"Between-lab variance: {between_lab_var:.4f} (SD={between_lab_var**0.5:.4f})"
    )
    print(f"ICC: {icc:.4f} ({icc * 100:.1f}% of variance is between-lab)")

    # --- Plots ---

    lab_order = merged.sort_values("pooled_mean_bias")["lab_name"].tolist()

    # Plot 1: Quality score offset by lab
    merged["lab_name"] = pd.Categorical(
        merged["lab_name"], categories=lab_order, ordered=True
    )

    p_offset = (
        ggplot(merged, aes(x="lab_name", y="mean_offset"))
        + geom_bar(stat="identity", fill="steelblue", width=0.7)
        + geom_hline(yintercept=0, linetype="dashed", color="red")
        + geom_errorbar(
            aes(ymin="mean_offset - std_offset", ymax="mean_offset + std_offset"),
            width=0.2,
        )
        + labs(x="", y="Quality Score Offset (Per-Lab - Pooled)")
        + coord_flip()
        + theme_minimal(base_size=BASE_FONT_SIZE)
        + theme(
            figure_size=(FIGURE_WIDTH, FIGURE_HEIGHT),
            axis_text=element_text(color="black"),
        )
    )
    p_offset.save(plots_dir / "confound_quality_offset.png", dpi=150)

    # Plot 2: Per-lab vs pooled bias distributions
    all_per_lab_bias = []
    for lab_id in range(1, 11):
        lab_path = output_dir / f"lab{lab_id}"
        if lab_path.exists():
            obs = load_observer_params(lab_path)
            obs["lab_id"] = str(lab_id)
            obs["lab_name"] = LAB_NAMES[str(lab_id)]
            obs["analysis"] = "Per-Lab"
            all_per_lab_bias.append(obs)

    df_per_lab_all = pd.concat(all_per_lab_bias, ignore_index=True)

    pooled_observers["lab_name"] = pooled_observers["lab_id"].map(LAB_NAMES)
    pooled_observers["analysis"] = "Pooled"

    df_both = pd.concat(
        [
            df_per_lab_all[["observer", "bias", "lab_id", "lab_name", "analysis"]],
            pooled_observers[["observer", "bias", "lab_id", "lab_name", "analysis"]],
        ],
        ignore_index=True,
    )

    df_both["lab_name"] = pd.Categorical(
        df_both["lab_name"], categories=lab_order, ordered=True
    )

    p_comparison = (
        ggplot(df_both, aes(x="lab_name", y="bias", fill="analysis"))
        + geom_boxplot(position=position_dodge(width=0.8), width=0.7, outlier_shape="")
        + geom_hline(yintercept=0, linetype="dashed", color="red", alpha=0.7)
        + scale_fill_manual(values={"Per-Lab": "#2E86AB", "Pooled": "#E94F37"})
        + labs(x="", y="Subject Bias", fill="Analysis")
        + coord_flip()
        + theme_minimal(base_size=BASE_FONT_SIZE)
        + theme(
            figure_size=(FIGURE_WIDTH, FIGURE_HEIGHT),
            axis_text=element_text(color="black"),
            legend_position="top",
        )
    )
    p_comparison.save(plots_dir / "confound_bias_comparison.png", dpi=150)

    print("Saved: confound_quality_offset.png, confound_bias_comparison.png")
    print("Done.")


if __name__ == "__main__":
    main()
