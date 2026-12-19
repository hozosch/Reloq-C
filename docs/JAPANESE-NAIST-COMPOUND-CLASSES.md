# Issue 81 – word classes for Japanese compounds

The [December 19 tests](https://github.com/hozosch/Reloq-C/actions/runs/50500848517)
exercise the changes after [name and accent generation](JAPANESE-NAIST-ENDING-ACCENTS.md).
The new rules run during table generation. Only a selected multi-part
analysis with a final NAIST component matching the written ending is
eligible. The unrestricted inventory experiment keeps its original rules.

* A separate さ component can supply a nominal ending, as in うかつさ,
  even when its source entry describes an adverb.
* A noun suffix tagged サ変接続 proposes a verbal noun, as in 安定化.
* A common noun serving as a final 市, 町, 村, 川, 山 or 島 component
  can indicate a proper name, as in はりまや町. A longer final component
  containing one of these characters does not qualify.

These are proposals. The generator keeps a separate value whenever a
proposal differs from the target. For example, a geographical ending
alone cannot tell a common noun from a place name. The two flag bytes
still use their previous analysis.

## Field counts

Across 136,733 candidate slots, 1,484 class predictions changed for
1,478 distinct spellings. Of these slots, 1,408 gained a matching class,
61 lost one and 15 retained explicit classes in both versions.
Generated classes increased from 107,634 to 108,981. This leaves 27,752
explicit classes, down from 29,099. All fields are generated in 28,165
slots, up from 28,152.

The 1,093 inline pronunciations, 19,161 retained accents on generated
readings and 91,652 and 38,170 retained flag bytes are unchanged in this
step. The historical data still determine which proposals are used.
These counts measure dependencies, not accuracy on unfamiliar words or
permission to redistribute the result.

## Compatibility

All five jobs passed, including regeneration with and without the reference
checkout, the sanitized lookup test, and the Linux and Windows comparisons
against 2.5.2. Between the two consecutive development builds,
130,968 nonempty phoneme traces matched and 19 inputs were silent with
identical offsets across 128,587 spellings and 2,400 sampled contexts.
All 672 indexed controls and 28 SSML and repeat checks passed.

For the 1,478 spellings with changed proposals there were 4,434 identical
indexed audio results, none silent. This includes spellings whose
prediction changed but required an explicit class both times. To repeat,
use the tables from the previous commit
`61a7aab88255dabc2e647d31f807fe08414c75ba` in previous/, along with the
corresponding shared libraries in previous/ and candidate/.

```sh
PYTHONPATH=tools:nvda python3 -B - <<'PY'
from pathlib import Path
import audit_japanese_native_sources as source
from compare_japanese_native import compare_part

def classes(folder):
    source.POOL = folder / 'reloq_japanese_naist.inc'
    traits = source.profiles()
    for word, link in source.records(folder / 'japanese_words.inc'):
        yield word, traits[link[0], link[1]][2] if link else None

changed = set()
pairs = zip(classes(Path('previous')), classes(source.JP), strict=True)
for (word, a), (other, b) in pairs:
    assert word == other
    if a != b:
        changed.add(word)
assert len(changed) == 1478
assert compare_part(Path('previous/libreloq_eci.so'),
                    Path('candidate/libreloq_eci.so'), changed) == (4434, 0)
PY
```
