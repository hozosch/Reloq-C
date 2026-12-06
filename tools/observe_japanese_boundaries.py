"""Show punctuation emitted by a released ReLoq Japanese phoneme analysis.

This observational probe does not assert that a particular boundary is
correct. In particular, an emitted comma does not by itself establish the
length of an audible pause or the final pitch contour.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nvda"))
from _reloq_eci_direct import (  # noqa: E402
    DirectEciEngine, EciIndex, PHRASE_PREDICTION, PROCESS_TAGS, SAMPLE_RATE,
)


CASES = (
    "今日は天気がいいので公園へ行きます。",
    "今日は天気がいいので、公園へ行きます。",
    "彼は毎日学校へ行きます。",
    "明日の朝は駅で友達に会います。",
    "日本語の文章を読んでいます。",
    "私は音楽を聞きながら本を読みます。",
    "私は音楽を聞きます。",
)

# These extend the short paired examples with punctuation, a long unpunctuated
# passage, and a mixed-language input. They are observations, not a normative
# account of Japanese prosody.
PREDICTION_CASES = CASES + (
    "これは本です。次は新聞を読みます。",
    "彼は毎日学校へ行きます。今日は天気がいいので、公園へ行きます。",
    "今日は雨ですか？明日も雨ですか？",
    "駅で友達に会ってから図書館へ行き本を探して家に帰ります。",
    "これはNVDAで読む日本語の文章です。",
    # Deliberately long, repetitive stress case rather than natural prose.
    "今日は天気がいいので公園へ行きます" * 4 + "。",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True, help="ReLoq ECI library")
    parser.add_argument("--audio-dir", type=Path,
                        help="new directory for controlled no-comma audio trials")
    parser.add_argument("--compare-prediction", action="store_true",
                        help="compare prediction off/on, including an interior index")
    args = parser.parse_args()
    if args.compare_prediction and args.audio_dir:
        parser.error("--compare-prediction cannot be combined with --audio-dir")
    if args.audio_dir:
        args.audio_dir.mkdir(parents=True, exist_ok=False)
    engine = DirectEciEngine(args.library, dialect=0x80000, encoding="utf8", native_voice=True)
    try:
        if args.compare_prediction:
            comparisons = []
            for text in PREDICTION_CASES:
                outcomes = []
                for prediction in (0, 1):
                    engine.set_parameter(PHRASE_PREDICTION, prediction)
                    phones = engine._phonemes_for_probe(text)
                    audio, marks = [], []
                    cut = len(text) // 2
                    def on_index(index: int) -> None:
                        marks.append((index, sum(map(len, audio)) // 2))
                    if not engine.speak([text[:cut], EciIndex(31), text[cut:]],
                                        audio.append, on_index):
                        raise RuntimeError("indexed synthesis failed")
                    pcm = b"".join(audio)
                    structure = re.sub(r"`\[[^\]]*\]", "[phones]", phones)
                    outcomes.append({
                        "phonemes": phones,
                        "emitted_commas": structure.count(","),
                        "samples": len(pcm) // 2,
                        "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
                        "index_events": marks,
                        "index_before_end": any(at < len(pcm) // 2 for _, at in marks),
                    })
                comparisons.append({
                    "text": text,
                    "phonemes_equal": outcomes[0]["phonemes"] == outcomes[1]["phonemes"],
                    "pcm_equal": outcomes[0]["pcm_sha256"] == outcomes[1]["pcm_sha256"],
                    "indices_equal": outcomes[0]["index_events"] == outcomes[1]["index_events"],
                    "off": {k: v for k, v in outcomes[0].items() if k != "phonemes"},
                    "on": {k: v for k, v in outcomes[1].items() if k != "phonemes"},
                })
            print(json.dumps({"native_version": engine.native_version,
                              "comparisons": comparisons}, ensure_ascii=False, indent=2))
            return
        if args.audio_dir:
            engine.set_parameter(SAMPLE_RATE, 2)
            engine.set_parameter(PROCESS_TAGS, 1)

        def capture(text: str) -> bytes:
            chunks = []
            if not engine.speak([text], chunks.append, lambda index: None):
                raise RuntimeError("synthesis failed")
            return b"".join(chunks)

        def save(path: Path, pcm: bytes) -> None:
            with wave.open(str(path), "wb") as stream:
                stream.setnchannels(1)
                stream.setsampwidth(2)
                stream.setframerate(22050)
                stream.writeframes(pcm)

        observations = []
        for number, text in enumerate(CASES, 1):
            phonemes = engine._phonemes_for_probe(text)
            # Dots inside `[...] carry stress, not punctuation boundaries.
            structure = re.sub(r"`\[[^\]]*\]", "[phones]", phonemes)
            entry = {
                "text": text,
                "input_commas": sum(text.count(c) for c in (",", "、", "，")),
                "emitted_commas": structure.count(","),
                "phoneme_structure": structure,
            }
            if args.audio_dir and not entry["input_commas"] and entry["emitted_commas"]:
                before = capture(text)
                # Refuse the experiment if feeding the unchanged phonemes back
                # already alters PCM for this library or configuration.
                if capture(phonemes) != before:
                    raise RuntimeError(f"phoneme roundtrip changed case {number}")
                trial_phonemes = re.sub(r"\],", "]", phonemes)
                if trial_phonemes == phonemes:
                    raise RuntimeError(f"no removable comma in case {number}")
                after = capture(trial_phonemes)
                save(args.audio_dir / f"{number:02d}-control.wav", before)
                save(args.audio_dir / f"{number:02d}-trial.wav", after)
                entry["control_seconds"] = len(before) / 44100
                entry["trial_seconds"] = len(after) / 44100
            observations.append(entry)
        print(json.dumps({"native_version": engine.native_version,
                          "observations": observations}, ensure_ascii=False, indent=2))
    finally:
        engine.close()


if __name__ == "__main__":
    main()
