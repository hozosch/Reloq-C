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

## US word analysis experiment

`tools/generate_japanese_us_words.py` extracts alphabetic spelling keys from
CMUdict revision `74790861f652b15e4ac49015a90074ad62a27690` (the same pinned
revision already used by the compound study). The source is at
<https://github.com/cmusphinx/cmudict>; the expected SHA-256 of `cmudict.dict`
is `81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22`.
Only word membership is retained in `src/reloq_japanese_us_words.inc`.
CMUdict's license is reproduced in `NOTICE`. Regenerate and check with:

```
python3 tools/generate_japanese_us_words.py /path/to/cmudict.dict
python3 tools/generate_japanese_us_words.py /path/to/cmudict.dict --check
```

The custom reading list and word membership also protect the narrow independent
lowercase spelling path described in `docs/JAPANESE-ISSUE81-PLAN.md`. Most
Latin text still takes the existing Japanese fallback; the US-to-kana adapter
is retained as an experiment and is not the general active replacement.
These pieces do not yet replace all original-derived Japanese Latin rules.
The adapter follows general English-to-Japanese transcription ideas also
described by Yoko Harada's MIT-licensed
<https://github.com/yokolet/transcript>, revision
`4a83cc70d868bb243846ebee8c322c63c2092141`; its notice is in `NOTICE`.
This approximate mapping does not resolve Japanese lexical pitch accents or
guarantee every conventional Japanese loanword reading.
