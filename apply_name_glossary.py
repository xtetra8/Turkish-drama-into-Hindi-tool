"""
apply_name_glossary.py

Fixes garbled proper nouns (character names, place names, historical terms)
in translated Hindi .srt files. Both Opus-MT and LLM-based translation
struggle to consistently transliterate names that don't appear often in
their training data - "Bursa" comes out as "Bassa", "Basassa", "Basasasa"
etc. depending on the sentence.

This script does a targeted find-and-replace pass using a maintained
glossary of correct Hindi transliterations, catching known-bad variants
and swapping them for the correct spelling.

This is a ONE-TIME reusable glossary - once built, it fixes every future
episode instantly, not just this one. Add new names/variants as you spot
them in future episodes.

Usage:
    python apply_name_glossary.py input.hi.srt output.hi.final.srt
"""

import re
import sys
from dataclasses import dataclass

# ---------- GLOSSARY ----------
# Each correct name maps to a list of garbled variants we've seen so far.
# Add more variants here as you spot them in future episodes - this list
# grows over time and the fix gets more complete with each episode.

GLOSSARY = {
    "बर्सा": [  # Bursa
        "Bassa", "Basassa", "Basasasa", "Basasass", "Bassasa", "Baassa",
        "Bassasama",
    ],
    "उस्मान": [  # Osman
        "ओमन", "Oltanman", "ओ बी",
    ],
    "ओरहान": [  # Orhan
        "यान", "ऑरन", "ओरन", "Orn",
    ],
    "अलाएद्दीन": [  # Alaeddin
        "Aladdin", "अलाईन", "अल addin", "Alaed", "अलदोन", "अल ododin",
        "Aladin", "एक पागल",
    ],
    "इज़निक": [  # İznik
        "Srizizirizio", "रहमाननिक", "sezizial", "Iziriनिक", "szizon",
        "वासी", "तिस्किक",
    ],
    "एर्तुगरुल": [  # Ertuğrul
        "Ertegün", "एरीएल", "एरेगंग्रिया", "एरीशिम",
    ],
    "यारहिसार": [  # Yarhisar
        "Yarther", "Yararararararger", "arthers", "Yarth",
    ],
    "तेमुरताश": [  # Temurtaş
        "Temurtash", "टेर्मा लहर",
    ],
    "अक्चाओरा": [  # Akçaora / Akçora
        "Akakakaबा", "Akaaaa", "Silver Oak", "चाँदी ओक",
    ],
    "यिगित": [  # Yiğit
        "Yiwit", "Yirit", "Yiw",
    ],
    "कायी": [  # Kayı
        "कीलख़ुदा", "के- रेसिपि", "कमूएल", "कांटिमंट", "के-मेरी", "केकोल",
    ],
    "चेरकुताय": [  # Cerkutay
        "Cerkata",
    ],
   "अब्दुर्रहमान": [  # Abdurrahman
        "अबिररा", "Addranman", "ऑर्दरामैन", "अब्बीमैन",
    ],
    "कान तुरालि": [  # Kan Turalı
        "कोरी",
    ],
}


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


def build_replacement_map() -> dict[str, str]:
    """Flatten the glossary into a single {garbled_variant: correct_name} map."""
    flat = {}
    for correct, variants in GLOSSARY.items():
        for variant in variants:
            flat[variant] = correct
    return flat


def apply_glossary(text: str, replacement_map: dict[str, str]) -> tuple[str, list[str]]:
    """Replace known garbled variants with correct names. Returns (new_text, list of fixes made)."""
    fixes = []
    for variant, correct in replacement_map.items():
        if variant in text:
            text = text.replace(variant, correct)
            fixes.append(f"{variant} -> {correct}")
    return text, fixes


def main():
    if len(sys.argv) != 3:
        print("Usage: python apply_name_glossary.py input.hi.srt output.hi.final.srt")
        sys.exit(1)

    input_path, output_path = sys.argv[1], sys.argv[2]

    print(f"Parsing {input_path} ...")
    entries = parse_srt(input_path)
    print(f"Found {len(entries)} subtitle lines.")

    replacement_map = build_replacement_map()
    print(f"Glossary loaded: {len(GLOSSARY)} names, {len(replacement_map)} known garbled variants.\n")

    fixed_entries = []
    total_fixes = 0
    for e in entries:
        new_text, fixes = apply_glossary(e.text, replacement_map)
        if fixes:
            total_fixes += len(fixes)
            print(f"Line {e.index}: {', '.join(fixes)}")
        fixed_entries.append(SubEntry(index=e.index, start=e.start, end=e.end, text=new_text))

    write_srt(fixed_entries, output_path)
    print(f"\nDone. Applied {total_fixes} name fixes across {len(entries)} lines.")
    print(f"Final subtitles written to {output_path}")


if __name__ == "__main__":
    main()