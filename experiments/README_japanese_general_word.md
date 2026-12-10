# Independent general Latin word experiment

The aim is a replacement for the existing Japanese frontend's general
English-spelling-to-word path, not a list of individual corrections. The
experiment uses an MIT-licensed CMUdict-trained letter-context model for
spellings absent from a compact, separately compiled CMUdict index; the C
word generator then applies its own Japanese phonotactic approximations. The
model and its training source are documented in
[`data/japanese_latin_g2p/README.md`](../data/japanese_latin_g2p/README.md).
All CMUdict variants are retained; selection currently uses the first variant.
The model may produce no phones for some strings, for which a romaji fallback
is available. A separately implemented, source-based canonical family retains
the project-specific Windows/window case-insensitive behavior.

This work is **not wired into ReLoq's active Japanese frontend**. The output is
an experimental phonetic annotation or kana candidate, not an integrated
sentence. Acronyms, user dictionary priority, phrase boundaries, adjacent
particles and accents in context must be handled at the analyzer interface.
The existing Japanese linguistic data and synthesis remain separate work for
issue 81. Matching outputs or using an independently licensed model does not
by itself establish that the complete product is freely redistributable or
that this approach has undergone legal review.

## Reproduction

Fetch CMUdict at the exact revision in `data/japanese_latin_g2p/README.md`,
then compile both data files and run the portable C checks, for example:

```sh
python3 -B tools/generate_japanese_latin_oov.py build/oov.bin
python3 -B tools/generate_japanese_latin_cmu.py cmudict.dict build/cmu.bin
cc -std=c11 -O2 -Wall -Wextra -Werror -pedantic -Iinclude -Iexperiments \
  tests/test_independent_japanese_general.c \
  experiments/independent_japanese_{word,general,oov,cmu}.c \
  src/reloq_japanese_romaji.c -o build/test-japanese-word
build/test-japanese-word build/cmu.bin build/oov.bin
```

The index is about 1.8 MB and the general letter-context model is about 0.35
MB before compression. `tests/test_independent_japanese_cmu.py` verifies all
source entries and variants and the binary format. `tests/test_independent_japanese_oov.py`
compares portable C prediction to the upstream model specification. The C
test covers the full English phone inventory, buffer sizes and 10,000 seeded
spellings. The dedicated workflow additionally tests Linux ARM64, Windows x64,
Android ARM64 compilation and three mixed-text contexts using separate probes.
These checks validate implementation behavior, not auditory equivalence.

## Evaluation and current limitation

On one deterministic, non-frequency-weighted sample of 512 CMUdict words and
256 generated unfamiliar spellings, the spelling-aware compact-vowel mode
with the postvocalic-r hypothesis produced nonempty candidates for every
word. When fed through the accepted
ReLoq Japanese engine as separate phonetic annotations, 129/512 known words
and 18/256 generated spellings matched the entire captured phoneme output in
the standalone context. These are aggregate measurements against the existing
ReLoq baseline, **not** an OpenEVV parity claim or an NVDA listening test. The
numbers include pitch-accent markers, and do not assess the frontend integration
or pronunciation prevalence. This sample informed further general-rule
experiments, so it is not an unbiased held-out estimate of their final quality.
For a second, disjoint sample of 512 known words and 256 unfamiliar spellings,
the same mode matched 112 and 11 respectively. Those words were excluded from
the first sample, although some may have appeared in earlier exploratory
comparisons; this is not a strictly untouched validation set. The separate
OpenEVV workflow uses another sample excluding the first development set. In
its small direct comparison, the same mode matched 9/32 CMUdict spellings and
0/16 generated spellings exactly in each of the standalone, の and を
contexts. Those captures include accents and are based on injected phonetic
annotations, not the integrated analyzer. The sample is too small and not
frequency-weighted, so it must not be interpreted as a population-wide
percentage or an evaluation of naturalness. The reference probe checked that
enabling annotations alone did not alter ordinary input.

The gap remains far too large to activate the candidate generally. The
current frontend is left unchanged while the spelling-to-sound and accent
rules are improved and compared independently against OpenEVV. The closed
syllable stop option is a test hypothesis, not a selected production rule.

## Separate spelling-to-kana study

`tools/audit_independent_c2k_candidate.py` can compare an externally supplied,
pinned [e2k C2K](https://github.com/Patchethium/e2k) model against the same
independent-word sample and existing Japanese frontend. This is a separate
research dependency: neither the e2k code nor its weights are bundled with
this project, and this experiment does not run in the synthesizer. Upstream
reports training on Wiktionary and JMdict/EDICT sources under CC-BY-SA and
warns that model weights may be considered derivative. The provenance and
redistribution conditions of this particular model need review before any
possible inclusion; the project's code license alone does not settle them.

On the second sample above, using kana produced by C2K plus pitch alignment
from the independent English-phone candidates yielded 140/512 exact matches
for known words and 23/256 for generated spellings against the accepted
ReLoq phoneme capture. Without accent marks, 205/512 and 40/256 matched.
For comparison, the English-phone approach produced 112/512 and 11/256 exact
matches on those same samples. This is a modest improvement, not enough to
replace the active rules. It is not a direct OpenEVV or integrated-sentence
comparison. The existing Japanese frontend is used to turn the test kana into
phonemes; the study does not independently replace the Japanese language data.
The model's ordinary kana output has no guaranteed match for OpenEVV accent.

To reproduce, check out e2k commit `2d4aabf8000e69f9c70378e41f0cd17abe8be9f1`
outside this repository, install NumPy for the comparison environment, and
pass its directory as `--e2k-root` together with the existing experimental
library, compiled source data, CMUdict source and accepted ECI library. The
script verifies hashes of the specific model and Python source before using
them. Timing from this Python experiment is not a measurement of ReLoq or NVDA
latency and does not establish feasibility on Windows ARM or Android.
