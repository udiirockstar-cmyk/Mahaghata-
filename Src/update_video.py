import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def load_chapters(json_path: Path) -> dict:
    if not json_path.exists():
        raise FileNotFoundError(f"JSON file not found: {json_path}")
    with json_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_chapters(json_path: Path, data: dict) -> None:
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def find_chapter(data: dict, chapter_num: int) -> dict | None:
    for item in data.get("chapters", []):
        if item.get("chapter") == chapter_num:
            return item
    return None


def get_next_pending_chapter(data: dict, part: str = "part1") -> dict | None:
    for item in data.get("chapters", []):
        part_data = item.get(part, {})
        if isinstance(part_data, dict) and str(part_data.get("status", "PENDING")).upper() == "PENDING":
            return item
    return None


def process_video_with_ffmpeg(
    input_video: Path,
    output_video: Path,
    audio_path: Path | None = None,
) -> None:
    if not input_video.exists():
        raise FileNotFoundError(f"Input video not found: {input_video}")
    output_video.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-i", str(input_video)]
    if audio_path and audio_path.exists():
        cmd.extend(["-i", str(audio_path), "-map", "0:v:0", "-map", "1:a:0", "-shortest"])
    cmd.extend([
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(output_video),
    ])
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{result.stderr}")


def update_chapter_status(
    json_path: Path,
    chapter_num: int,
    part: str,
    status: str,
    reel_url: str | None = None,
    error_log: str | None = None,
) -> dict:
    data = load_chapters(json_path)
    chapter = find_chapter(data, chapter_num)
    if not chapter:
        raise ValueError(f"Chapter {chapter_num} not found in {json_path}")

    normalized_status = status.upper()
    if part in ("part1", "part2") and isinstance(chapter.get(part), dict):
        chapter[part]["status"] = normalized_status

    if reel_url is not None:
        chapter["reel_urls"] = reel_url

    if normalized_status in ("PUBLISHED", "DONE", "COMPLETED"):
        chapter["last_published_at"] = datetime.now(timezone.utc).isoformat()
        chapter["error_log"] = "NONE"
    elif error_log is not None:
        chapter["error_log"] = error_log

    save_chapters(json_path, data)
    return chapter


def git_commit_and_push(file_paths: list[Path], commit_message: str) -> None:
    str_paths = [str(p) for p in file_paths]
    subprocess.run(["git", "add", *str_paths], check=True)
    status_check = subprocess.run(
        ["git", "diff", "--cached", "--quiet"],
        capture_output=True,
    )
    if status_check.returncode == 0:
        print("No staged changes to commit.")
        return
    subprocess.run(["git", "commit", "-m", commit_message], check=True)
    subprocess.run(["git", "push"], check=True)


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
    parser.add_argument(
        "--input-video",
        type=Path,
        default=None,
        help="Source video path",
    )
    parser.add_argument(
        "--output-video",
        type=Path,
        default=None,
        help="Processed output video path",
    )
    parser.add_argument(
        "--audio",
        type=Path,
        default=None,
        help="Optional audio track path",
    )
    parser.add_argument(
        "--status",
        default="PROCESSED",
        help="New status value (e.g., PROCESSED, PUBLISHED, FAILED)",
    )
    parser.add_argument(
        "--reel-url",
        type=str,
        default=None,
        help="Optional published reel URL",
    )
    parser.add_argument(
        "--error-log",
        type=str,
        default=None,
        help="Optional error log message",
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Commit and push updated metadata JSON via git",
    )
    parser.add_argument(
        "--commit-message",
        type=str,
        default=None,
        help="Custom git commit message",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    data = load_chapters(args.data)

    chapter = (
        find_chapter(data, args.chapter)
        if args.chapter is not None
        else get_next_pending_chapter(data, args.part)
    )
    if not chapter:
        print("No matching or pending chapter found.", file=sys.stderr)
        return 1

    chapter_num = int(chapter["chapter"])

    if args.input_video is not None:
        output_video = args.output_video or Path(
            f"output/chapter_{chapter_num}_{args.part}.mp4"
        )
        try:
            process_video_with_ffmpeg(args.input_video, output_video, args.audio)
        except Exception as exc:
            update_chapter_status(
                json_path=args.data,
                chapter_num=chapter_num,
                part=args.part,
                status="FAILED",
                error_log=str(exc),
            )
            if args.commit:
                msg = args.commit_message or f"Mark chapter {chapter_num} {args.part} failed"
                git_commit_and_push([args.data], msg)
            print(str(exc), file=sys.stderr)
            return 1

    updated = update_chapter_status(
        json_path=args.data,
        chapter_num=chapter_num,
        part=args.part,
        status=args.status,
        reel_url=args.reel_url,
        error_log=args.error_log,
    )

    if args.commit:
        msg = (
            args.commit_message
            or f"Update chapter {chapter_num} {args.part} status to {args.status.upper()}"
        )
        git_commit_and_push([args.data], msg)

    print(json.dumps(updated, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
