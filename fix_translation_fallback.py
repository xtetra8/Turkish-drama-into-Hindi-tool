"""
fix_translation_fallback.py

Scans an already-translated Hindi .srt (produced by translate_subtitles_opusmt.py)
alongside the original Turkish .srt, flags lines that look likely broken
(stray Latin characters, garbled output, abnormal length ratio), and
re-translates ONLY those flagged lines using a smarter fallback path:

    Turkish (flagged line) -> Qwen 2.5 7B (Ollama) -> English
                            -> Opus-MT en-hi -> Hindi

This keeps the fast, already-validated Opus-MT pipeline for the ~85-90%
of lines it handles well, and only pays the slower LLM cost on the lines
that actually need it (typically the archaic/poetic dialogue).

Usage:
    python fix_translation_fallback.py input.tr.srt input.hi.srt output.hi.fixed.srt

Requirements:
    pip install requests
    Ollama running locally with qwen2.5:7b pulled
"""

import re
import sys
import json
import requests
from dataclasses import dataclass
from transformers import MarianMTModel, MarianTokenizer

OLLAMA_URL = "http://localhost:11434/api/generate"
FALLBACK_MODEL = "qwen2.5:7b"
EN_HI_MODEL = "Helsinki-NLP/opus-mt-en-hi"


@dataclass
class SubEntry:
    index: int
    start: str
    end: str
    text: str


# ---------- SRT Parsing ----------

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


def write_srt(entries: list[SubEntry], path: str):
    with open(path, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(f"{e.index}\n{e.start} --> {e.end}\n{e.text}\n\n")


# ---------- Flagging heuristics ----------

LATIN_RE = re.compile(r"[a-zA-Z]{2,}")  # stray English words/fragments
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def is_suspicious(tr_text: str, hi_text: str) -> tuple[bool, str]:
    if not hi_text.strip():
        return True, "empty output"

    # Stray Latin characters mixed into Hindi (e.g. "प्रide")
    if LATIN_RE.search(hi_text):
        return True, "contains stray Latin characters"

    # No Devanagari at all despite non-empty Turkish input
    if tr_text.strip() and not DEVANAGARI_RE.search(hi_text):
        return True, "no Devanagari script found"

    # Abnormal length ratio (Hindi drastically shorter/longer than Turkish)
    tr_len = len(tr_text.strip())
    hi_len = len(hi_text.strip())
    if tr_len > 5:
        ratio = hi_len / tr_len
        if ratio < 0.3 or ratio > 3.0:
            return True, f"abnormal length ratio ({ratio:.2f})"

    return False, ""


# ---------- Fallback translation ----------

def qwen_translate_to_english(turkish_text: str) -> str:
    prompt = (
        "Translate this Turkish sentence to English. The Turkish may be "
        "archaic, poetic, or Ottoman-period-flavored (from a historical "
        "TV drama), so infer meaning carefully rather than translating "
        "word-for-word. Output ONLY the English translation, nothing else.\n\n"
        f"Turkish: {turkish_text}"
    )
    resp = requests.post(
        OLLAMA_URL,
        json={
            "model": FALLBACK_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.3},
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["response"].strip()


class OpusTranslator:
    def __init__(self, model_name: str):
        print(f"Loading {model_name} ...")
        self.tokenizer = MarianTokenizer.from_pretrained(model_name)
        self.model = MarianMTModel.from_pretrained(model_name)

    def translate(self, text: str) -> str:
        inputs = self.tokenizer([text], return_tensors="pt", padding=True, truncation=True)
        translated = self.model.generate(**inputs, max_length=512)
        return self.tokenizer.decode(translated[0], skip_special_tokens=True)


# ---------- Main ----------

def main():
    if len(sys.argv) != 4:
        print("Usage: python fix_translation_fallback.py input.tr.srt input.hi.srt output.hi.fixed.srt")
        sys.exit(1)

    tr_path, hi_path, output_path = sys.argv[1], sys.argv[2], sys.argv[3]

    print(f"Parsing {tr_path} ...")
    tr_entries = parse_srt(tr_path)
    print(f"Parsing {hi_path} ...")
    hi_entries = parse_srt(hi_path)

    if len(tr_entries) != len(hi_entries):
        print(f"WARNING: line count mismatch (tr={len(tr_entries)}, hi={len(hi_entries)}). "
              f"Proceeding with the shorter length.")

    n = min(len(tr_entries), len(hi_entries))

    # Step 1: flag suspicious lines
    flagged = []
    for i in range(n):
        suspicious, reason = is_suspicious(tr_entries[i].text, hi_entries[i].text)
        if suspicious:
            flagged.append((i, reason))

    print(f"\nFlagged {len(flagged)} / {n} lines for fallback re-translation "
          f"({len(flagged) / n * 100:.1f}%).\n")

    if not flagged:
        print("No lines flagged - nothing to fix. Copying input as output.")
        write_srt(hi_entries[:n], output_path)
        return

    # Step 2: load Opus en-hi model once for the fallback path
    en_hi = OpusTranslator(EN_HI_MODEL)

    # Step 3: re-translate flagged lines
    fixed_entries = list(hi_entries[:n])
    for count, (i, reason) in enumerate(flagged, 1):
        tr_text = tr_entries[i].text
        print(f"[{count}/{len(flagged)}] Line {tr_entries[i].index} ({reason})")
        print(f"    TR: {tr_text}")

        try:
            english = qwen_translate_to_english(tr_text)
            hindi = en_hi.translate(english)
            print(f"    EN: {english}")
            print(f"    HI: {hindi}")
            fixed_entries[i] = SubEntry(
                index=hi_entries[i].index,
                start=hi_entries[i].start,
                end=hi_entries[i].end,
                text=hindi,
            )
        except Exception as e:
            print(f"    FAILED ({e}), keeping original translation")

    write_srt(fixed_entries, output_path)
    print(f"\nDone. Fixed subtitles written to {output_path}")


if __name__ == "__main__":
    main()