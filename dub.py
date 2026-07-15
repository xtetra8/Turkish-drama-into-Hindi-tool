"""
dub.py
"""

import os
import sys
import subprocess
import requests


def check_ollama_running():
    try:
        requests.get("http://localhost:11434", timeout=3)
        return True
    except requests.exceptions.ConnectionError:
        return False


def run_step(description: str, command: list[str]):
    print(f"\n{'=' * 60}")
    print(f"STEP: {description}")
    print(f"{'=' * 60}")
    result = subprocess.run(command)
    if result.returncode != 0:
        print(f"\nERROR: step failed - '{description}'")
        print(f"Command: {' '.join(command)}")
        sys.exit(1)


def main():
    if len(sys.argv) != 3:
        print("Usage: python dub.py <youtube_url> <episode_name>")
        sys.exit(1)

    youtube_url = sys.argv[1]
    episode_name = sys.argv[2]

    if not check_ollama_running():
        print("ERROR: Ollama does not appear to be running (checked localhost:11434).")
        print("Start it first - either open the Ollama app, or run 'ollama serve' in a separate terminal.")
        print("This is required for the translation fallback step (fix_translation_fallback.py).")
        sys.exit(1)

    work_dir = episode_name
    os.makedirs(work_dir, exist_ok=True)

    video_path = os.path.join(work_dir, f"{episode_name}.mp4")
    tr_srt = os.path.join(work_dir, f"{episode_name}.tr.srt")
    hi_srt = os.path.join(work_dir, f"{episode_name}.hi.srt")
    hi_fixed_srt = os.path.join(work_dir, f"{episode_name}.hi.fixed.srt")
    hi_final_srt = os.path.join(work_dir, f"{episode_name}.hi.final.srt")
    scenes_json = os.path.join(work_dir, "scenes.json")
    scene_audio_dir = os.path.join(work_dir, "scene_audio")
    output_video = os.path.join(work_dir, f"{episode_name}_dubbed.mp4")

    run_step(
        "Downloading original video",
        [
            sys.executable, "-m", "yt_dlp",
            "-f", "best[ext=mp4]",
            "-o", video_path,
            youtube_url,
        ],
    )

    run_step(
        "Downloading Turkish subtitles",
        [
            sys.executable, "-m", "yt_dlp",
            "--write-subs", "--sub-langs", "tr", "--sub-format", "srt",
            "--skip-download",
            "-o", os.path.join(work_dir, episode_name),
            youtube_url,
        ],
    )

    run_step(
        "Translating subtitles (Opus-MT with name protection)",
        [sys.executable, "translate_subtitles_v2.py", tr_srt, hi_srt],
    )

    run_step(
        "Fixing flagged lines via Qwen 7B fallback",
        [sys.executable, "fix_translation_fallback.py", tr_srt, hi_srt, hi_fixed_srt],
    )

    run_step(
        "Applying name glossary cleanup",
        [sys.executable, "apply_name_glossary.py", hi_fixed_srt, hi_final_srt],
    )

    run_step(
        "Grouping subtitles into scenes",
        [sys.executable, "build_scenes.py", hi_final_srt, scenes_json],
    )

    run_step(
        "Generating scene audio (this is the long step - hours)",
        [sys.executable, "generate_scene_audio.py", scenes_json, scene_audio_dir],
    )

    run_step(
        "Syncing audio and muxing final video",
        [sys.executable, "sync_and_mux.py", scenes_json, scene_audio_dir, video_path, output_video],
    )

    print(f"\n{'=' * 60}")
    print(f"PIPELINE COMPLETE")
    print(f"{'=' * 60}")
    print(f"Final dubbed video: {output_video}")


if __name__ == "__main__":
    main()