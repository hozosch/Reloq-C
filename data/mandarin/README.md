# Mandarin pronunciation and word boundaries

The default character reading comes from the first value of Unicode
15.1.0 Unihan `kMandarin`. The [snapshot](../unicode/kMandarin-15.1.txt)
contains all 20,901 rows for U+4E00 to U+9FFF in the source file,
including both values where present. The selection of that range and
the generated syllable table are independent of the ReLoq word list.

The input was the uncompressed `Unihan_Readings.txt` from the Unicode
15.1.0 [Unihan database](https://www.unicode.org/Public/15.1.0/ucd/Unihan.zip),
obtained from the installed unicode-data package. Its SHA-256 digest is
`9e994009088c3d72e3f7bef8ffa9a0e59b3fb03683865671401d3706b97d339c`.
The UTF-8 snapshot has digest
`3a63911b288fd8d2592ac85e308a265b0e4da7b3d48e44d348059152b2d771e3`.
See [the Unicode notice](../unicode/LICENSE-Unicode.txt). The separate
Unicode 17 traditional identity rules continue to constrain folded forms.

## Word list

Each line of [words.tsv](words.tsv) has two or three tab-separated fields.

1. The spelling in UTF-8, in lexicographic order, at most eight characters.
2. The decimal category code used by the grammar.
3. An optional full reading, including tone digits. This field is required
   for a non-default syllable, a neutral tone differing from the default,
   or a spelling outside the covered character range.

The word list was migrated from the
[2.7.0 input](https://github.com/hozosch/Reloq-C/blob/d402d1693b382d42a275b49edc0364129a01d129/vendor/openevv61/rom/cjk/reloq_cjk_data.inc).
It retains the prior choice of spellings, word boundaries, categories and
exception readings. These inputs still need independent sources. The
2.7.0 lower-bound search selected the first row for 鼾. The unused second
row had the same reading and a zero category and was omitted.

## Rebuilding and checking

Run `python3 tools/generate_mandarin_readings.py` from the project root.
The normal build uses the committed C includes. To verify the original
projection and migration, use separate copies of the input files.
`--check` never writes the generated files.

```sh
python3 tools/generate_mandarin_readings.py --check --unihan Unihan_Readings.txt --migrate release-source
python3 tests/test_mandarin_readings.py --reference-source release-source --image eci/libreloq_eci.so
```

Running the migration without `--check` will replace the text lexicon.
When updating a reading, edit the word list and regenerate normally.
Review any differences against the pinned comparison separately.
