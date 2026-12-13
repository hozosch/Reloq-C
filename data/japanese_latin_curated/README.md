# Experimental reviewed-source Kana research

This separate experiment combines the pinned VOICEVOX-source data documented
in `data/japanese_latin_voicevox/README.md` with the `jmdict.sql` table at
<https://github.com/jamesohortle/loanwords_gairaigo>, revision
`978e96e95a1d788f2274fcfc18a3673a980af71c`, SHA-256
`cd74d535ffb7a576bca8e34b60889e87514ecf3fb6048b65f17ca7a954867950`.
That project's README states that three reviewers judged whether the extracted
JMdict items were Japanese loanwords. It also says the English mapping can
come from an English gloss; a gloss is not necessarily the etymological form.
The reviews do not establish the pitch accent or validate every mapping.

The original JMdict is the work of the Electronic Dictionary Research and
Development Group and is offered under CC BY-SA 4.0:
<https://www.edrdg.org/edrdg/licence.html>. The `loanwords_gairaigo` project
describes its own code as GPL-3.0. The source VOICEVOX dataset and the romaji
alignment data have their own notices. These statements do not resolve the
conditions for distributing this combined model with ReLoq. The external
tables and generated combined model are not included in the repository or
uploaded as workflow artifacts; verify attribution, licensing and any
applicable conditions before distributing them.

For comparison only, the separate `jtca.sql` table from the same project and
revision has SHA-256
`b02b483f2cfadee50dc108cb9e3c11ab2164ee540ea1b5c14975d1614cf07c23`.
The upstream project attributes this table to the Japan Technical
Communicators Association's 2015 katakana style guide. It is not a training
input. It represents that guide's written forms, not an exhaustive set of
acceptable pronunciations or Japanese accents. The table's own underlying
source conditions must also be considered before redistribution.

`tools/generate_independent_japanese_kana_curated.py` checks the source
hashes. It uses unique ASCII-to-Katakana JMdict-derived entries only when the
review marked the Japanese entry as a loanword; entries marked wasei and
short all-capital strings are excluded. It combines those pairs with the
VOICEVOX source pairs using observation weights of 3 and 1, respectively.
All entries whose spelling falls in the existing deterministic validation
partition are withheld from both sources. These are learned letter-context
rules, not exact-word runtime exceptions. Neither OpenEVV rules nor its
output are training inputs. The English-derived stress remains an unverified
hypothesis and does not become Japanese lexical pitch merely because a
Japanese reading was used.

The default model has 109,653 training observations (including repeated words
across the two sources), 20,337 held observations, 622,871 context rules and
341 output labels. The 6,232,445-byte result has SHA-256
`3fad1e6b9f555771e1b99bf385268307393708d43a0063aa4a5507d8632c70e7`.
Its source-manifest SHA-256 is computed from a version tag and the two source
digests; it is metadata, not an authenticity signature.

Reproduce the model and its separate spelling audit with locally obtained
pinned inputs and the existing research library and CMU/OOV files:

```
python3 -B tools/generate_independent_japanese_kana_curated.py voicevox.jsonl jmdict.sql build/curated.bin
python3 -B tools/generate_independent_japanese_kana_curated.py voicevox.jsonl jmdict.sql build/curated.bin --check
python3 -B tools/audit_independent_curated_kana.py --library build/libkana-study.so --model build/voicevox-kana.bin --curated-model build/curated.bin --cmu-index build/cmu.bin --oov-model build/oov.bin --jmdict jmdict.sql --jtca jtca.sql
```

`rjp_kana_init_curated` and the optional two-model final-stop consensus are
experimental only. The latter chooses the second model only if both readings
are identical apart from a ッ before final ク, プ or ト, while excluding
separate or long preceding vowels. Canonical and fallback forms keep priority.
None of these experiments is selected by the production Japanese frontend.
