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
  /ʎ/, with a shorter duration than the parent consonant. The second
  formant rises through the release to distinguish *ll* from *l* even
  after *i*. The upper formants follow the spacing of Italian *gli* in
  *paglia*. Wider bandwidths reduce ringing in *lluna*, *fulla* and *ull*.
  Catalan keeps its own timing. Compare [Guillem](https://ca.wiktionary.org/wiki/Guillem)
  with *Guilèm*, *llac* with *iac*, and *pala* with *palla* and *paia*.
  In Central Catalan, [*l·l* normally sounds like a single *l*](https://www.esadir.cat/gramatica/criteris/lgeminada).
  The spellings *col·legi* and *coŀlegi* have the same pronunciation
  and dictionary key. Spelling mode still names the middle dot.
  Compare *vila* and *vil·la* with *villa*.
  See [Llisterri on acoustic characteristics of speech sounds](https://joaquimllisterri.cat/phonetics/fon_anal_acus/caract_acust.html).
- **Vowels.** Written accents take priority. For unmarked stressed *e*
  and *o*, the voice consults a Central Catalan table before applying
  word and suffix rules. Unstressed *a* and *e* usually reduce to [ə],
  and unstressed *o* usually becomes [u]. In *la teva*, both unstressed
  *a* sounds use the same slightly more open neutral vowel. The stressed
  *e* stays closed. Both ends of the neutral vowel have explicit formant
  targets so the transition in *Girona i a Tarragona* stays smooth.
  The closed [o] in *Girona*
  and *Tarragona* has a lower first formant than the open [ɔ] in *dona*
  (the noun). Stressed *-oi* and *-ois* normally take open [ɔ], as in
  [nois](https://ca.wiktionary.org/wiki/nois),
  [herois](https://ca.wiktionary.org/wiki/heroi) and
  [combois](https://ca.wiktionary.org/wiki/comboi).
  See [Central Catalan vowel
  reduction](https://www.cambridge.org/core/journals/journal-of-the-international-phonetic-association/article/abs/phonetic-and-phonological-vowel-reduction-in-central-catalan/2504EBA97D38B2935317A6A4593A1E92)
  and [CPNL on vowels](https://www.cpnl.cat/gramatica/37/2-les-vocals).
  The voice groups *-cial-* into one syllable in connected speech,
  as in *oficials* [u.fiˈsjals]. The *i* stays syllabic in *policia*.
  Compare *raïm*, *reunió* and *aigua* for [hiatus and diphthongs](https://www.cpnl.cat/gramatica/32/16-la-separacio-de-sil-labes-amb-diftongs-i-hiats/nivell/superior).
  Listen for open [ɛ] in [*feina*](https://ca.wiktionary.org/wiki/feina),
  *miqueta*, *estem* and [*deixem*](https://ca.wiktionary.org/wiki/deixem).
  The fallback for stressed *-em* leaves dictionary entries and *-rem*
  alone. The interjection *bueno* starts with a short glide.
- **Palatals.** [*Jo*](https://ca.wiktionary.org/wiki/jo) and
  [*ja*](https://ca.wiktionary.org/wiki/ja) begin with the same fricative
  [ʒ] as *Girona*. Compare *ja* with *hi ha* [ja]. In *caixa* the vowel
  moves towards [i] before a sustained [ʃ], with no extra syllable.
  The affricate in *cotxe* keeps its shorter frication.
- **Word boundaries.** The rules handle apostrophes, weak pronouns, voicing,
  [final clusters](https://www.esadir.cat/gramatica/criteris/cons_ntnd)
  and [infinitives with attached pronouns](https://www.esadir.cat/gramatica/criteris/cons_infger).
  After a final *r*, *-hi* and *-ho* stay in the verb's stress group.
  *Anar-hi* sounds like *anari* [əˈna.ɾi], and *fer-ho* like *feru*.
  The common phrase *hi ha* uses a single
  syllable [ja] unless punctuation or a speech control intervenes.
- **Connected speech.** The [IEC list of unstressed function words](https://oiec.iec.cat/assets/documents/Act_OIEC_1_juliol_2021_PUBLIC.pdf#page=28)
  includes *a, amb, de, en, per, per a* and *i, ni, que, si*. The engine
  normally groups them with the following stressed word. In *Anem a Tarragona*,
  the preposition shares the pitch contour of *Tarragona*. The
  conjunction *i* can [form a glide with a neighbouring vowel](https://llenguanacional.cat/pdf/67.pdf#page=39),
  as in *La lluna i la pruna* and *Girona i a Tarragona*. Between
  consonants, as in *nois i noies*, it keeps an unstressed vowel. The
  [conjunction o](https://ca.wiktionary.org/wiki/o) keeps open [ɔ]
  and joins the following group without an accent. The letter *o* on
  its own keeps stressed [o]. In *amb pa o sense pa*, the last *pa*
  carries the accent of *o sense pa*. The first *e* of *sense* stays
  closed. At the end of *amb pa o sense?*, *sense* has its own accent.
  [Vowels in contact](https://www.esadir.cat/gramatica/criteris/vocalenllac)
  can share a syllable. Compare *una miqueta això* with *una miqueta, això*.
  In *aquí estem* the initial *e* of *estem* keeps its own unstressed
  syllable [ə] without a pause after *aquí*. In *que ara* the vowel of
  *que* drops out. In *ja està* the verb carries the accent. In *aquí ho
  deixem* the pronoun *ho* forms a falling diphthong with *í*.
- **Numbers.** Examples include *vint-i-u* for 21, *vint-i-una persones*
  for 21 persones and *dues-centes vint-i-dues pàgines* for 222 pàgines.
  Each hyphenated compound has one phonetic group. In
  [trenta-quatre](https://ca.wiktionary.org/wiki/trenta-quatre) and
  [trenta-un](https://ca.wiktionary.org/wiki/trenta-un), the tens retain
  their vowel quality and only the unit receives a primary pitch accent.
  The percent sign expands to *per cent*. In *dues-centes*
  the two adjacent sibilants share one [s]. The first vowel of *tres*
  reduces in *tres-cents*, while *trenta* uses open [ɛ] in counts and
  times alike. Compare [vint-i-un](https://ca.wiktionary.org/wiki/vint-i-un)
  and [vint-i-dos](https://ca.wiktionary.org/wiki/vint-i-dos).
  The parser also recognizes grouped digits, decimals, euros, common units,
  short ordinals through ten, digital times and day-first dates with
  four-digit years. See [CPNL on numerals](https://www.cpnl.cat/gramatica/24/6-els-numerals/nivell/suficiencia-2).

## Central Catalan intonation

The Catalan voice adjusts pitch targets in
`vendor/openevv61/lang/eses61/delta_rules_c18_eses61.c`. The adjustments
use the selected speaker's pitch range before the engine applies pitch
declination and its lower limit. Setting inflection to zero still flattens
the melody. Word stress and phone durations are independent of these changes.

The listening references include speakers from Barcelona, Girona and
Manresa in the [Interactive Atlas of Catalan Intonation](https://prosodia.upf.edu/atlesentonacio/).
The tuning follows the direction and relative size of pitch movements.
The recordings are research references and are not distributed with the engine.

- A [short answer](https://prosodia.upf.edu/atlesentonacio/enquestes/catalunya/catalacentral/Manresa/frases/1a1.html)
  such as *Mandarines* has a small rise on *ri* and falls on *nes*.
  In a [longer statement](https://prosodia.upf.edu/atlesentonacio/enquestes/catalunya/catalacentral/barcelona/frases/1a3.html)
  such as *La Maria menja mandarines*, the voice dips less between early
  accents and ends with a gentler fall.
- Before a comma, the voice keeps the end of each
  [list item](https://prosodia.upf.edu/atlesentonacio/enquestes/catalunya/catalacentral/girona/frases/1b1.html)
  slightly higher. Try *Dilluns, dimarts, dimecres, dijous i divendres*.
- In a [rising yes/no question](https://prosodia.upf.edu/atlesentonacio/enquestes/catalunya/catalacentral/barcelona/frases/2a1.html)
  such as *Teniu mandarines?*, the pitch rises before the final stressed
  vowel, dips on that vowel, then rises again. Short questions leave
  more of the final vowel for the rise. Initial *que* and interrogative
  words select a falling ending. Compare *L'heu llogada?* with *Que l'heu
  llogada?* in [Rigau and Prieto's Central Catalan examples](https://clt.uab.cat/publicacions_clt/reports/especials/ggt-05-8/index.html).
- A question that offers alternatives such as *Anem a la piscina o a la
  platja?* falls through the second choice. The voice uses an *o* inside
  the clause as the cue. An initial *o* alone leaves the rising ending
  in *O vols anar-hi?*.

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
pitch contours and indexes, and require no screen reader. Different waveforms establish
that an acoustic distinction survives synthesis. Listening is still needed
to judge naturalness, especially for final *ll* and high-speed speech.

For longer listening checks, try *les escoles oficials d'idiomes* from
[XTEC](https://xtec.gencat.cat/ca/curriculum/idiomes-a-les-eoi/estructura/),
*el col·legi electoral* from the [Generalitat election FAQ](https://eleccions.gencat.cat/ca/informacio-electoral/preguntes-frequents/les-persones-membres-de-les-meses-electorals/funcionament)
and [*Intel·ligència artificial*](https://web.gencat.cat/ca/generalitat/dades-indicadors/intelligencia-artificial).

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
