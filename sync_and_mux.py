"""
sync_and_mux.py
"""

import os
import sys
import json
import subprocess
from pydub import AudioSegment


def get_video_duration_seconds(video_path: str) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", video_path,
        ],
        capture_output=True, text=True,
    )
    return float(result.stdout.strip())


def build_atempo_filter_chain(tempo: float) -> str:
    filters = []
    remaining = tempo
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    filters.append(f"atempo={remaining:.4f}")
    return ",".join(filters)


def time_stretch_audio(input_path: str, output_path: str, target_duration: float):
    audio = AudioSegment.from_wav(input_path)
    current_duration = len(audio) / 1000.0

    if current_duration <= 0:
        return False

    tempo = current_duration / target_duration
    tempo = max(0.5, min(tempo, 2.5))

    filter_chain = build_atempo_filter_chain(tempo)

    result = subprocess.run(
        [
            "ffmpeg", "-y", "-i", input_path,
            "-filter:a", filter_chain,
            output_path,
        ],
        capture_output=True, text=True,
    )
    return result.returncode == 0


def main():
    if len(sys.argv) != 5:
        print("Usage: python sync_and_mux.py scenes.json scene_audio_folder original_video.mp4 output_video.mp4")
        sys.exit(1)

    scenes_path, scene_audio_dir, video_path, output_path = sys.argv[1:5]

    print(f"Reading scenes from {scenes_path} ...")
    with open(scenes_path, "r", encoding="utf-8") as f:
        scenes = json.load(f)

    print(f"Getting video duration ...")
    video_duration = get_video_duration_seconds(video_path)
    print(f"Video duration: {video_duration:.1f}s")

    print(f"Building silent base audio track ...")
    base_track = AudioSegment.silent(duration=int(video_duration * 1000), frame_rate=24000)

    stretched_dir = os.path.join(scene_audio_dir, "_stretched")
    os.makedirs(stretched_dir, exist_ok=True)

    missing = 0
    placed = 0

    for i, scene in enumerate(scenes, 1):
        scene_id = scene["scene_id"]
        start_s = scene["start_seconds"]
        end_s = scene["end_seconds"]
        target_duration = end_s - start_s

        scene_audio_path = os.path.join(scene_audio_dir, f"scene_{scene_id:05d}.wav")
        if not os.path.exists(scene_audio_path):
            missing += 1
            continue

        stretched_path = os.path.join(stretched_dir, f"scene_{scene_id:05d}_stretched.wav")
        ok = time_stretch_audio(scene_audio_path, stretched_path, target_duration)
        if not ok:
            print(f"  Scene {scene_id}: stretch failed, using original timing")
            stretched_path = scene_audio_path

        clip = AudioSegment.from_wav(stretched_path)
        clip = clip.set_frame_rate(24000).set_channels(1)

        position_ms = int(start_s * 1000)
        base_track = base_track.overlay(clip, position=position_ms)
        placed += 1

        if i % 100 == 0 or i == len(scenes):
            print(f"Placed {i}/{len(scenes)} scenes ...")

    print(f"\nPlaced: {placed}, Missing (silence left instead): {missing}")

    final_audio_path = "final_dubbed_audio.wav"
    print(f"Exporting combined audio track to {final_audio_path} ...")
    base_track.export(final_audio_path, format="wav")

    print(f"Muxing with original video -> {output_path} ...")
    result = subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", final_audio_path,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "copy",
            "-shortest",
            output_path,
        ],
        capture_output=True, text=True,
    )

    if result.returncode != 0:
        print("FFmpeg mux failed:")
        print(result.stderr)
        sys.exit(1)

    print(f"\nDone! Final dubbed video: {output_path}")


if __name__ == "__main__":
    main()