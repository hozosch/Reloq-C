# Japanese independence: inventory and next work

## Accepted reference and scope

The user accepted the Japanese pronunciation in the `2.4.1-dev82` NVDA
test. The corresponding source tree is commit
`3ba54930cf769cd23c317d01cfbd116ea7722db6`; its Windows core was tested
through the public ECI interface. This is a behavioral reference for future
work, not a source of new pronunciation data. The user asks for OpenEVV-like
Latin pronunciation, the accepted `window`/`windows` treatment, ordinary
Japanese and mixed text, with independently authored or appropriately
licensed implementation and data. A finite comparison cannot establish
universal identity or licensing of the whole distribution.

## Inventory: work still required

* The active Japanese fallback in `dictsearch.c` uses English-to-romaji and
  romaji-to-kana substitutions inside `rom_tables_jajp.c`. The 61,254-byte
  `dictman_tables` is original-derived; its last 19,854 bytes contain those
  two substitution-table groups. Other portions contain function words,
  grammar/penalty and phrase vectors, number, reading and lookup data. Merely
  dropping the Latin word-bank blocks did not replace these rules.
* `dm_InitSupplementDictionary` still supplies the 10,000-byte
  `jajp_s_szSuppD0` and its 240-byte index; `ds_Do` consults this supplement
  at Latin input positions. The pinned source contains 58 records beginning
  with Latin, representing 56 distinct case-folded forms. An offline
  simulation of its index lookup finds all 56. This describes the source and
  simulated lookup; it is not proof of how often real utterances reach them.
  In a source-coverage audit, NEologd has a matching spelling for 45, NAIST
  for 17, CMUdict for 32, and the nvdajp custom dictionary for 7. These sets
  overlap; seven of the 56 match none of those four sources. Ten NEologd
  spellings have multiple distinct readings. A spelling match is not proof of
  equivalent pronunciation, accent or source rights for the whole engine.
* `rom_dict_jajp.c` retains original-derived Japanese lexical and kanji
  tables. `japanese_words.inc` adds about 2,043,248 bytes of packed Japanese
  word banks to the source build; its provenance and relationship to the
  original dictionary are not established by its current header. Treat that
  data as not cleared until its origin and generation are documented or it
  is replaced. Separating a bank into a new file does not establish that it
  is independently sourced.
* Japanese grammar, contextual phrase selection and prosody still use other
  legacy tables. `lang/jajp61` also contains generated C rules and constants
  from the existing provider; generating C from older rules is not an
  independent reimplementation. The US frontend and other languages must be
  assessed separately for issue 81. A clean Japanese text frontend alone
  would not establish independence of the complete synthesizer.

The `dictsearch.c` comment saying that Latin words use independent
English-to-kana rules is not a complete description of the current path: the
supplement and fallback described above are still reachable.

## Completed independent conversion

The hiragana-to-katakana conversion used for Japanese user-dictionary readings
now maps Unicode character identities through the existing Unicode-published
JIS X 0208 data. Historical wi/we follow the accepted modern vowel readings;
small wa remains unchanged to preserve the established behavior and avoid the
former hang. A trailing incomplete lead byte is handled without reading past
the terminator. The old 492-byte table was physically removed from the source
and from the tested core. `tests/check_legacy_japanese_kana_absent.py` checks
for that exact block, with the accepted previous core as a positive control;
this cannot detect transformed copies or unrelated original-derived data.

`tests/test_japanese_kana_conversion.c` compares all 65,536 two-byte input
combinations with Unicode/JIS-based expectations, and tests mixed and
in-place input. Those comparisons were run against the accepted previous
implementation before removal. A separate minimal-buffer check was added
for a trailing incomplete lead byte and passed with address/undefined-behavior
sanitizers on the new implementation. This is one small, genuinely removed block;
it does not replace the Japanese dictionaries or fulfill issue 81 by itself.

## Acceptance corpus and audit tools

`tools/compare_japanese_accepted_corpus.py` deterministically samples fixed
examples, CMUdict English words, NEologd Latin spellings, Shift-JIS-representable
NAIST-JDIC Japanese words, and synthetic unfamiliar strings. It compares each
alone, with の, with を, in a Japanese sentence and adjacent to Latin text.
It records phoneme groups and selected complete PCM at 11.025, 16 and 48 kHz,
the source hashes, seed and both core hashes. The accepted core is supplied
separately, and no reference output or legacy word-bank content selects or
generates the candidate data. Existing ECI tests separately exercise indices,
caller dictionaries, explicit spelling and the requested Windows forms.

For the conversion change, 128 sampled words per source plus fixed cases
gave 2,665 equal phoneme comparisons and 450 equal PCM comparisons against
the accepted Linux x64 build. As a negative control, an earlier broad kana
experiment differed in 566 of 745 selected phoneme comparisons. These are
selected samples, not population estimates or a substitute for listening to
materially changed speech.

`tools/audit_japanese_supplement_provenance.py` reports only aggregate counts
against pinned public sources. It reads a pinned legacy source snapshot solely
for provenance and lookup simulation; it never emits old entries and is not a
generator input for production. The old snapshot remains subject to its own
provenance and distribution terms.

## Independent Japanese lexicon prototype

`tools/generate_independent_japanese_lexicon.py` compiles the pinned
NAIST-JDIC CSV without looking at the old Japanese dictionary or any speech
output. All 486,757 rows and all 14 fields after the surface spelling are
retained, including pronunciation, accent, part of speech, inflection and
connection identifiers. Competing entries are not collapsed to one reading.
The generated experimental index contains 400,185 exact UTF-8 surface keys;
60,970 have multiple source rows, with up to 18 rows for a surface.

`experiments/independent_japanese_lexicon.c` is a portable, immutable C reader
for that index. It checks lengths, offsets, key order and record strings before
lookup; the caller owns the buffer. It does not normalize or select a reading,
and it is not linked into the normal speech engine. The file embeds the input
snapshot's digest as provenance metadata; that metadata alone is not an
authentication mechanism for arbitrary files. The reproducible local build is
41,408,873 bytes uncompressed, or approximately 5.2 MiB with xz -6. These
figures are for the prototype, not the eventual package or memory budget.

`tests/test_independent_japanese_lexicon.py` checks deterministic generation,
multiple candidates, exact lookup and corrupt files. It also checked that all
486,757 rows of the pinned source can be retrieved intact from the compiled
index. `tests/test_independent_japanese_lexicon_c.c` exercises truncated and
single-byte-corrupted buffers; the standalone check passed under address and
undefined-behavior sanitizers locally. On the development host, validating the
full index took approximately 0.16 seconds; this is not a measurement on the
user's device or a measurement of speech startup.

This is a dictionary substrate, not Japanese sentence analysis: the connection
matrix, word segmentation, ambiguous-reading selection, particle behavior,
accent phrasing, English handling, user dictionaries and integration with the
accepted synthesis remain to be designed and tested. Source compatibility
does not imply matching OpenEVV's pronunciation.

## Order of the substantive replacement

1. Keep the accepted `dev82` reference, user-dictionary priority and the
   differential corpus. Add tests for source indices, punctuation, casing,
   mixed-language phrasing and real platform builds before switching paths.
2. Build an independent, general Latin-word candidate path inside the
   Japanese sentence analyzer. Use independently sourced word readings,
   English phoneme/stress data and documented romaji rules, retaining variants
   rather than deciding purely by spelling. Handle unknown words and acronyms;
   do not reactivate the prior blanket kana rewrite. Preserve particle joins
   and phrase boundaries, and use the accepted build only as an output
   oracle. Replace the residual Latin supplement and both original-derived
   substitution rule groups only after the general path has demonstrated
   coverage and behavioral compatibility. Keep fallback explicitly marked
   until then.
3. Replace Japanese lexical lookup, morphology, function words, numbers and
   contextual accent/phrase selection with documented sources and separately
   authored algorithms. The pinned BSD-licensed NAIST-JDIC snapshot is a
   possible starting point: its 486,757 rows contain 400,185 distinct written
   forms and 25,805 forms with more than one distinct pronunciation/accent
   pair. Those alternatives and connection information must survive lookup;
   choosing the first reading or replacing each word with kana is not enough.
   A dictionary alone does not reproduce the accepted phrasing or voice.
4. Independently address the Japanese language's timing, intonation and
   acoustic-target rules, then the remaining US/other language providers and
   shared voice data. Maintain an itemized provenance inventory and compare
   control spans, PCM, responsiveness and platform behavior. Recheck release
   notices and all shipped platforms before describing the whole project as
   freely redistributable.
