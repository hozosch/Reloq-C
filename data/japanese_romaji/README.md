# Japanese romaji syllables

`roma_dic_maker.py` is copied without modification from
`src/nvdajp-jtalk-dic/roma_dic_maker.py` in
<https://github.com/nishimotz/libkuraji-jtalk-dic>, commit
`1381f9d4bd58886b306922793b194974751253db`. Its Git blob is
`e8e9866e3a0317859e302b260c8e793e1a1f52ed` and its SHA-256 is
`8742df2bc4df08712f6aad03a35197b21faceac856bf56ae5a816a8ef17e72c5`.
The upstream repository's `LICENSE`, retained here, identifies its scripts as
BSD 3-Clause and credits Takuya Nishimoto. It is not the English word
dictionary containing `bep-eng.dic`.

`nvdajp-custom-dic.csv` comes from the same commit, under
`src/nvdajp-jtalk-dic/naist-jdic-source/`. Its Git blob is
`4c13d8b408bdfe2891b7341f76f4df3d2bbd478e` and its SHA-256 is
`6acb5ba91162182061ae109220ff701caf3a62c97aab2c398811c55956e37d10`.
The upstream notice identifies the custom CSV entries as BSD 3-Clause.

`tools/generate_japanese_romaji.py` extracts only the authored `romadic`
syllable mappings, without executing the source script, and selects eligible
Latin-word readings from the custom CSV into `src/reloq_japanese_romaji_data.inc`.
Readings that spell familiar initialisms are retained. ReLoq's fallback decisions for unmatched
consonants and other input are separate C code. The resulting experiment is
not a replacement for the complete Japanese dictionary or all original-derived
Japanese rules; see `docs/NATIVE-C-MIGRATION.md`.
