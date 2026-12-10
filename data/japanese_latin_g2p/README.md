# Independent English word fallback data

`text-to-phonemes-oov.model` is an English letter-context model from
[PartiiGames/text-to-phonemes](https://github.com/PartiiGames/text-to-phonemes)
commit `e8a925d53baa83bc72a1bfb7c2c353523f979b63`, `data/oov.model`.
Its SHA-256 is `82701aaef2128d1b25de90ca3bb78edad491a08eb65e07f135a50d854b8ff64b`.
The upstream code and model are available under MIT or Apache-2.0; this project
retains the MIT license in `LICENSE-MIT.txt` and elects that option here.
The upstream notice identifies CMUdict revision
`74790861f652b15e4ac49015a90074ad62a27690` as the sole model training data.
The corresponding BSD-style CMUdict attribution and license are reproduced
in the repository's root `NOTICE`. The upstream notice says eSpeak-ng is not
included in or linked to the model; it was used only by separate test scripts.

The model predicts English ARPAbet phones for previously unseen spellings.
It is **not** an OpenEVV rule table, a Japanese pronunciation dictionary, or
an independently verified match for OpenEVV's Japanese accent. Work in
`experiments/` uses it together with a compact CMUdict index and independently
expressed English-to-Japanese phonotactics. Generate the two input binaries:

```sh
python3 tools/generate_japanese_latin_oov.py build/japanese-latin-oov.bin
python3 tools/generate_japanese_latin_cmu.py cmudict.dict build/japanese-latin-cmu.bin
```

The second command verifies the pinned CMUdict revision and retains all
pronunciation variants; it does not fetch CMUdict. The C readers use
caller-owned immutable data, are portable across 32- and 64-bit platforms,
and do not need Python at runtime. The active Japanese frontend does not use
this model until speech, user-dictionary priority and cross-platform behavior
have been validated. No reference-engine output is used to compile either
binary. The experimental phonetic annotation is not sentence integration:
acronyms, Japanese particles, dictionary precedence, tokenization and accent
in context still need to be handled in the real frontend.
