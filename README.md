\# AI Dubbing Pipeline (CPU-only, Turkish -> Hindi)



A fully local, CPU-only pipeline that translates and voice-dubs Turkish

TV subtitles into Hindi, using free/open-source tools end to end. No

cloud APIs, no GPU required.



Built and tested on: Windows 11, AMD Ryzen 5 5625U (6c/12t), 16GB RAM,

no dedicated GPU.



\## What this is (and isn't)



This is a \*\*personal-use tooling project\*\*. It automates translation

and text-to-speech generation for subtitle files you already have

access to. It does not include, distribute, or bundle any copyrighted

subtitle text, audio, or video - you provide those yourself. Dubbing

commercial TV content, even for personal use, sits in a legal gray

area that varies by jurisdiction - this repo shares the \*tooling\*,

not the content.



\## Pipeline overview

YouTube URL

|

v

yt-dlp                          (download video + Turkish subtitles)

|

v

translate\_subtitles\_v2.py       (Opus-MT: Turkish -> English -> Hindi,

with proper-noun protection)

|

v

fix\_translation\_fallback.py     (flags garbled lines, re-translates

via Qwen 7B fallback)

|

v

apply\_name\_glossary.py          (find-and-replace safety net for any

proper nouns still garbled)

|

v

build\_scenes.py                 (groups subtitle lines into natural

spoken scenes based on timing gaps)

|

v

generate\_scene\_audio.py         (XTTS v2 - generates cloned-voice

Hindi speech per scene)

|

v

sync\_and\_mux.py                 (time-stretches audio to fit timing,

replaces original audio track)

|

v

Final dubbed video



`dub.py` chains all of the above into one command.



\## Setup



\### 1. Requirements



\- Python 3.11 (XTTS/Coqui TTS does not yet support newer versions)

\- Microsoft C++ Build Tools ("Desktop development with C++" workload)

&#x20; - needed to build one native extension used by the TTS package

\- FFmpeg installed and in PATH

\- Ollama (https://ollama.com) with `qwen2.5:7b` pulled - used only for

&#x20; the translation fallback step. Must be running before you run

&#x20; `dub.py` (either the Ollama app, or `ollama serve` in a terminal).



\### 2. Install dependencies

python -m venv venv\_tts

venv\_tts\\Scripts\\activate

pip install -r requirements.txt



(On Windows, if `pip.exe` gets blocked by a Device Guard/security

policy, use `python -m pip install -r requirements.txt` instead.)



\### 3. Reference voice



Record a clean 8-10 second voice sample (any content, clear audio, no

background noise) and save it as `reference\_voice.wav` in the project

root. XTTS v2 uses this to clone the voice for all generated dialogue.



\### 4. Name glossary



Open `translate\_subtitles\_v2.py` and check the `NAME\_REGISTRY` dict.

It's seeded with names from one specific show as an example - update

it with the character/place names relevant to whatever you're

translating.



\## Usage



Run the full pipeline on a single YouTube URL:

python dub.py "https://youtu.be/VIDEO\_URL" episode\_name



This produces `episode\_name/episode\_name\_dubbed.mp4` when finished.



\*\*Expect this to take several hours\*\* for a full \~2 hour episode - the

TTS generation step is the bottleneck on CPU (roughly 2.5-4x real-time

on the hardware this was built for). It's designed to run unattended

in the background.



Individual stages can also be run standalone - see each script's

docstring for usage.



\## Known limitations



\- \*\*Reference voice is one voice for all dialogue\*\* - this pipeline

&#x20; does not do per-character voice assignment. Every line uses the same

&#x20; cloned voice.

\- \*\*Name registry requires manual upkeep\*\* - new character/place names

&#x20; introduced in later content need a one-time addition to

&#x20; `NAME\_REGISTRY` in `translate\_subtitles\_v2.py`. Unrecognized names

&#x20; may still get garbled by the translation models.

\- \*\*Background music/sound effects are lost\*\* - `sync\_and\_mux.py`

&#x20; currently replaces the entire original audio track with the

&#x20; generated dub. A cleaner approach would use audio source separation

&#x20; (e.g. Demucs) to preserve the original music/effects layer - not yet

&#x20; implemented here.

\- \*\*Translation quality varies with archaic/stylized dialogue\*\* -

&#x20; Opus-MT is trained mostly on modern, everyday language. Poetic or

&#x20; period-flavored dialogue is more likely to need the LLM fallback

&#x20; step or manual review.



\## License / Credits



This project stitches together several open-source tools:

\- Coqui TTS (XTTS v2) - CPML license

\- Helsinki-NLP Opus-MT models

\- Qwen 2.5 via Ollama

\- yt-dlp

\- FFmpeg



Check each tool's own license before redistributing anything built

with this pipeline.

