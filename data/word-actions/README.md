# Native word choices

A grammar request asks whether a spelling belongs to a family, which
branch to take and, for selected requests, where the second part begins.
The returned number selects an existing case in that language's grammar.

| Shared files | Regional files and use |
| --- | --- |
| english.tsv | american.tsv and british.tsv supply regional roots and British stress exceptions. |
| french.tsv | france.tsv and quebec.tsv keep the homograph and name decisions separate. |
| spanish.tsv | The two Spanish adapters use the same word choices. Greek, Aragonese and Catalan use the shared Spanish requests. |
| mandarin.tsv | Mainland and Taiwan adapters share these Latin tokens and abbreviations. Mandarin readings have a separate source. |
| german.tsv, finnish.tsv, italian.tsv, korean.tsv, portuguese.tsv | Each serves its own grammar. |

## Source and limits

The vocabulary, branch assignments and compound boundaries in these files
were recovered from the pre-existing ReLoq language tables. The migration
uses the result of the earlier binary search for repeated keys. The
[2.7.0 reference](https://github.com/hozosch/Reloq-C/tree/d402d1693b382d42a275b49edc0364129a01d129)
and the [dev59 baseline](https://github.com/hozosch/Reloq-C/tree/779ef7e3f572d440589d93023c559e5221588cbd)
and [dev60](https://github.com/hozosch/Reloq-C/tree/4efe02eaa5550784173a280f0e5602b16c0a311f)
were available during development. Treat these choices and the grammar
cases that interpret them as open items in [issue 81](../../docs/ISSUE81-PROVENANCE.md).
The text format makes individual choices reviewable. It establishes no
new permission to distribute them.

## Editing the text sources

The files use UTF-8. A section in brackets names a family. Each line
contains two fields separated by one tab.

- For ordinary entries the first field is the grammar branch.
  The second holds one or more spellings separated by spaces. Case and
  punctuation matter. Under `[compounds]` the first field is instead
  the first component and the remaining words are its allowed second
  components. Their join determines the position of the boundary.
  English, German and Finnish use this format.
- In [korean.tsv](korean.tsv) the first field is the branch. Ordinary
  words are written in Hangul. An initial `+성`, for example, appends 성
  to each of the listed stems on that line only. Leading ㄹ represents
  the coda of the preceding syllable. A term with an @ prefix supplies
  a partial root or literal Latin key using the Korean grammar alphabet.

The [generator](../../tools/generate_word_actions.py) also forms English
month abbreviations, selected bound prefixes and contractions, Korean
ending combinations, idiomatic constructions, weekdays and time groups.
The generator also handles selected German Roman numeral tokens and stem
boundaries, Spanish future and conditional endings, Italian clitic groups
and Portuguese honorific abbreviations. In generated forms a vertical bar
separates components. The letter count before it determines the boundary.
The existing grammar supplied the supported forms and branch choices.
Korean keys use the same syllable decomposition as the input reader.
Shared requests are generated once per family.

## Verification

Run the following from the root. The first command rebuilds the C input
from the two text files and the Python rules alone. The comparison needs
a separate 2.7.0 checkout in `release-source`.

```sh
python3 tools/generate_word_actions.py
python3 tools/generate_word_actions.py --check
python3 tests/test_word_actions.py --reference-source release-source --image eci/libreloq_eci.so
python3 tools/audit_issue81_dictionaries.py
```

The optional image check tests for the generated word and selector arrays
and retired blocks of at least 64 bytes. The inventory counts native choices and generated forms separately from
any remaining indexed records. Packed membership sets have their own tests.
