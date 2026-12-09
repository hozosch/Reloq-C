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

## Independent reference and remaining limitations

For this investigation, the Open JTalk frontend at
`r9y9/open_jtalk` revision `462fc38e7520aa89e4d32b2611749208528c901e`
was run with the NAIST dictionary from `nishimotz/libkuraji-jtalk-dic`
revision `1381f9d4bd58886b306922793b194974751253db`. The source dictionary
`naist-jdic.csv` had SHA-256
`f4099670820566b3dedda08f0b0d70897bf886d5b7596688ceb2c7f70f423794`.
This reference was used only for analysis, not copied into the product.

* `ウィンドウズのテストです。`: Open JTalk reports the word reading
  ウィンドウズ with `2/5` and joins の to that accent phrase. Another
  dictionary cited in [Wiktionary](https://ja.wiktionary.org/wiki/Windows)
  reports a Tokyo pronunciation with accent 1 and the reading ウィンドーズ.
  The discrepancy means neither entry alone proves the one universal reading.
* The US-kana experiment renders `Windowsの` and `windowsの` identically,
  but its current fallback ウインドーズ reports `.0u.0iN.1dO.0zu.0no`.
  This places its symbolic accent marker later than the old test and does not
  establish the waveform's exact F0 without measuring it. The separate ウイ
  also makes a different mora sequence than ウィ. The user's perception of a
  break could involve this handling, but its exact cause is not established.
* In `NVDAのテストです。`, the current custom reading and subsequent parser
  report `.0e.0nu.0bu.0i.1dI.0E.0no`. Open JTalk without its custom dictionary
  treats the spelled-out katakana as an unknown `0/8` item; that observation is
  not an authoritative accent for the acronym. The supplied custom entry says
  `0/9`, which does not agree with its own apparent mora count. An independent
  native-speaker or accent-dictionary reference is still needed before an
  accent is assigned to this acronym.

The current conversion does not propagate validated accent and word-boundary
metadata into Japanese sentence analysis. A future frontend must do so while
honoring user entries and source indices, then verify both independent
reference analyses and actual pitch trajectories around の and を. The
Open JTalk frontend and NAIST dictionary are permissively licensed candidates,
but their own dependencies, resource size and suitability for a native C,
cross-platform ReLoq frontend still require review. Replacing only the Latin
conversion does not replace the original-derived Japanese word, grammar,
reading and prosody data, or the partly original-derived US analyzer.
