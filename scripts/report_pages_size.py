#!/usr/bin/env python3
"""Report deployment size without enforcing limits or changing staged files."""
import argparse
from collections import defaultdict
import html
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from index_site_media import (
    CONVERTED_VIDEO_EXTENSIONS, GALLERY, GALLERY_CONVERTED_IMAGES, GALLERY_NATIVE_IMAGES,
    GALLERY_PREVIEWS, PAPERS, PAPER_PREVIEWS, VIDEO_EXTENSIONS,
)

GROWTH_LIMIT = 10_000_000
PHOTO_LIMIT = 2_000_000
DEMO_LIMIT = 25_000_000
VIDEOS = VIDEO_EXTENSIONS | CONVERTED_VIDEO_EXTENSIONS


def category(path):
    parent = Path(path)
    if parent.is_relative_to(GALLERY):
        return "Gallery videos" if parent.suffix.lower() in VIDEOS else "Gallery photos"
    if parent.is_relative_to(PAPERS):
        return "Publication videos" if parent.suffix.lower() in VIDEOS else "Other publication media"
    if parent.is_relative_to(PAPER_PREVIEWS) or parent.is_relative_to(GALLERY_PREVIEWS):
        return "Generated media previews"
    if path.startswith("assets/js/"):
        return "Browser scripts"
    if path.startswith("assets/css/"):
        return "Styles"
    if path.startswith("data/"):
        return "Public data"
    if parent.suffix.lower() in {".html", ".xml", ".txt"}:
        return "Pages and discovery"
    return "Other assets"


def snapshot(site):
    # upload-pages-artifact excludes hidden entries and counts each served path.
    sizes = {p.relative_to(site).as_posix(): p.stat().st_size for p in site.rglob("*")
             if p.is_file() and not any(part.startswith(".") for part in p.relative_to(site).parts)}
    manifest = json.loads((site / "data/media-migration.json").read_text(encoding="utf-8"))
    aliases = {p: sizes[p] for p in manifest.get("legacy_paths", {}) if p in sizes}
    totals = defaultdict(int)
    large = {}
    for path, size in sizes.items():
        group = "Legacy media aliases" if path in aliases else category(path)
        totals[group] += size
        suffix = Path(path).suffix.lower()
        if (group == "Gallery photos" and suffix in GALLERY_NATIVE_IMAGES | GALLERY_CONVERTED_IMAGES
                and size > PHOTO_LIMIT) or (group == "Publication videos" and size > DEMO_LIMIT):
            large[path] = size
    return {
        "total": sum(sizes.values()),
        "categories": dict(sorted(totals.items())),
        "aliases": aliases,
        "large": large,
        "largest": sorted(sizes.items(), key=lambda row: (-row[1], row[0]))[:30],
    }


def github(*args):
    try:
        return subprocess.check_output(["gh", *args], text=True, timeout=45)
    except (OSError, subprocess.SubprocessError):
        return ""


def artifact_size(artifact_id):
    if artifact_id:
        result = github("api", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{artifact_id}",
                        "--jq", ".size_in_bytes")
        if result.strip().isdigit():
            return int(result)


def previous_deployment(seed):
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return seed["run"], seed
    result = github("run", "list", "--repo", repo, "--workflow", "deploy.yml",
                    "--branch", "main", "--status", "success", "--limit", "1", "--json", "databaseId")
    runs = json.loads(result or "[]")
    if not runs:
        return None, None
    run = runs[0]["databaseId"]
    if run == seed["run"]:
        return run, seed
    with TemporaryDirectory() as directory:
        github("run", "download", str(run), "--repo", repo, "--name", "pages-size", "--dir", directory)
        report = Path(directory) / "pages-size.json"
        return run, json.loads(report.read_text(encoding="utf-8")) if report.is_file() else None


def report(current, previous, baseline_run):
    def comparison(key):
        value = current[key]
        if value is None:
            return "unavailable"
        suffix = ""
        if previous is not None and previous.get(key) is not None:
            suffix = f" ({value - previous[key]:+,} bytes)"
        return f"{value:,} bytes{suffix}"

    lines = [
        "## Pages deployment size",
        "",
        f"- Staged file payload: {comparison('total')}",
        f"- Uploaded Pages artifact: {comparison('compressed')}",
        f"- Served legacy aliases: {len(current['aliases']):,} ({sum(current['aliases'].values()):,} bytes)",
    ]
    if baseline_run:
        lines.append(f"- Last successful main run: {baseline_run}")
    if previous is None:
        lines.append("- Baseline snapshot unavailable. Changes and review thresholds could not be compared.")
    else:
        new_aliases = sorted(current["aliases"].keys() - previous["aliases"].keys())
        lines.append(f"- New legacy aliases: {len(new_aliases)} "
                     f"({sum(current['aliases'][path] for path in new_aliases):,} bytes)")
        if current["total"] - previous["total"] > GROWTH_LIMIT:
            lines.append("- **Review:** staged size increased by more than 10 MB.")
        for path in new_aliases:
            lines.append(f"- **Review:** new legacy alias <code>{html.escape(path)}</code>.")
        for path, size in sorted(current["large"].items()):
            if size > previous["large"].get(path, 0):
                lines.append(f"- **Review:** large new or enlarged asset "
                             f"<code>{html.escape(path)}</code> ({size:,} bytes).")
    lines.extend(["", "| Category | Bytes |", "|---|---:|"])
    lines.extend(f"| {group} | {size:,} |" for group, size in current["categories"].items())
    lines.extend(["", "### 30 largest deployed files", "", "| File | Bytes |", "|---|---:|"])
    lines.extend(f"| <code>{html.escape(path).replace('|', '&#124;')}</code> | {size:,} |"
                 for path, size in current["largest"])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--artifact-id")
    args = parser.parse_args()
    current = snapshot(args.site)
    current["compressed"] = artifact_size(args.artifact_id)
    # Save the current measurement even if the prior run's snapshot is unavailable.
    args.output.write_text(json.dumps(current, indent=2) + "\n", encoding="utf-8")
    seed = json.loads(Path(__file__).with_name("pages-size-baseline.json").read_text(encoding="utf-8"))
    run, previous = previous_deployment(seed)
    print(report(current, previous, run), end="")


if __name__ == "__main__":
    main()
