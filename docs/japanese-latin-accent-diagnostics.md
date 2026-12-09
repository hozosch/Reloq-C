# Japanese Latin-word and particle investigation

Status: investigation only. The Latin-word test remains experimental and no
new accent implementation is included in this branch.

The listener reported changes to the Japanese characters の and を primarily
in sentences mixing Japanese and Latin letters. These are Japanese particles,
not the Latin words `no` and `o`. Ordinary English words should receive
Japanese-compatible word readings, not be spelled by default; spelling an
appropriate initialism such as NVDA is still allowed.

## Observations

* The previous encoding-only Windows build and the experimental Latin build
  produced identical phonemes and PCM for 63 pure Japanese comparisons (21
  inputs at three rates/voice profiles). Mixed input legitimately differed in
  some preceding Latin-word readings. This does not prove that the timing or
  pitch of a particle is unchanged in every mixed sentence.
* In the Latin experiment, `sushi` is converted to スシ before analysis. In
  `これはsushiの話です。` the analyser marks the word differently from
  `これは寿司の話です。`: `su.0Si` versus `su.1Si`; the particle remains
  `no`. The same difference occurs before を. Standard Tokyo Japanese lists
  the word with a pitch fall after the second mora; see the Japan Foundation
  [wordbook](https://yg.jpf.go.jp/wp-content/uploads/2021/06/wordlist_X-1.pdf#page=20)
  (すし↓) and its [explanation of the accent notation](https://yg.jpf.go.jp/wp-content/uploads/2021/06/wordlist_X.pdf#page=71).
  A Japanese pitch-accent difference
  can affect the transition to a following particle. This is a concrete case,
  not proof that it explains the listener's unspecified examples.
* The pinned `nvdajp-custom-dic.csv` carries reading and accent fields, but
  `generate_japanese_romaji.py` currently extracts only the reading. The source
  itself lists `sushi` as `0/2`, which conflicts with the independently checked
  standard-Japanese example. Some other entries have an apparent mismatch
  between their reading and stated mora count. Do not copy all accent fields
  into the engine without validation.
* The listener subsequently reported `Windows` versus `windows`. In the
  encoding-only baseline those forms produce the same phonemes; in the Latin
  experiment they do not. The retained Japanese supplementary dictionary
  contains a case-sensitive `Windows` entry, while the independent word list
  has neither form; removing the old English word bank exposed a fallback
  difference. The same difference is present in Japanese sentences with の
  or を. This is a real regression and must not be hidden by a test exemption.
* The US analyzer emits the same phonemes for `Windows`, `windows`, and
  `WINDOWS`. Sending its SPR directly to the Japanese engine, however, loses
  phones because the two phoneme inventories differ. A separate mapping to
  Japanese sounds or kana is necessary. A freely licensed English-to-kana
  transcriber is at <https://github.com/yokolet/transcript>; its own README
  cautions that regular conversions may differ from established loanwords.
  Known Japanese/loanword readings, capitalization, acronyms, and particle
  attachment therefore still need separate tests and lexical handling.

## Rejected prototype and next constraints

An unshipped local prototype passed a Latin word's reading and accent together
to the native Japanese analyser. It changed `sushi` in both examples to match
`寿司`, and 63 pure Japanese PCM/phoneme comparisons still matched. However,
in a sample of 700 known Latin words followed by の, 494 phoneme sequences
changed and 14 changed beyond accent markers, including vowel handling and
word grouping. Moreover, a user-dictionary priority check failed for `sushi`.
These observations rule out treating the prototype as a safe correction.

A future attempt needs independently validated lexical accents and must
retain the accepted English-word readings, user-dictionary precedence,
explicit spelling, in-word controls and index marks. English-looking words
cannot safely be assigned a Japanese native-word accent merely because their
katakana reading matches: distinct Japanese words may share the same reading
with different accents. Tests should include both の and を, mixed text,
isolated and full-width words, multiple rates, and unchanged pure Japanese.
The listener has not provided the exact sentences that prompted the report, so
their particular observation remains unverified.

The repeatable baseline comparison is `tests/compare_japanese_particles.py`.
