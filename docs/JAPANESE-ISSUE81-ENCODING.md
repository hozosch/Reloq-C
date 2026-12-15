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
