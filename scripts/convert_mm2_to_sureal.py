#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "openpyxl"]
# ///
"""
Convert VQEG MM2 subjective data (Excel) to SUREAL-compatible Python dataset files.

Reads vqegMM6_subjective_data.xlsx and produces:
- Individual dataset files for each lab (mm2_lab{N}_dataset.py)
- Combined dataset file with all labs (mm2_combined_dataset.py)

These files are consumed by the SUREAL CLI:
    sureal --dataset sureal_datasets/mm2_combined_dataset.py --models P910 --output-dir output/combined
"""

import re
from pathlib import Path

import pandas as pd

CONTENT_ID_MAP = {1: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 9: 7, 10: 8, 11: 9}


def parse_clip_info(clip_name) -> dict:
    """Parse clip name to extract content_id (SRC) and coding info (HRC)."""
    if isinstance(clip_name, bytes):
        clip_name = clip_name.decode("utf-8", errors="replace")
    clip_name = str(clip_name)
    if "\\" in clip_name:
        clip_name = clip_name.split("\\")[-1]
    if "/" in clip_name:
        clip_name = clip_name.split("/")[-1]

    match = re.match(r"C(\d+)-H(\w+)-A(\w+)\.wmv", clip_name)
    if match:
        original_content_id = int(match.group(1))
        content_id = CONTENT_ID_MAP.get(original_content_id)
        if content_id is None:
            return None
        return {
            "content_id": content_id,
            "video_hrc": match.group(2),
            "audio_hrc": match.group(3),
            "is_reference": match.group(2) == "orig" and match.group(3) == "orig",
        }
    return None


def get_content_names() -> dict:
    """Map content IDs (0-indexed) to content names."""
    return {
        0: "AspenTrees",
        1: "BigGreenRabbit",
        2: "BigBuckBunny",
        3: "ElephantsDream",
        4: "TheFoot_Lyrics",
        5: "TheFoot_Instruments",
        6: "FootballHalftime",
        7: "MusicTrio",
        8: "SpeedBag",
        9: "DushanbeTeaHouse",
    }


LAB_INFO = {
    "1": {
        "name": "NTIA_lab",
        "environment": "controlled",
        "country": "USA",
        "language": "English",
    },
    "2": {
        "name": "NTIA_cafeteria",
        "environment": "public",
        "country": "USA",
        "language": "English",
    },
    "3": {
        "name": "Intel",
        "environment": "controlled",
        "country": "USA",
        "language": "English",
    },
    "4": {
        "name": "IRCCyN_BT500",
        "environment": "controlled",
        "country": "France",
        "language": "French",
    },
    "5": {
        "name": "IRCCyN_Tablet",
        "environment": "public",
        "country": "France",
        "language": "French",
    },
    "6": {
        "name": "Technicolor_Dark",
        "environment": "controlled",
        "country": "France",
        "language": "French",
    },
    "7": {
        "name": "Technicolor_Patio",
        "environment": "public",
        "country": "France",
        "language": "French",
    },
    "8": {
        "name": "AGH_Lab",
        "environment": "controlled",
        "country": "Poland",
        "language": "Polish",
    },
    "9": {
        "name": "AGH_Hallway",
        "environment": "public",
        "country": "Poland",
        "language": "Polish",
    },
    "10": {
        "name": "Opticom",
        "environment": "controlled",
        "country": "Germany",
        "language": "German",
    },
}


def read_lab_data(
    excel_path: Path, sheet_name: str, clip_names_ref: list = None
) -> tuple[pd.DataFrame, str, list]:
    """Read a single lab's data from Excel sheet."""
    df = pd.read_excel(excel_path, sheet_name=sheet_name)
    clip_col = df.columns[0]

    all_cols = list(df.columns)
    subject_cols = []
    meta_cols = {"Mean", "Means", "Stdev", "Subjects"}
    for col in all_cols[1:]:
        if str(col) in meta_cols:
            break
        subject_cols.append(col)

    df = df.head(60)

    first_clip = df[clip_col].iloc[0] if len(df) > 0 else None
    if first_clip is not None and clip_names_ref is not None:
        try:
            if float(first_clip) == 0.0:
                df[clip_col] = clip_names_ref[: len(df)]
        except (ValueError, TypeError):
            pass

    return df, clip_col, subject_cols


def generate_dataset_file(lab_id, df, clip_col, subject_cols, output_dir):
    """Generate a SUREAL-compatible dataset file for one lab."""
    lab_info = LAB_INFO[lab_id]
    content_names = get_content_names()

    lines = [
        f"# VQEG MM2 Dataset - Lab {lab_id}: {lab_info['name']}",
        f"# Environment: {lab_info['environment']}",
        f"# Country: {lab_info['country']}, Language: {lab_info['language']}",
        f"# Number of subjects: {len(subject_cols)}",
        "",
        f"dataset_name = 'MM2_Lab{lab_id}_{lab_info['name']}'",
        "ref_score = 5.0",
        "",
        "ref_videos = [",
    ]
    for content_id, content_name in content_names.items():
        lines.append(
            f"    {{'content_id': {content_id}, 'content_name': '{content_name}', 'path': '{content_name}'}},"
        )
    lines += ["]", "", "dis_videos = ["]

    asset_id = 0
    for _, row in df.iterrows():
        clip_info = parse_clip_info(row[clip_col])
        if clip_info is None:
            continue

        os_dict = {}
        for subj_col in subject_cols:
            score = row[subj_col]
            if pd.notna(score):
                os_dict[f"L{lab_id}_{subj_col}"] = float(score)
        if not os_dict:
            continue

        lines += [
            "    {",
            f"        'asset_id': {asset_id},",
            f"        'content_id': {clip_info['content_id']},",
            f"        'path': '{row[clip_col]}',",
            f"        'video_hrc': '{clip_info['video_hrc']}',",
            f"        'audio_hrc': '{clip_info['audio_hrc']}',",
            f"        'os': {os_dict},",
            "    },",
        ]
        asset_id += 1

    lines.append("]")

    output_file = output_dir / f"mm2_lab{lab_id}_dataset.py"
    output_file.write_text("\n".join(lines))
    print(f"  {output_file.name}: {len(subject_cols)} subjects, {asset_id} stimuli")


def generate_combined_dataset(excel_path, output_dir, clip_names_ref):
    """Generate a combined dataset file with all labs."""
    content_names = get_content_names()

    lines = [
        "# VQEG MM2 Combined Dataset - All Labs",
        "# Subject IDs encode lab: L{lab_id}_{subject_id}",
        "",
        "dataset_name = 'MM2_Combined_AllLabs'",
        "ref_score = 5.0",
        "",
        "lab_info = {",
    ]
    for lab_id, info in LAB_INFO.items():
        lines.append(f"    '{lab_id}': {info},")
    lines += ["}", "", "ref_videos = ["]
    for content_id, content_name in content_names.items():
        lines.append(
            f"    {{'content_id': {content_id}, 'content_name': '{content_name}', 'path': '{content_name}'}},"
        )
    lines += ["]", ""]

    all_clips_data = {}
    for lab_id in LAB_INFO.keys():
        df, clip_col, subject_cols = read_lab_data(excel_path, lab_id, clip_names_ref)
        for _, row in df.iterrows():
            clip_info = parse_clip_info(row[clip_col])
            if clip_info is None:
                continue
            clip_name = str(row[clip_col])
            if "\\" in clip_name:
                clip_name = clip_name.split("\\")[-1]
            if "/" in clip_name:
                clip_name = clip_name.split("/")[-1]

            if clip_name not in all_clips_data:
                all_clips_data[clip_name] = {
                    "content_id": clip_info["content_id"],
                    "video_hrc": clip_info["video_hrc"],
                    "audio_hrc": clip_info["audio_hrc"],
                    "os": {},
                }
            for subj_col in subject_cols:
                score = row[subj_col]
                if pd.notna(score):
                    all_clips_data[clip_name]["os"][f"L{lab_id}_{subj_col}"] = float(
                        score
                    )

    lines.append("dis_videos = [")
    for asset_id, (clip_name, data) in enumerate(sorted(all_clips_data.items())):
        lines += [
            "    {",
            f"        'asset_id': {asset_id},",
            f"        'content_id': {data['content_id']},",
            f"        'path': '{clip_name}',",
            f"        'video_hrc': '{data['video_hrc']}',",
            f"        'audio_hrc': '{data['audio_hrc']}',",
            "        'os': {",
        ]
        for subj_id, score in sorted(
            data["os"].items(), key=lambda x: (x[0].split("_")[0], x[0])
        ):
            lines.append(f"            '{subj_id}': {score},")
        lines += ["        },", "    },"]
    lines.append("]")

    lines += [
        "",
        "def get_subjects_by_lab():",
        "    '''Return dict mapping lab_id -> list of subject IDs'''",
        "    subjects = {}",
        "    for dv in dis_videos:",
        "        for subj_id in dv['os'].keys():",
        "            lab_id = subj_id.split('_')[0][1:]",
        "            if lab_id not in subjects:",
        "                subjects[lab_id] = set()",
        "            subjects[lab_id].add(subj_id)",
        "    return {k: sorted(v) for k, v in subjects.items()}",
        "",
        "def get_lab_for_subject(subj_id: str) -> str:",
        "    '''Extract lab ID from subject ID'''",
        "    return subj_id.split('_')[0][1:]",
    ]

    output_file = output_dir / "mm2_combined_dataset.py"
    output_file.write_text("\n".join(lines))
    total_subjects = sum(len(data["os"]) for data in all_clips_data.values()) // len(
        all_clips_data
    )
    print(
        f"  {output_file.name}: ~{total_subjects} subjects, {len(all_clips_data)} stimuli"
    )


def main():
    project_dir = Path(__file__).parent.parent
    excel_path = project_dir / "data" / "vqegMM6_subjective_data.xlsx"
    output_dir = project_dir / "sureal_datasets"
    output_dir.mkdir(exist_ok=True)

    print(f"Converting {excel_path.name} to SUREAL format...")

    df_ref, clip_col_ref, _ = read_lab_data(excel_path, "1")
    clip_names_ref = list(df_ref[clip_col_ref])

    print("Per-lab datasets:")
    for lab_id in LAB_INFO.keys():
        df, clip_col, subject_cols = read_lab_data(excel_path, lab_id, clip_names_ref)
        generate_dataset_file(lab_id, df, clip_col, subject_cols, output_dir)

    print("Combined dataset:")
    generate_combined_dataset(excel_path, output_dir, clip_names_ref)
    print(f"\nOutput: {output_dir}/")


if __name__ == "__main__":
    main()
