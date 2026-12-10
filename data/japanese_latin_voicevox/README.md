# Experimental VOICEVOX-source English-to-Kana data

This separate research candidate uses the `dataset/dataset.jsonl` file at
<https://huggingface.co/datasets/VOICEVOX/kanalizer-dataset>, revision
`9920e8f5503e17a8b0647e0265e47923255df5dd`. Its SHA-256 is
`554dcec40d62afa1a482174c62ba503b1c9b875278f307d91afa4c1a4770dbeb`.
The dataset card declares the dataset MIT-licensed. The accompanying
`LICENSE-MIT.txt` retains the MIT notice from the upstream VOICEVOX
`kanalizer` project, revision `86657ffa6f95c38328e451dbdaff5c006b1429af`.

According to the dataset card and upstream creation code, source spellings
include CMUdict and allShortWords, and the Kana answers were generated using
DeepSeek R1 through OpenRouter. Those answers are machine-generated and may
be linguistically incorrect. The declaration and notice are not a legal
conclusion about all source contributions, model outputs or the whole ReLoq
distribution. Review the upstream source and any relevant conditions before
redistribution. The CMUdict source and its notice are separately documented
in `data/japanese_romaji/README.md`; the BSD romaji alignment source is also
documented there.

`tools/generate_independent_japanese_kana_voicevox.py` verifies the pinned
dataset digest and keeps lowercase ASCII spellings of length 2–30 with one
unambiguous Katakana reading. A deterministic word partition is reserved for
source validation. The same independently authored alignment and bounded
letter-context learner used by the earlier NEologd candidate compiles this
separate dataset. No OpenEVV rule data or synthesizer output is used in model
training or encoding. The default generated file contains 99,185 training
and 18,434 validation words, 472,654 rules and 265 labels. It is 4,729,397
bytes, with SHA-256
`dc8270013f677d8771b42439b40f37cabeb8268b44085579b2906e0b92f1a3ff`.

The source dataset, compiled data and any external neural model are not
checked into the repository. The generated candidate is research-only and is
not part of the active Japanese frontend. Its source hash is format metadata,
not a cryptographic signature of the generated rules.
