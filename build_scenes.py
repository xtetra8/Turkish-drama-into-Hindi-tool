"""
build_scenes.py

Groups translated subtitle lines into natural spoken "scenes" based on
timing gaps between consecutive lines. Small gaps (continuous speech)
get merged into one scene; larger gaps (natural pauses/cuts) start a
new scene. This avoids generating one tiny, choppy TTS call per short
subtitle line and instead produces fewer, more natural-sounding audio
segments with better flow and emotion.

Usage:
    python build_scenes.py input.hi.final.srt scenes.json

Output is a JSON file describing each scene: its start/end time, the
combined text, and the list of original subtitle indices it covers.
This JSON is what the next stage (batch XTTS generation) will consume.
"""

import re
import sys
import json
from dataclasses import dataclass, asdict

# Max gap (in seconds) between two lines for them to be merged into
# the same scene. Tune this if scenes feel too choppy or too long.
MAX_GAP_SECONDS = 1.2

# Max total scene duration (seconds) - safety cap so one scene doesn't
# grow unreasonably long even if gaps stay small throughout (XTTS
# quality/speed degrades on very long single generations).
MAX_SCENE_DURATION = 15.0


@dataclass
class SubEntry:
    index: int
    start: str
    end: str
    text: str


@dataclass
class Scene:
    scene_id: int
    start: str
    end: str
    start_seconds: float
    end_seconds: float
    text: str
    subtitle_indices: list[int]


def parse_srt(path: str) -> list[SubEntry]:
    with open(path, "r", encoding="utf-8-sig") as f:
        content = f.read()

    blocks = re.split(r"\n\s*\n", content.strip())
    entries = []
    for block in blocks:
        lines = block.strip().splitlines()
        if len(lines) < 3:
            continue
        try:
            index = int(lines[0].strip())
        except ValueError:
            continue
        timing = lines[1].strip()
        start, end = [t.strip() for t in timing.split("-->")]
        text = " ".join(lines[2:]).strip()
        entries.append(SubEntry(index=index, start=start, end=end, text=text))
    return entries


def srt_time_to_seconds(t: str) -> float:
    # Format: HH:MM:SS,mmm
    h, m, rest = t.split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def seconds_to_srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_scenes(entries: list[SubEntry]) -> list[Scene]:
    scenes = []
    current_texts = []
    current_indices = []
    current_start = None
    current_end = None

    def flush_scene():
        nonlocal current_texts, current_indices, current_start, current_end
        if current_texts:
            scenes.append(Scene(
                scene_id=len(scenes) + 1,
                start=seconds_to_srt_time(current_start),
                end=seconds_to_srt_time(current_end),
                start_seconds=round(current_start, 3),
                end_seconds=round(current_end, 3),
                text=" ".join(current_texts).strip(),
                subtitle_indices=list(current_indices),
            ))
        current_texts = []
        current_indices = []
        current_start = None
        current_end = None

    prev_end_seconds = None

    for e in entries:
        if not e.text.strip():
            continue  # skip empty lines entirely

        start_s = srt_time_to_seconds(e.start)
        end_s = srt_time_to_seconds(e.end)

        if current_start is None:
            # starting a brand new scene
            current_start = start_s
            current_end = end_s
            current_texts = [e.text]
            current_indices = [e.index]
        else:
            gap = start_s - prev_end_seconds
            scene_duration_if_merged = end_s - current_start

            if gap <= MAX_GAP_SECONDS and scene_duration_if_merged <= MAX_SCENE_DURATION:
                # merge into current scene
                current_texts.append(e.text)
                current_indices.append(e.index)
                current_end = end_s
            else:
                # gap too large or scene would get too long - start new scene
                flush_scene()
                current_start = start_s
                current_end = end_s
                current_texts = [e.text]
                current_indices = [e.index]

        prev_end_seconds = end_s

    flush_scene()
    return scenes


def main():
    if len(sys.argv) != 3:
        print("Usage: python build_scenes.py input.hi.final.srt scenes.json")
        sys.exit(1)

    input_path, output_path = sys.argv[1], sys.argv[2]

    print(f"Parsing {input_path} ...")
    entries = parse_srt(input_path)
    print(f"Found {len(entries)} subtitle lines.")

    scenes = build_scenes(entries)
    print(f"Grouped into {len(scenes)} scenes "
          f"(avg {len(entries) / len(scenes):.1f} lines/scene).")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump([asdict(s) for s in scenes], f, ensure_ascii=False, indent=2)

    print(f"Scenes written to {output_path}")

    # Print a few sample scenes so you can eyeball the grouping quality
    print("\n--- Sample scenes ---")
    for s in scenes[:5]:
        duration = s.end_seconds - s.start_seconds
        print(f"Scene {s.scene_id} [{s.start} - {s.end}, {duration:.1f}s, "
              f"{len(s.subtitle_indices)} lines]: {s.text}")


if __name__ == "__main__":
    main()