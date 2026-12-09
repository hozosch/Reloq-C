# Experimental English loanword readings

The all-word runtime layer described below is an earlier experiment and is
not active in the subsequent reference-compatible bridge. Its source-pinned
data still supports the narrowly selected, independently generated
name/stem families documented near the end of this file.

`src/reloq_japanese_loanwords.inc` is a generated selection from the
`seed/mecab-user-dict-seed.20200910.csv.xz` file in
<https://github.com/neologd/mecab-ipadic-neologd>, revision
`abc61e33d8be3d0ead202e6b1df064c72d5ccf11`. The source Git blob is
`4f05d9e235af92c7d37e2abaf5918af5d640b2c0`; its SHA-256 is
`471ae4ac077a7d5f5b40ac5c3d097cdf5d658a71b1cc042db5bdb176790ba2c5`.
That project offers its data under Apache 2.0. Its complete `COPYING` source
notice, which also credits upstream data sources, is retained unmodified as
`UPSTREAM-COPYING`; the Apache license text is in `LICENSE-APACHE-2.0.txt`.
Both are also reproduced in the root `NOTICE` distributed with the binaries.
The upstream notice explains that the seed combines several named sources,
including Hatena's keyword list. This description is not a legal conclusion
about the entire ReLoq distribution or any component besides these entries.

A narrow proper-name pronunciation reconciliation uses the BSD-licensed
NAIST-JDIC CSV shipped with Open JTalk at
<https://github.com/r9y9/open_jtalk>, revision
`462fc38e7520aa89e4d32b2611749208528c901e`, path
`src/mecab-naist-jdic/naist-jdic.csv`, SHA-256
`ab4463fb4aa953986b4e4be13d332e5ca4bb0451615f34fdefc46c971ec8016e`.
Its complete `COPYING` is retained as `NAIST-COPYING` and in root `NOTICE`.

The generator accepts the pinned NEologd snapshot and the pinned CMUdict
snapshot already documented in `data/japanese_romaji/README.md`. It selects
alphabetic ASCII words of length 3–40 that are listed by CMUdict, and retains
only words with one distinct all-katakana reading in the NEologd input. It
rejects overlong readings. The previous ReLoq word bank and synthesized
output are not inputs to this selection. The generated list contains 7,593
entries; entries with multiple qualifying readings are excluded, ASCII case
variants are folded, and the separate nvdajp custom readings take precedence
at runtime.

For eligible proper names, if NAIST supplies exactly one pronunciation and
the two independent sources agree apart from o-plus-u versus a long o, the
phonetic long-o form from NAIST is retained. An o-plus-u sequence followed by
another vowel is not contracted. This currently reconciles two entries in the
generated data; one is already overridden by the custom dictionary. This rule
does not convert ordinary words or native Japanese text wholesale, and it
does not read the previous ReLoq word bank. The requested `Windows`/`windows`
forms thereby receive the same long-o reading without an extra u mora.

The existing Japanese analyzer drops the onset in the sequences ウィ, ウェ,
and ウォ. The generated readings substitute ウイ, ウエ, and ウオ respectively
as a temporary approximation. This changes their mora structure and is not a
solution for native Japanese small-kana pronunciation. The source does not
provide lexical pitch information; Japanese sentence analysis supplies the
current accent. It must not be presented as a validated native accent.

Regenerate or verify using separately obtained pinned files:

```
python3 tools/generate_japanese_loanwords.py /path/to/seed.csv.xz /path/to/cmudict.dict /path/to/naist-jdic.csv
python3 tools/generate_japanese_loanwords.py /path/to/seed.csv.xz /path/to/cmudict.dict /path/to/naist-jdic.csv --check
```

This is an experimental independent reading layer, not a complete Japanese
frontend. Words with several readings and words absent from this list continue
through the existing fallbacks. Identical spellings can have different
meanings even if this source happens to contain only one reading. Sentence
context, prosody, unfamiliar terms, capitalization and dictionary priority
must be tested before release.

## Canonical name/stem families

`tools/generate_japanese_canonical_families.py` uses the same three pinned
files. It admits a unique proper-name reading when the independent NEologd and
NAIST pronunciations agree apart from o-plus-u versus long o, and when a
CMUdict stem and terminal S/Z form have the same underlying English phones.
A separately written basic mora mapping and CMUdict stress alignment generate
the internal annotated forms. The reference synthesizer and its output are
not inputs. Unsupported kana, pronunciation ambiguity and inconsistent
inflections are rejected. The current sources produce two forms:
`window` and `windows`.

```
python3 tools/generate_japanese_canonical_families.py /path/to/seed.csv.xz /path/to/cmudict.dict /path/to/naist-jdic.csv
python3 tools/generate_japanese_canonical_families.py /path/to/seed.csv.xz /path/to/cmudict.dict /path/to/naist-jdic.csv --check
```

The rest of the Latin frontend currently uses the prior Japanese fallback,
which contains original-derived data and has not been independently replaced.
The source-based family rule is not a general OpenEVV-equivalent frontend.
