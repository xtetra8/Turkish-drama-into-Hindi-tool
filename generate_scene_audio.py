"""
generate_scene_audio.py

Generates Hindi speech audio for every scene in scenes.json using XTTS v2
and your cloned reference voice. Uses multiple parallel worker processes
(each loading its own model instance) to make better use of your CPU's
cores, while staying within a safe worker count for 16GB RAM.

Includes resume support: if the script is interrupted (or you want to
re-run it later), it skips scenes that already have a generated audio
file, so you don't lose progress or waste time regenerating everything.

Usage:
    python generate_scene_audio.py scenes.json output_audio_folder

Example:
    python generate_scene_audio.py scenes.json scene_audio
"""

import os
import sys
import json
import time
from multiprocessing import Pool, current_process

REFERENCE_VOICE = "reference_voice.wav"
LANGUAGE = "hi"
NUM_WORKERS = 1  # keep at 2-3 to respect 16GB RAM - each worker loads its own XTTS instance

# This holds the loaded TTS model - one per worker process, loaded once
# via the pool initializer rather than reloading per scene (which would
# be extremely slow).
_tts_model = None


def init_worker():
    """Runs once per worker process when the pool starts - loads XTTS v2 into memory."""
    global _tts_model
    from TTS.api import TTS
    worker_name = current_process().name
    print(f"[{worker_name}] Loading XTTS v2 ...")
    _tts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False)
    print(f"[{worker_name}] Model loaded, ready.")


def generate_one_scene(args):
    """Generates audio for a single scene. Runs inside a worker process."""
    scene, output_folder = args
    scene_id = scene["scene_id"]
    text = scene["text"]
    out_path = os.path.join(output_folder, f"scene_{scene_id:05d}.wav")

    # Resume support: skip if already generated
    if os.path.exists(out_path):
        return (scene_id, "skipped (already exists)", None)

    if not text.strip():
        return (scene_id, "skipped (empty text)", None)

    worker_name = current_process().name
    t0 = time.time()
    try:
        _tts_model.tts_to_file(
            text=text,
            speaker_wav=REFERENCE_VOICE,
            language=LANGUAGE,
            file_path=out_path,
        )
        elapsed = time.time() - t0
        return (scene_id, f"done in {elapsed:.1f}s [{worker_name}]", None)
    except Exception as e:
        return (scene_id, "FAILED", str(e))


def main():
    if len(sys.argv) != 3:
        print("Usage: python generate_scene_audio.py scenes.json output_audio_folder")
        sys.exit(1)

    scenes_path, output_folder = sys.argv[1], sys.argv[2]

    if not os.path.exists(REFERENCE_VOICE):
        print(f"ERROR: reference voice file '{REFERENCE_VOICE}' not found in current folder.")
        sys.exit(1)

    os.makedirs(output_folder, exist_ok=True)

    with open(scenes_path, "r", encoding="utf-8") as f:
        scenes = json.load(f)

    print(f"Loaded {len(scenes)} scenes from {scenes_path}")
    print(f"Output folder: {output_folder}")
    print(f"Using {NUM_WORKERS} parallel workers.\n")

    tasks = [(scene, output_folder) for scene in scenes]

    start_time = time.time()
    completed = 0
    failed = 0
    skipped = 0

    with Pool(processes=NUM_WORKERS, initializer=init_worker) as pool:
        for scene_id, status, error in pool.imap_unordered(generate_one_scene, tasks):
            if "skipped" in status:
                skipped += 1
            elif status == "FAILED":
                failed += 1
                print(f"Scene {scene_id}: FAILED - {error}")
            else:
                completed += 1

            done_so_far = completed + failed + skipped
            if done_so_far % 20 == 0 or done_so_far == len(scenes):
                elapsed = time.time() - start_time
                print(f"Progress: {done_so_far}/{len(scenes)} "
                      f"(done={completed}, skipped={skipped}, failed={failed}) "
                      f"- {elapsed / 60:.1f} min elapsed")

    total_elapsed = time.time() - start_time
    print(f"\n--- Finished ---")
    print(f"Generated: {completed}")
    print(f"Skipped (already existed): {skipped}")
    print(f"Failed: {failed}")
    print(f"Total time: {total_elapsed / 60:.1f} minutes")

    if failed > 0:
        print(f"\n{failed} scenes failed - re-run this same command to retry just those "
              f"(already-generated ones will be skipped automatically).")


if __name__ == "__main__":
    main()