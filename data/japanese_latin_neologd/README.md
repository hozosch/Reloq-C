# Experimental English loanword readings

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

The generator accepts the pinned NEologd snapshot and the pinned CMUdict
snapshot already documented in `data/japanese_romaji/README.md`. It selects
alphabetic ASCII words of length 3–40 that are listed by CMUdict, and retains
only words with one distinct all-katakana reading in the NEologd input. It
rejects overlong readings. The previous ReLoq word bank and synthesized
output are not inputs to this selection. The generated list contains 7,593
entries; entries with multiple qualifying readings are excluded, ASCII case
variants are folded, and the separate nvdajp custom readings take precedence
at runtime.

The existing Japanese analyzer drops the onset in the sequences ウィ, ウェ,
and ウォ. The generated readings substitute ウイ, ウエ, and ウオ respectively
as a temporary approximation. This changes their mora structure and is not a
solution for native Japanese small-kana pronunciation. The source does not
provide lexical pitch information; Japanese sentence analysis supplies the
current accent. It must not be presented as a validated native accent.

Regenerate or verify using separately obtained pinned files:

```
python3 tools/generate_japanese_loanwords.py /path/to/seed.csv.xz /path/to/cmudict.dict
python3 tools/generate_japanese_loanwords.py /path/to/seed.csv.xz /path/to/cmudict.dict --check
```

This is an experimental independent reading layer, not a complete Japanese
frontend. Words with several readings and words absent from this list continue
through the existing fallbacks. Identical spellings can have different
meanings even if this source happens to contain only one reading. Sentence
context, prosody, unfamiliar terms, capitalization and dictionary priority
must be tested before release.
