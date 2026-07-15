"""
translate_subtitles_v2.py
"""

import re
import sys
from dataclasses import dataclass
from transformers import MarianMTModel, MarianTokenizer

TR_EN_MODEL = "Helsinki-NLP/opus-mt-tc-big-tr-en"
EN_HI_MODEL = "Helsinki-NLP/opus-mt-en-hi"
BATCH_SIZE = 16

NAME_REGISTRY = {
    "Bursa": "बर्सा",
    "Osman": "उस्मान",
    "Orhan": "ओरहान",
    "Alaeddin": "अलाएद्दीन",
    "Alettin": "अलाएद्दीन",
    "İznik": "इज़निक",
    "Iznik": "इज़निक",
    "Ertuğrul": "एर्तुगरुल",
    "Ertugrul": "एर्तुगरुल",
    "Yarhisar": "यारहिसार",
    "Temurtaş": "तेमुरताश",
    "Temurtas": "तेमुरताश",
    "Akçaora": "अक्चाओरा",
    "Akçora": "अक्चाओरा",
    "Yiğit": "यिगित",
    "Yigit": "यिगित",
    "Kayı": "कायी",
    "Kayi": "कायी",
    "Cerkutay": "चेरकुताय",
    "Abdurrahman": "अब्दुर्रहमान",
    "Turalı": "तुरालि",
    "Turali": "तुरालि",
    "Nilüfer": "निलुफ़र",
    "Nilufer": "निलुफ़र",
    "Şahinşah": "शाहिनशाह",
    "Sahinsah": "शाहिनशाह",
    "Edebalı": "एदेबाली",
    "Edebali": "एदेबाली",
    "Süleyman": "सुलेमान",
    "Suleyman": "सुलेमान",
    "Balaban": "बालाबान",
    "Dumrul": "दुमरुल",
    "Turahan": "तुराहान",
    "Halime": "हलीमे",
    "Fatma": "फ़ातमा",
    "Didar": "दीदार",
    "Flavius": "फ़्लाविउस",
    "Leon": "लियोन",
}

PLACEHOLDER_WORDS = [
    "NAMEZERO", "NAMEONE", "NAMETWO", "NAMETHREE", "NAMEFOUR",
    "NAMEFIVE", "NAMESIX", "NAMESEVEN", "NAMEEIGHT", "NAMENINE",
]

_SORTED_NAMES = sorted(NAME_REGISTRY.keys(), key=len, reverse=True)

_NAME_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(n) for n in _SORTED_NAMES) + r")('\w+)?\b"
)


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


def protect_names(text: str) -> tuple[str, dict[str, str]]:
    placeholder_map = {}
    used = [False] * len(PLACEHOLDER_WORDS)

    def replace(match):
        base_name = match.group(1)
        hindi = NAME_REGISTRY[base_name]
        for i, u in enumerate(used):
            if not u:
                used[i] = True
                placeholder = PLACEHOLDER_WORDS[i]
                placeholder_map[placeholder] = hindi
                return placeholder
        return base_name

    protected = _NAME_PATTERN.sub(replace, text)
    return protected, placeholder_map


def restore_names(text: str, placeholder_map: dict[str, str]) -> str:
    for placeholder, hindi in placeholder_map.items():
        text = re.sub(re.escape(placeholder), hindi, text, flags=re.IGNORECASE)
    return text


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
            inputs = self.tokenizer(to_translate, return_tensors="pt", padding=True, truncation=True)
            translated = self.model.generate(**inputs, max_length=512)
            decoded = [self.tokenizer.decode(t, skip_special_tokens=True) for t in translated]
            for idx, t in zip(non_empty_idx, decoded):
                results[idx] = t
        return results


def chunk(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


def main():
    if len(sys.argv) != 3:
        print("Usage: python translate_subtitles_v2.py input.tr.srt output.hi.srt")
        sys.exit(1)

    input_path, output_path = sys.argv[1], sys.argv[2]

    print(f"Parsing {input_path} ...")
    entries = parse_srt(input_path)
    print(f"Found {len(entries)} subtitle lines.")

    tr_en = OpusTranslator(TR_EN_MODEL)
    en_hi = OpusTranslator(EN_HI_MODEL)

    texts = [e.text for e in entries]
    protected_texts = []
    placeholder_maps = []
    names_protected = 0

    for t in texts:
        protected, pmap = protect_names(t)
        protected_texts.append(protected)
        placeholder_maps.append(pmap)
        names_protected += len(pmap)

    print(f"Protected {names_protected} name occurrences across {len(texts)} lines.\n")

    translated_texts = list(protected_texts)
    total_batches = (len(texts) + BATCH_SIZE - 1) // BATCH_SIZE

    for batch_num, batch_indices in enumerate(chunk(range(len(texts)), BATCH_SIZE), 1):
        print(f"Translating batch {batch_num}/{total_batches} ...")
        batch_texts = [protected_texts[i] for i in batch_indices]
        english_batch = tr_en.translate_batch(batch_texts)
        hindi_batch = en_hi.translate_batch(english_batch)
        for local_i, global_i in enumerate(batch_indices):
            translated_texts[global_i] = hindi_batch[local_i]

    final_texts = [
        restore_names(t, pmap) for t, pmap in zip(translated_texts, placeholder_maps)
    ]

    final_entries = [
        SubEntry(index=e.index, start=e.start, end=e.end, text=t)
        for e, t in zip(entries, final_texts)
    ]

    write_srt(final_entries, output_path)
    print(f"\nDone. Translated subtitles written to {output_path}")


if __name__ == "__main__":
    main()