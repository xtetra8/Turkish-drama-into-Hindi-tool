"""
test_xtts_hindi.py

Quick sanity check: generates a short Hindi test line using XTTS v2
and reports how long it took, so we know real-world CPU speed on your
Ryzen 5 5625U before building the full pipeline on top of it.

Usage:
    python test_xtts_hindi.py
"""

import time
from TTS.api import TTS

def main():
    print("Loading XTTS v2 (this can take 20-40 seconds on CPU)...")
    t0 = time.time()
    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False)
    print(f"Model loaded in {time.time() - t0:.1f}s")

    test_text = "अब्बा जान, आप बिल्कुल ठीक कह रहे हैं। हमें आगे बढ़ना होगा।"

    print("Generating test audio using your cloned voice...")

    t0 = time.time()
    tts.tts_to_file(
        text=test_text,
        speaker_wav="reference_voice.wav",
        language="hi",
        file_path="test_output.wav",
    )
    elapsed = time.time() - t0
    print(f"Generated in {elapsed:.1f}s for {len(test_text)} characters")
    print(f"Roughly {elapsed / len(test_text):.2f}s per character on your CPU")
    print("Output saved to test_output.wav - listen and check quality.")

if __name__ == "__main__":
    main()