# Issue 81: Japanese encoding, release-compatible development

This branch is based directly on the published ReLoq 2.4.2 source
(`e044d54aa0b45bdbc3fc3ae6ac69f3d03171d65e`). The earlier research branch
remains separate. Its three-build comparison found 66/300 pre-existing
phoneme differences and 9/39 PCM differences against 2.4.2 (including
Windows and hello) but zero new differences from the width normalization
change. The release-compatible port therefore does not include unrelated
Latin experiments, changes to other languages or common rule migrations.

The independent Unicode/JIS conversion, hiragana-to-katakana conversion
and width normalization from that branch are applied here without changing
the general word analysis. See [the Unicode data provenance](../data/unicode/README.md).
The original 129,160-byte encoding block and 492-byte hiragana conversion
block have been removed from the source; the former 342-byte width slice
is zero padding and the duplicate 126-byte halfwidth table is gone. Other
original-derived Japanese tables and rules remain. The observed legacy
analyzer behavior for halfwidth voiced u, historically pronounced kana,
and ASCII aliases is kept because this is a compatibility change, not a
pronunciation redesign.

The focused Linux x64 workflow verifies all converter digests, independently
derived Unicode/width expectations, absence of the removed exact blocks
with the release as a positive control, phoneme and indexed audio
comparisons with the actual 2.4.2 source build, and the CJK pitch-decline
exclusion. It is not a native-speaker or all-platform sign-off. The general
Latin words, Japanese dictionary/morphology, pitch and acoustic rules and
other languages remain outside this replacement; the complete product
cannot yet be described as freely redistributable.

## Verified encoding-only release comparison

The [Linux x64 verification run](https://github.com/hozosch/Reloq-C/actions/runs/49556448611)
passed on the candidate commit `bc31a6fa2e4d7d1ad53d8e6c877332b0dc573058`. All 146,494
legacy encoding results, 65,536 hiragana conversion byte pairs, 256 ASCII and
65,536 Unicode width/mark combinations matched their expectations; the
legacy width and cursor checks also passed. The two exact original encoding
and hiragana blocks were present once each in the unmodified reference
library and absent from the candidate. The selected speech suite produced
zero differences from 2.4.2 across 300 phoneme comparisons, 39 byte-exact PCM
comparisons and 39 indexed PCM/callback comparisons. All 228 CJK
declination/exemption and switching checks passed using the release reference.
These are finite automated tests on Linux x64; no Windows/Android listening or
device test was performed.

## Latin OW in Japanese text

The project reading of Window is ウインドー with accent on the second mora.
Windows adds ズ. A complete Latin token, including ordinary case and width
variants, enters the Japanese candidate search through the kana interface.
Explicit spelling and caller-supplied readings retain their own paths.
Japanese writing such as ウィンドウズ or おう is outside this rule.

For other English words, [the generator](../tools/generate_japanese_ow.py)
selects spelling keys from the CMUdict revision credited in [NOTICE](../NOTICE).
Every listed pronunciation must contain one OW and no AW. The spelling must
also contain a single ow or ou, with no competing written o for ou. To
reproduce the list, run `python3 tools/generate_japanese_ow.py cmudict.dict --check`
against the pinned source. The build uses the checked-in keys offline.

For an eligible English candidate, the rule replaces one separate u after
an o mora with a vowel length mark. There must be a unique such pair.
The native Japanese planner still assigns the phrase accent. Thus hello
retains its long final o, now and how keep their a + u, and the change does
not apply to arbitrary Latin strings or ambiguous readings. Existing English
lookup and conversion rules still supply the base readings outside the
Window family. This work does not replace those dependencies or close #81.
