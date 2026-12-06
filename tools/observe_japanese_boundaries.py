"""Show punctuation emitted by a released ReLoq Japanese phoneme analysis.

This observational probe does not assert that a particular boundary is
correct. In particular, an emitted comma does not by itself establish the
length of an audible pause or the final pitch contour.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nvda"))
from _reloq_eci_direct import DirectEciEngine  # noqa: E402


CASES = (
    "今日は天気がいいので公園へ行きます。",
    "今日は天気がいいので、公園へ行きます。",
    "彼は毎日学校へ行きます。",
    "明日の朝は駅で友達に会います。",
    "日本語の文章を読んでいます。",
    "私は音楽を聞きながら本を読みます。",
    "私は音楽を聞きます。",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True, help="ReLoq ECI library")
    args = parser.parse_args()
    engine = DirectEciEngine(args.library, dialect=0x80000, encoding="utf8", native_voice=True)
    try:
        observations = []
        for text in CASES:
            phonemes = engine._phonemes_for_probe(text)
            # Dots inside `[...] carry stress, not punctuation boundaries.
            structure = re.sub(r"`\[[^\]]*\]", "[phones]", phonemes)
            observations.append({
                "text": text,
                "input_commas": sum(text.count(c) for c in (",", "、", "，")),
                "emitted_commas": structure.count(","),
                "phoneme_structure": structure,
            })
        print(json.dumps({"native_version": engine.native_version,
                          "observations": observations}, ensure_ascii=False, indent=2))
    finally:
        engine.close()


if __name__ == "__main__":
    main()
