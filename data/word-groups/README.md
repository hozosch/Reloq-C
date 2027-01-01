# Grammar word groups

A grammar can ask whether a spelling belongs to a named group. For example,
the two English adapters have separate request numbers for a shared list of
measurements. Pronunciation, stress and grammatical interpretation remain
in the calling language.

## Origin

These sources were prepared using the existing ReLoq vocabularies and
observed behavior. We compared the [2.7.0 inputs](https://github.com/hozosch/Reloq-C/tree/d402d1693b382d42a275b49edc0364129a01d129)
with [dev61](https://github.com/hozosch/Reloq-C/tree/ac8ccd04002a9757ffecd2750c7e897da37657f8).
The vocabulary, membership choices, names and grammar bindings still
require review under [issue 81](../../docs/ISSUE81-PROVENANCE.md).
This includes the selection of variants expressed as rules. The conversion
has no effect on existing permissions.

## Text sources

Each UTF-8 file covers a language. A section header lists one or more
module and request numbers in square brackets, then a tab and the group
name. Each listed request uses the complete group. Different dialects can
have different numbers for the same group. Greek, Aragonese and Catalan
use the Spanish grammar for these requests.

Each following row contains terms separated by tabs. Spaces inside a
term belong to the expression. Spelling, accents, case and partial roots
matter. A line starting with an equals sign requests a family of forms
from [the generator](../../tools/generate_word_groups.py). These include
US and British metric spellings, selected unit abbreviations, calendar
names, domain names and filename extensions.

Korean words are in Hangul wherever a single complete spelling could be
recovered. An at sign introduces a literal key in the grammar alphabet,
including partial stems or ambiguous syllable boundaries. The generator
uses the same syllable decomposition as the Korean reader and preserves
spaces. No translation or online dictionary is needed to build the lists.

## Rebuilding and testing

Run these commands from the project root.

```sh
python3 tools/generate_word_groups.py
python3 tools/generate_word_groups.py --check
python3 tests/test_reloq_packed_set_tables.py
python3 tools/audit_issue81_dictionaries.py
```

The optional comparison reads a separate unmodified 2.7.0 checkout and
checks the compiled image without loading it.

```sh
python3 tests/test_reloq_packed_set_tables.py --reference-source release-source --image eci/libreloq_eci.so
```

The generator shares identical membership lists across callers, removes
repeated members and stores each spelling once. If a word is also the end
of another word, both can use the same terminator. Every membership test
compares complete terms. Suffix storage never implies a suffix match.
The engine uses immutable offsets and allocates no index at startup.
