"""
translate_subtitles_opusmt.py

Translates a Turkish .srt file into Hindi using a two-stage Opus-MT
pipeline: Turkish -> English -> Hindi. Both stages use dedicated,
accurate Helsinki-NLP translation models (no general chat LLM involved).

Usage:
    python translate_subtitles_opusmt.py input.tr.srt output.hi.srt
"""

import re
import sys
from dataclasses import dataclass
from transformers import MarianMTModel, MarianTokenizer

TR_EN_MODEL = "Helsinki-NLP/opus-mt-tc-big-tr-en"
EN_HI_MODEL = "Helsinki-NLP/opus-mt-en-hi"

BATCH_SIZE = 16


@dataclass
class SubEntry:
    index: int
    start: str
    end: str
    text: str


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


class OpusTranslator:
    def __init__(self, model_name: str):
        print(f"Loading {model_name} ...")
        self.tokenizer = MarianTokenizer.from_pretrained(model_name)
        self.model = MarianMTModel.from_pretrained(model_name)

    def translate_batch(self, texts: list[str]) -> list[str]:
        non_empty_idx = [i for i, t in enumerate(texts) if t.strip()]
        to_translate = [texts[i] for i in non_empty_idx]

        results = list(texts)
        if to_translate:
            inputs = self.tokenizer(
                to_translate, return_tensors="pt", padding=True, truncation=True
            )
            translated = self.model.generate(**inputs, max_length=512)
            decoded = [
                self.tokenizer.decode(t, skip_special_tokens=True)
                for t in translated
            ]
            for idx, translated_text in zip(non_empty_idx, decoded):
                results[idx] = translated_text
        return results


def chunk(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


def translate_all(entries: list[SubEntry], tr_en: OpusTranslator, en_hi: OpusTranslator) -> list[SubEntry]:
    texts = [e.text for e in entries]
    translated_texts = list(texts)

    total_batches = (len(texts) + BATCH_SIZE - 1) // BATCH_SIZE
    batch_num = 0

    for batch_indices in chunk(range(len(texts)), BATCH_SIZE):
        batch_num += 1
        print(f"Translating batch {batch_num}/{total_batches} ...")

        batch_texts = [texts[i] for i in batch_indices]

        english_batch = tr_en.translate_batch(batch_texts)
        hindi_batch = en_hi.translate_batch(english_batch)

        for local_i, global_i in enumerate(batch_indices):
            translated_texts[global_i] = hindi_batch[local_i]

    return [
        SubEntry(index=e.index, start=e.start, end=e.end, text=t)
        for e, t in zip(entries, translated_texts)
    ]


def main():
    if len(sys.argv) != 3:
        print("Usage: python translate_subtitles_opusmt.py input.tr.srt output.hi.srt")
        sys.exit(1)

    input_path, output_path = sys.argv[1], sys.argv[2]

    print(f"Parsing {input_path} ...")
    entries = parse_srt(input_path)
    print(f"Found {len(entries)} subtitle lines.")

    tr_en = OpusTranslator(TR_EN_MODEL)
    en_hi = OpusTranslator(EN_HI_MODEL)

    translated_entries = translate_all(entries, tr_en, en_hi)

    write_srt(translated_entries, output_path)
    print(f"Done. Translated subtitles written to {output_path}")


if __name__ == "__main__":
    main()