# Central Catalan

Select **Catalan (Central)** or request `ca-ES`. The public ECI ID is
`RELOQ_ECI_CATALAN` (`0x00140000`). SAPI5 uses Windows language ID `0403`.
The same native engine serves SAPI5, Android, Apple, Speech Dispatcher and
NVDA. All eight voice presets are available. The dictionary files are
`CATmain.dic`, `CATRoot.dic` and `CATabbr.dic`.

## How speech is produced

`vendor/openevv61/src/reloq61_catalan.c` normalizes text, chooses vowels
and stress, and sends phonetic groups to the Castilian synthesizer. A map
keeps input positions aligned with ECI indexes when text expands. The
automatic acoustic clock uses 5 ms. The Catalan formant and timing changes
in `vendor/openevv61/lang/eses61` are conditional on the Catalan language ID.

- **Lateral consonants.** The Castilian voice's `L` sounds like a Spanish
  *y*. In Catalan it uses lateral voicing and a higher second formant for
  /ʎ/, with a shorter duration than the parent consonant. Compare *llac* and *iac*, *pala*, *palla* and *paia*, and *cabal*
  and *cavall*. A separate lengthened lateral handles *l·l* in *col·legi*.
  See [Llisterri on acoustic characteristics of speech sounds](https://joaquimllisterri.cat/phonetics/fon_anal_acus/caract_acust.html).
- **Vowels.** Written accents take priority. For unmarked stressed *e*
  and *o*, the voice consults a Central Catalan table before applying
  word and suffix rules. Unstressed *a* and *e* usually reduce to [ə],
  and unstressed *o* usually becomes [u]. Both ends of the neutral vowel
  have explicit formant targets so the transition in *Girona i a Tarragona*
  stays smooth. The closed [o] in *Girona*
  and *Tarragona* has a lower first formant than the open [ɔ] in *dona*
  (the noun). See [Central Catalan vowel
  reduction](https://www.cambridge.org/core/journals/journal-of-the-international-phonetic-association/article/abs/phonetic-and-phonological-vowel-reduction-in-central-catalan/2504EBA97D38B2935317A6A4593A1E92)
  and [CPNL on vowels](https://www.cpnl.cat/gramatica/37/2-les-vocals).
  Compare *raïm*, *reunió* and *aigua* for [hiatus and diphthongs](https://www.cpnl.cat/gramatica/32/16-la-separacio-de-sil-labes-amb-diftongs-i-hiats/nivell/superior).
- **Word boundaries.** The rules handle apostrophes, weak pronouns, voicing,
  [final clusters](https://www.esadir.cat/gramatica/criteris/cons_ntnd)
  and [infinitives with attached pronouns](https://www.esadir.cat/gramatica/criteris/cons_infger).
  Compare *fer* and *fer-ho*. The common phrase *hi ha* uses a single
  syllable [ja] unless punctuation or a speech control intervenes.
- **Numbers.** Examples include *vint-i-u* for 21, *vint-i-una persones*
  for 21 persones and *dues-centes vint-i-dues pàgines* for 222 pàgines.
  Each hyphenated compound has one phonetic group. In *dues-centes*
  the two adjacent sibilants share one [s]. The first vowel of *tres*
  reduces in *tres-cents*, while *trenta* uses open [ɛ] in counts and
  times alike. Compare [vint-i-un](https://ca.wiktionary.org/wiki/vint-i-un)
  and [vint-i-dos](https://ca.wiktionary.org/wiki/vint-i-dos).
  The parser also recognizes grouped digits, decimals, euros, common units,
  short ordinals through ten, digital times and day-first dates with
  four-digit years. See [CPNL on numerals](https://www.cpnl.cat/gramatica/24/6-els-numerals/nivell/suficiencia-2).
- **Questions.** A bare yes/no question such as *Vols continuar?* uses
  a rising ending. Interrogative words and initial *que* select a falling
  ending. This approximates a subset of the [contours described by the
  UPF prosody group](https://prosodia.upf.edu/cat_tobi/en/references/The_Intonational_Phonology_of_Catalan-july-2008.pdf)
  using the parent synthesizer's available phrase endings.

For new words, names, homographs such as [*dona*](https://www.esadir.cat/entrades/fitxa/node/dona),
and number agreement, local context can give the wrong reading. Dictionary
overrides can supply an alternative. Question focus and conversational
intent also affect intonation. Only the Central variety is implemented.
A Valencian dialect can share the input normalization and stress analysis
but needs its own vowel data, reduction rules, final consonants and contours.

## Reproducing the checks

After building the ECI library, run the shared engine tests from the project
root. On Linux substitute `eci/libreloq_eci.so` for `eci/eci.dll`.

```sh
python nvda/test_eci_catalan_native.py --library eci/eci.dll
python nvda/test_eci_standard_api.py --library eci/eci.dll
python nvda/test_eci_emoji_native.py --library eci/eci.dll
python sapi/generate_catalogue.py --check
```

These tests use the public ECI API directly. They compare phonemes, audio,
and indexes, and require no screen reader. Different waveforms establish
that an acoustic distinction survives synthesis. Listening is still needed
to judge naturalness, especially for final *ll* and high-speed speech.

## Data

The generated tables ship with the source and need no network access at
build time. [UPC FestCat 3.0.6](https://festcat.talp.cat/en/download.html)
supplies the mid-vowel hints. [Unicode CLDR 48.2](https://github.com/unicode-org/cldr/tree/release-48-2/common)
supplies Catalan symbol and emoji names. See [NOTICE](../NOTICE) for credits
and license information. To regenerate from the original files, run

```sh
python tools/catalan_vowels.py upc_ca_base-3.0.6.tgz
python tools/catalan_symbols.py common/annotations/ca.xml common/annotationsDerived/ca.xml
```
