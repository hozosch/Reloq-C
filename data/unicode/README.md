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
