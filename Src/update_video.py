import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
def load_chapters(json_path: Path) -> dict:
"""Load mahagatha_100_chapters.json data."""
if not json_path.exists():
raise FileNotFoundError(f"JSON file not found: {json_path}")
with json_path.open("r", encoding="utf-8") as f:
return json.load(f)
def save_chapters(json_path: Path, data: dict) -> None:
"""Save updated chapters data back to JSON."""
with json_path.open("w", encoding="utf-8") as f:
json.dump(data, f, ensure_ascii=False, indent=2)
f.write("\n")
def find_chapter(data: dict, chapter_num: int) -> dict | None:
"""Find a chapter dictionary by chapter number."""
for item in data.get("chapters", []):
if item.get("chapter") == chapter_num:
return item
return None
def get_next_pending_chapter(data: dict, part: str = "part1") -> dict | None:
"""Return the first chapter whose specified part is still PENDING."""
for item in data.get("chapters", []):
part_data = item.get(part, {})
if str(part_data.get("status", "PENDING")).upper() == "PENDING":
return item
return None
def process_video_with_ffmpeg(
input_video: Path,
output_video: Path,
audio_path: Path | None = None,
) -> None:
"""Resize/encode video to 9:16 vertical reel format (1080x1920) using FFmpeg."""
if not input_video.exists():
raise FileNotFoundError(f"Input video not found: {input_video}")
def update_chapter_status(
json_path: Path,
chapter_num: int,
part: str,
status: str,
reel_url: str | None = None,
error_log: str | None = None,
) -> dict:
"""Update chapter status, reel URL, timestamp, and error log in JSON."""
data = load_chapters(json_path)
chapter = find_chapter(data, chapter_num)
if not chapter:
raise ValueError(f"Chapter {chapter_num} not found in {json_path}")
def git_commit_and_push(file_paths: list[Path], commit_message: str) -> None:
"""Stage, commit, and push updated files to the current Git branch."""
str_paths = [str(p) for p in file_paths]
subprocess.run(["git", "add", *str_paths], check=True)
def parse_args() -> argparse.Namespace:
parser = argparse.ArgumentParser(
description="Process Mahagatha video reel and update chapter metadata in repo."
)
parser.add_argument(
"--data",
type=Path,
default=Path(os.getenv("CHAPTERS_JSON", "mahagatha_100_chapters.json")),
help="Path to mahagatha_100_chapters.json",
)
parser.add_argument(
"--chapter",
type=int,
default=None,
help="Chapter number to update (defaults to next PENDING chapter)",
)
parser.add_argument(
"--part",
choices=["part1", "part2"],
default="part1",
help="Chapter part to process/update",
)
parser.add_argument("--input-video", type=Path, default=None, help="Source video path")
parser.add_argument("--output-video", type=Path, default=None, help="Processed output video path")
parser.add_argument("--audio", type=Path, default=None, help="Optional audio track path")
parser.add_argument("--status", default="PROCESSED", help="New status value (e.g., PROCESSED, PUBLISHED, FAILED)")
parser.add_argument("--reel-url", default=None, help="Published Reel URL")
parser.add_argument("--push", action="store_true", help="Commit and push JSON changes to Git")
return parser.parse_args()
def main() -> int:
args = parse_args()
try:
data = load_chapters(args.data)
chapter = (
find_chapter(data, args.chapter)
if args.chapter is not None
else get_next_pending_chapter(data, args.part)
)
if not chapter:
print(f"No matching chapter found for part={args.part}.")
return 1
if name == "main":
raise SystemExit(main())
