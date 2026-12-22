# Issue 81 – Japanese verb forms, names and accent coverage

The reference is the [2.6.2 integration](JAPANESE-INTEGRATION-262.md)
at `3b7dd4fb6c59bd3823030f4b06a3ca76c4d0b6a1`. The two development
builds use the same pinned NAIST and Unicode inputs. All changes to
pronunciation proposals run when generating the tables. The synthesizer
reads the existing table format.

| Reading slots | dev81 | [dev82](https://github.com/hozosch/Reloq-C/actions/runs/50614609955) | [dev83](https://github.com/hozosch/Reloq-C/actions/runs/50615042787) |
| --- | ---: | ---: | ---: |
| Generated pronunciation | 135,640 | 135,665 | 135,665 |
| Inline pronunciation with accent | 1,093 | 1,068 | 1,068 |
| Accent override on a generated pronunciation | 19,161 | 15,876 | 14,303 |
| All explicit accents including inline entries | 20,254 | 16,944 | 15,371 |
| Pronunciation, both flags, class and accent from the same profile | 31,327 | 34,120 | 34,912 |

These rows overlap. For previously linked pronunciations, 4,914 accents
now match and 52 now require an override. The new rules derive the accent
of 21 of the 25 newly linked readings. The other four retain an explicit
accent. Overall 4,883 fewer accents are stored explicitly.

## Reading sources

The final migration pass runs only for still unmatched entries.

* Fifteen entries now use evidence from pairs of proper names. A shared
  character at one end must have at least two different adjacent characters
  and at least two different continuations in the reading. The previous
  three-neighbor tier keeps its own IDs and runs first. This accounts for
  readings in 雅淑, 佐理 and 理弘, among others.
* Ten entries use rendaku, including 空焚 and 山極. An explicit `:v`
  operation voices the onset of a noninitial kanji component. A preceding
  closure rules it out. Digraphs, chi, tsu and fu use the corresponding
  voiced rows of the existing mora encoder. The vowel and subsequent
  morae stay intact.

The migration checks every mora of the assembled pronunciation. A match
can span a spoken join and does not establish a general standalone
reading for each character. These proposals cannot change an arbitrary
name encountered at runtime.

## Accents

The first pass uses the final mora of selected ichidan and godan
conditional bases and godan e-row imperatives as a ReLoq planner default.
It looks up the NAIST conjugation and checks that the selected head is
the written ending. The unmodified source accent remains available
through `selected_rows(..., raw=True)`.

Two statistical alternatives use the existing five-way split by spelling.
The first groups the final written character with script and the pattern
of long vowels, syllabic nasals and closures. The second uses the initial
mora, script and total mora count. Each prediction needs at least eight
other unambiguous spellings and a strict majority. All senses of the
target spelling are held out. The following measurements score the
alternatives separately on 394,671 unambiguous NAIST spelling and sound
pairs. They include no historical accents.

| Feature | Predictions | Correct | Correct if always flat | Recipes selected in dev83 |
| --- | ---: | ---: | ---: | ---: |
| Written ending and rhythm, `@h` | 279,320 | 210,064 | 79,604 | 322 |
| Initial mora, `@i` | 277,713 | 180,610 | 80,971 | 274 |

The second pass fills missing accents before statistical estimation.
It proposes a final accent for eligible verb and adjective stems,
including irrealis forms, and a flat accent for certain nominalized
continuatives and a separate さ component tagged as an adverb.
It only fills a missing value. A known zero accent is already a value.

Between dev82 and dev83, 2,074 previously unspecified slots received
proposals. Of those, 1,573 matched and 501 still require overrides.
The rules also made 871 statistical selection markers unnecessary.
In 22 groups with multiple accents on the same spelling and morae,
the generated accent switched between two alternatives. Each group
gained and lost exactly one match. Both alternatives stay in their
original positions.

## Verification

The builds used commits `796861ec1f9b8915cde79d3287350ad635d9ad14`
and `ad759943c0517116b82e8848fd3b0bdd6161b992`. Both Linux x64 builds
matched dev81 across 128,587 spellings and 2,400 sampled contexts.
There were 130,968 identical nonempty phoneme traces and 19 inputs
confirmed silent in both versions. All 672 indexed controls across
seven sample rates and 28 SSML and repetition checks passed.

For dev82 all 10,146 focused audio comparisons matched, including two
silent results. For dev83 all 16,365 matched, including six silent
results. These counts describe the tested order and engine lifetimes.
The incomplete-stem observation below explains why the input history
matters.

Both workflows passed all five jobs. The dev83 reports against the
published 2.6.2 Linux x64 and Windows x64 libraries were identical
after JSON parsing. All 4,838 checks per platform passed. As in dev81,
12 of 108 indexed audio comparisons differ from the published version.
The compatibility checks allow the previously reviewed changes.

The clean rebuild reproduced all three tables without the historical word
banks. Both migration checks reproduced the committed recipes and indexes.
The sanitized native lookup tests checked all 136,733 ordered slots and
329,223 missing or empty keys.

The focused comparison can now read the previous profile pool. This
includes changed proposals even when both builds override them. Pool
indices alone are unstable across regenerations. For dev83 the previous
index identifies 4,952 affected spellings. Comparing profiles adds 503,
for a total of 5,455 spellings. Each is synthesized alone, with の音です。
and with を使います。. The comparison checks the full PCM and both ECI
positions.

Use the [previous Linux build](https://github.com/hozosch/Reloq-C/actions/runs/50548585241)
in previous/ with the two tables from its source checkout, and the dev83
library in final/. The reference source for migration is 2.6.2.

```sh
python3 -B tools/measure_japanese_accent_sources.py --naist naist.csv
python3 -B tools/migrate_japanese_words.py --reference-source release-source --naist naist.csv --check
python3 -B tests/test_japanese_native_rebuild.py naist.csv
python3 -B tools/audit_japanese_native_sources.py --naist naist.csv
python3 -B tests/test_japanese_native_words.py --reference-source release-source --naist naist.csv --sanitize
python3 -B nvda/test_eci_japanese_252.py --previous previous/libreloq_eci.so --candidate final/libreloq_eci.so --all-words --jobs 6
PYTHONPATH=nvda:tools python3 -B - <<'PY'
from multiprocessing import Pool
from pathlib import Path
from compare_japanese_native import field_changes, compare_part
previous, current = Path('previous'), Path('final')
words = sorted(field_changes(previous / 'japanese_words.inc',
                             previous / 'reloq_japanese_naist.inc'))
assert len(words) == 5455
with Pool(6) as pool:
    results = pool.starmap(compare_part, [
        (previous / 'libreloq_eci.so', current / 'libreloq_eci.so', words[i::6])
        for i in range(6)])
assert sum(n for n, _ in results) == 16365
PY
```

## Remaining scope

The 1,068 inline readings are spread over 1,059 spellings, including 58
with both generated and inline readings. Of the 14,303 retained accents
on generated readings, 1,366 lack a proposal and 12,937 disagree with the
proposal. Spelling selection, the choice and order of readings and the
selection of accent alternatives still depend on compatibility data.
The [remaining work on issue 81](JAPANESE-ISSUE81-ENCODING.md#remaining-work-for-issue-81)
also covers other languages and the shared engine.

## Separate observation about incomplete Japanese stems

Equality of two audio buffers does not imply correct output. In a fresh
Linux x64 engine the isolated stems 扨置 and 舐め尽く were silent.
The complete verbs 扨置く and 舐め尽くす produced identical audio when
submitted as one string or as a stem and ending. After the following
sequence of prior utterances, 扨置 produced an unexpectedly long
3,921,214-byte audio buffer. The published 2.6.2 Linux x64 library,
dev81 and dev83 produced byte-identical buffers and index positions.
This behavior predates the new tables. The
[2.7.0 development branch](JAPANESE-INTEGRATION-270.md#final-incomplete-stems)
addresses the replay and tests both complete verbs. The following
diagnostic collects lengths without playing the audio.

```sh
PYTHONPATH=nvda:tools python3 -B - <<'PY'
from pathlib import Path
from compare_japanese_native import EciIndex, render, voices
with voices(Path('final/libreloq_eci.so')) as (core,):
    for w in ('打ちつづけ', '打ち付けれ', '打ち捨てれ', '打橋'):
        for tail in ('', 'の音です。', 'を使います。'):
            render(core, [EciIndex(1), w + tail, EciIndex(2)])
    for text in ('扨置', '扨置く'):
        audio, marks = render(core, [EciIndex(1), text, EciIndex(2)])
        print(text, len(audio), marks)
PY
```
