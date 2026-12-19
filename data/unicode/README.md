# Japanese character-encoding data

`JIS0208.TXT` is the Unicode Consortium's JIS X 0208 (1990) to Unicode
mapping, table version 2.0, with its 2015 header. Its canonical source is
<https://www.unicode.org/Public/MAPPINGS/OBSOLETE/EASTASIA/JIS/JIS0208.TXT>.
This snapshot is byte-for-byte identical to `ext/mbstring/tests/data/JISX0208.txt`
in the `php-8.5.11` tag of <https://github.com/php/php-src>; its Git blob is
`0a9382c276082450f0490645743f4b25a0770b5e` and its SHA-256 is
`1c571870457f19c97720631fa83ee491549a96ba1436da1296786a67d8632e87`.

The file identifies Unicode, Inc. as its copyright holder and points to the
Unicode terms of use. The Unicode License v3 and its notice are retained in
`reference-apple/behavior-0.2.82/unicode-input/LICENSE.txt` and are already
included in the project's Windows, Linux and Android packages. The mapping is
the input to `tools/generate_japanese_encoding.py`; that generator does not
read any legacy synthesizer table.

The converter separately documents a few compatibility cases observed in the
previous implementation. Replacing this character-encoding table does not
replace the Japanese dictionary, other Japanese tables or language rules.
`tests/run_reloq_japanese_encoding.py` checks reference SHA-256 digests of the
old converter's observable results for all non-NUL UCS-2 values in both
backslash modes, all accepted lead/trail-byte combinations and kana bytes.
Those digests check compatibility; they are not input to the generator.

The width-normalization helpers also use Unicode compatibility character
identities described by [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/),
with spacing dakuten/handakuten and explicit legacy interface aliases. No
former width table is an input to the implementation or converter generator.
The standalone test compares Unicode NFKC results and the separately
supplied 2.4.2 reference slice. The Japanese analyzer-specific voiced-u
compatibility case is intentionally separate from standard Unicode VU.

## Character readings

`kJapanese.txt` is the [Unicode 17.0.0 Unihan kJapanese
file](https://github.com/unicode-org/unicodetools/blob/2e3bb5013860aca6f16e24e29a46bcdd46327d28/unicodetools/data/ucd/17.0.0/Unihan/kJapanese.txt).
Git blob `a035852572ad86dbe96ccafadc1cfb57d9d74163`, SHA-256
`18238d3e59ea3aadeb478f45cdb3ee1dd2b4b61e776a7c2e976dcdab5e897362`.
The accompanying [Unicode License v3](LICENSE-Unicode.txt) is the
repository license at the same revision. A copy is also in the root NOTICE.

The offline Japanese generator uses the ordered readings at a character
or character range. It converts hiragana to katakana and can derive long
vowels, a voiced onset or a geminated boundary. No word accent is supplied
by this file. This is separate from the JIS converter and leaves its set of
accepted input characters unchanged.

## Supplemental CP932 input

The Japanese text adapter in `unicodeconvt.c` also handles IBM-extension
kanji that the standard converter replaces with a space. The table comes
from the Python standard library CP932 decoder for lead bytes FA through FC.
Encoding a character directly can choose its NEC alias, which misses the
actual index key. The generator uses the active spelling inventory to
restrict this mapping to 283 ideographs. It reads no pronunciations for the
mapping. Removing the inventory dependency is a separate task.

The adapter converts U+FFE0 and U+FFE1 to 8191 and 8192 hex respectively.
All additional mappings are confined to the Japanese text interface.
The low-level JIS conversion tests keep their original digests.

```sh
python3 -B tools/generate_japanese_extensions.py --check
python3 -B tests/test_japanese_extensions.py build/release/libreloq_eci.so build/candidate/libreloq_eci.so
```

## Additional Unihan readings and spelling variants

The following files are siblings of kJapanese.txt in the same pinned
[Unicode 17.0.0 directory](https://github.com/unicode-org/unicodetools/tree/2e3bb5013860aca6f16e24e29a46bcdd46327d28/unicodetools/data/ucd/17.0.0/Unihan)
under the same Unicode License v3. The generator verifies their SHA-256
digests before use.

| File | Git blob |
| --- | --- |
| kJapaneseOn.txt | 139216d168ff64642495957899e7b3b1dc269cdd |
| kJapaneseKun.txt | 4037ae9d4be848094df856e65b5bc6b781a59cbe |
| kTraditionalVariant.txt | 7facbc5c947eb8782231908f7f5ec42bc5c11888 |
| kSimplifiedVariant.txt | 74af90f4fb1954d74f235dc09b1cbe27d65b0b6a |

The offline matcher transcribes complete supported romanizations. It
tries short and long vowel forms, possible stems of Japanese kun readings
and noninitial voicing. A single variant edge can suggest a character
with a Japanese reading. This never changes the input spelling. Variant
relationships do not imply that readings are interchangeable in general.
Only selected whole-word matches are used.
