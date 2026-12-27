# Japanese word index from public source data

The dev8 generator built a separate Japanese word index, pronunciation
pool and CP932 extension list from the pinned NAIST-JDIC CSV, Unicode data,
the project's kana encoder and the planner's class conventions. It had no
input for a release dictionary, selected recipes, exclusions, accent
overrides or an engine transcript. The current generator adds an optional
second public dictionary, geographic names and reviewed compound rules.
It writes only to a new directory.

The [normal build](JAPANESE-CONNECTIONS-300.md#two-kanji-compounds-in-dev7)
still uses the standard dictionary. Both builds share the rest of the
engine, including grammar, prosody, numbers and Latin handling. This
experiment isolates a source dependency for [issue 81](https://github.com/hozosch/Reloq-C/issues/81).
It does not establish a license for the rest of the synthesizer.

The [Linux trial build](#reproduction) runs generation and compilation
in a temporary tree. See the [latest comparison](#time-expressions-objects-and-noun-boundaries-after-20df79d)
for the current results.

## How entries are selected

Start with kana and kanji spellings of up to ten characters that round-trip
through the two-byte encoding. Compare all direct analyses for a spelling,
including a veto for a missing reading or unsupported class. Equal readings
must also agree in accent, word class and both connection attributes.

When analyses disagree, a common noun with a strictly lower NAIST cost
than all its competitors can supply a reading. For instance, 学校 also
occurs as a place name. An unsupported analysis with a lower or equal
cost prevents that choice. Ambiguous hiragana nouns are left to the
grammar to avoid taking the particle は from 今日はいい天気. Personal
suffixes such as さん attach to a family or given name and preserve an
internal accent on the name.

Godan verbs and adjectives can supply an inflecting stem from their
dictionary form. Two labels for the same stem, as in 使う, count as one
when spelling, class, reading and accent agree. An inflecting stem can
coexist with a noun. This lets the grammar distinguish 使います from the
standalone noun. Stems precede nouns, and the word index preserves this
order. No acoustic table or pronunciation list from the compatibility
build enters these decisions.

## Standalone kanji in dev8

When a kanji is missing or has only a stem or suffix, look for a
standalone reading. Keep existing nouns and names intact. Collect the
katakana readings in Unicode kJapanese and transcribe kJapaneseOn. Use
the same long vowel convention for both. In NAIST, count a two-kanji
noun only once per spelling and pronunciation, and only if there is
exactly one way to divide the pronunciation into those two on-readings.

A direct noun with the lowest unique cost normally supplies the reading
and accent. When competing analyses include an on-reading as the
cheapest choice, a unique leader supported by at least three compound
pronunciations can select another attested form. In the absence of a
decision, use an unambiguous Unicode on-reading or the unique compound
leader. Further fallbacks are a single kJapaneseOn form without compound
evidence, a sole native reading when no on-reading exists, and agreement
of the first usable forms in both Unicode fields. A Unicode fallback
uses a provisional first-mora accent. Ambiguity can still leave a gap.

The numeral reader handles digits. Place values and indefinite quantities
can also need a standalone entry when the engine reads a single character
in spelling mode. For example, NAIST supplies ジュー for 十. The new
pass adds 3,409 spellings and 729 further candidates to existing entries.
The stem of 集 retains its place before the new noun シュー. No specific
rule for 八代集 is needed.

## What the tests measure

The generator runs in an isolated directory containing only its declared
source files. The test compiles the planner's C lookup code against the
generated tables. Each spelling must return exactly the ordered profiles
written by the generator. A second probe runs against the standard word
index only after generation has finished.

The standalone index now has 231,155 spellings, 232,846 candidates
and 191,113 distinct profiles including the morae. All 231,155 C lookups
agree with the generated data. Each spelling counts only once below,
at its first difference. A dictionary match does not measure naturalness.

| Result for a generated spelling | dev7 | dev8 |
| --- | ---: | ---: |
| Additional spelling | 162,717 | 163,031 |
| Different number of candidates | 4,265 | 4,449 |
| Different reading in at least one ordered slot | 3,763 | 3,864 |
| Different accent | 8,492 | 11,259 |
| Different word class | 3,790 | 3,791 |
| Different connection attributes | 15,612 | 15,616 |
| All ordered slots identical | 29,107 | 29,145 |

The two dev8 dictionaries share 68,124 spellings. The other 60,463
standard spellings have no direct entry in this experiment. Missing
and additional entries can both change segmentation. The experimental
tables stay out of all installable packages.

## Listening comparison

On Linux x64 at 16 kHz, the 14 example sentences in
`tools/compare_japanese_native.py` and the forms 月見里さん。 and 小鳥遊さん。
all produced identical audio on standard dev6 and dev7. Comparing standard
dev7 with a separate build using these three experimental tables, 13 of
16 cases matched in both phonemes and PCM, including both names.
The remaining differences were pitch accents in 電車, 東京都 and ヘルプ.
This small test guided development, including the treatment of verb
stems and honorifics. It does not estimate accuracy on unseen text.

## Isolated words in dev7

The full comparison exposed an issue with partial readings. In the trial
build, a word such as まっ向 could leave the small tsu (っ) alone at the
end of the phrase list. The planner tried to join it to a nonexistent
successor and revisited the same phrase indefinitely. The grouping pass
now advances once per phrase, carrying a pending join only when another
phrase follows. The phrase tests compare 4,608 regular chains with 2.7.0
and check terminal fragments separately.

After that fix, both builds completed all 128,587 standard spellings on
Linux x64 with the default 11,025 Hz voice. Each input had ECI markers at
the start and end. The five workers each kept their two engines open for
their entire sequence. The counts below describe the first run. They
measure audio buffers and can vary with the preceding utterances.

| Output | In both indices | Only in standard index |
| --- | ---: | ---: |
| Identical, nonempty | 49,895 | 7,873 |
| Different, both nonempty | 13,544 | 43,608 |
| Empty only in trial | 1,579 | 12,069 |
| Empty only in standard | 5 | 3 |
| Empty in both | 6 | 5 |

A difference can be as small as an accent change, and a nonempty result
can omit part of a word. Three runs produced 13,648, 13,702 and 13,665
empty trial buffers for inputs spoken by the standard build. All three
runs had 57,768 identical nonempty pairs. These are observations, not
expected counts for a regression test.

The first run included 1,579 losses for spellings present in the trial
index. Of these, 1,578 also occurred as verb or adjective stems in NAIST.
Testing their 1,599 full dictionary forms gave 1,093 identical and 506
different nonempty pairs. The remaining spelling was the suffix 氏.
Of the other 12,069 losses, 9,861 had no exact spelling in the NAIST CSV.

For a smaller history check, open a fresh Japanese engine and synthesize
八代集 by itself. Open another and synthesize each spelling below as a
separate request in order, then synthesize 八代集. Keep the engine open
between requests and put an ECI index at either end of each request.

```text
全速力 全選択 全部門 全都銀 全金 全銀連 全限月 全集 全面安 全項目 全駅 兪 八ツ山 八丁ノ湯 八丈支庁 八事
```

In the trial, the final request produced 28,094 bytes in isolation and
zero bytes after this sequence. Both standard dev6 and dev7 returned the
same 23,914 bytes in both cases. In dev8, the history check runs on both
libraries before the corpus comparison.

## Repeated requests in dev8

A stem after a valid prefix could leave an empty continuation. The parser
now keeps the settled prefix and uses the existing incomplete-input path
at the end. The phrase planner initializes all three state bytes even for
a single phrase. The reader also applies pending spelling tags before
discarding the annotation queue. Otherwise a silent input could leave
the engine spelling the next English word or suppress a Japanese number.

The experimental build returns 23,804 bytes for 八代集 in isolation, after
八丈支庁 and 八事, after the 16 inputs above and after their reverse.
The reading includes the final シュー. The phrase boundary and pitch still
differ from the 23,914-byte standard result. Both forms with さん still
match the standard audio. The same 13 of 16 sentence comparisons match.

## Isolated words in dev8

On Linux x64, five workers synthesized the 128,587 standard spellings
in sorted order at 11,025 Hz with ECI indices around each input. To
isolate the dictionary change, both experimental builds used the dev8
planner. The comparison uses the standard audio as a reference. A
nonempty result alone does not establish a correct or complete reading.

| Audio versus standard | dev7 word tables in trial | dev8 word tables in trial |
| --- | ---: | ---: |
| Identical, nonempty | 57,833 | 62,782 |
| Different, both nonempty | 57,415 | 65,474 |
| Empty only in trial | 13,320 | 312 |
| Empty only in standard | 8 | 17 |
| Empty in both | 11 | 2 |

Of 13,008 restored outputs, 3,000 match the reference audio exactly.
Another 2,034 previously different outputs now match, while 85 former
matches changed, including 何で. No previously spoken input became
silent. Of the 312 remaining losses, 281 are single characters. The
other 31 include incomplete stems. Partial pronunciations and changes
in word division, readings and pitch still need review before a switch.

Repeating the dev8 trial in reverse order gave the same sample lengths
and PCM digests for every spelling. Both runs had 128,273 nonempty
outputs and 314 silent ones. Two of the latter were also silent in the
standard build. All start and end indices matched the buffer boundaries.

## Comparing readings with 2.7.0 after dev8

Keep the 2.7.0 sounds, grouping and pitch in the standard build unless
there is specific evidence for a more appropriate pronunciation in
context. A second accepted variant alone does not justify a change.
The new tables remain experimental. The release library is a test
reference only. The generator never reads it, its outputs or the
standard index.

The standalone generator now accepts kanji adverbs such as 何で and
何でも. It can keep several name roles when all NAIST entries agree on
the pronunciation and accent. A lower-cost stem keeps its priority,
followed by other unambiguous conjugation classes and finally the noun.
For example, 会す and 会う need different stems for 会. This restores
the verb reading in 高梨さんに会いました。 while keeping the standalone
noun. New name candidates cannot take the honorific in お米 or match
a short name ending in an administrative suffix such as 野市 within 上野市.

Six reviewed compounds use independently attested spellings and readings.
Their components must match the pinned NAIST noun entries. The planner
uses the NAIST C3 connection for [三代集](https://kotobank.jp/word/三代集-70993),
[八代集](https://kotobank.jp/word/八代集-114801),
[上野市](https://kotobank.jp/word/上野市-438702),
[中野市](https://kotobank.jp/word/中野市-107793) and
[東京都](https://kotobank.jp/word/東京都-103308).
The downstep moves back one mora for the second half of ダイ or a
long vowel. [下水管](https://kotobank.jp/word/下水管-490083) uses the C4
flat pattern. See the [compound accent rules](https://www.gavo.t.u-tokyo.ac.jp/~mine/japanese/media2009/2009-12-08.pdf#page=36)
and [Tokyo University of Foreign Studies on morae and accent](https://www.coelang.tufs.ac.jp/mt/ja/pmod/practical/03-01-01.php).
These accents are predictions from the components.

### Optional second source

The optional UniDic input supplies missing multicharacter nouns containing
kanji. All analyses must agree on noun type, pronunciation and a single
accent. If NAIST lists the spelling, a matching analysis must also support
the choice, including the name role. This distinguishes 相沢 as a surname
from a place-only analysis of 三代. Either source can veto an uncertain
addition. No new runtime or network dependency is required.

Two separately reviewed cases can change only the accent of an existing
single analysis. For 電車, UniDic lists both 0 and 1. Keep the attested
first-mora downstep. For 高梨, the place and surname both have accent 2
in UniDic. The generator checks the noun type, encoded pronunciation and
accent evidence before changing either entry. A difference in the
reading or the absence of the requested accent blocks the change.

| Standalone inputs | Spellings | Ordered candidates | Distinct profiles | Inline candidates |
| --- | ---: | ---: | ---: | ---: |
| NAIST and Unicode | 234,523 | 239,103 | 195,757 | 520 |
| With UniDic | 308,861 | 313,441 | 241,872 | 24,279 |

Each mora length has 60,690 available shared identifiers. The most
frequent profiles take priority and the rest use the existing inline
record format. Neither path uses partial overrides. The isolated test
checks all decoded records in order, including inline entries.

### Separate sounds, pitch and phrase boundaries

The new comparison runs against the released Linux x64 2.7.0 library
using the standard index only to enumerate spellings. Of 128,587 entries,
exclude six overlong records unsafe in the old decoder, 19 incomplete
or silent inputs, 326 spellings with extension kanji and two unsupported
currency symbols. This also excludes partially decoded inputs. Earlier
comparisons using the dev8 library as reference have a different scope.

| Result for 128,234 spellings | Standard dev8 | Standalone dev8 | New standalone with UniDic |
| --- | ---: | ---: | ---: |
| Same speech plan | 128,216 | 62,735 | 69,827 |
| Only pitch differs | 0 | 23,286 | 23,354 |
| Same sounds, different grouping, possibly also pitch | 0 | 4,365 | 4,393 |
| Different sound sequence | 18 | 37,581 | 30,404 |
| Silent | 0 | 265 | 254 |
| Audio without a phoneme trace | 0 | 2 | 2 |

The standard differences are the 17 reviewed katakana revisions and
the previously approved long vowel in full-width ｇｒｏｗｎ－ｕｐ. The
native migration tests separately check the 17 revised sequences.
The development workflow rejects further differences, including
pitch-only changes. The standard and supplemental dictionaries share
the rest of the speech engine.

The experiment at `a7f6478` restores 7,298 full matches and loses 206, a net
gain of 7,092. Of the 206, 126 differ only in pitch, 7 in grouping
and 73 in sounds. The experiment also changes 401 previously matching
sound sequences if prior pitch and grouping differences are ignored.
Two symbols, ♀ and ♂, produce audio but no trial phoneme trace.
Treat these separately from silence. None of these counts establishes
the linguistic correctness of a reading.

The listening check compares PCM and index positions as well as speech
plans at 11,025, 16,000 and 48,000 Hz. The standard build matches all
28 selected cases. The new trial matches 25 at each rate. ヘルプ and
ヘルプを表示します。 still differ in accent, and お米 has an additional
phrase boundary. The eight isolated examples 何で, 快便, 相沢, 電車,
高梨さん, 上野市, 八代集 and 下水管 now match 2.7.0 byte for byte.

## Overlapping compounds and place names at 565ea13

For the optional UniDic build, an added two-kanji noun can overlap the
last kanji of an existing noun and a productive suffix. For example, 約書
can take 約 out of 契約書. Mark established heads and supplementary tails
in the two unused high bits of the child and span length fields. At the end
of a kanji run, suppress just the overlapping candidate when a marked head
exists. Separate occurrences of the tail and longer words remain available.
The standard index and the NAIST-only build set neither bit and do not
compile this selection rule.

The optional `--postal` source is Japan Post's
[KEN_ALL data](https://www.post.japanpost.jp/zipcode/dl/readme.html).
Use the original CP932 [snapshot](https://github.com/tranvansang/jp-postal/blob/1040ec38ec5ca38d306bba56f1f1ab861b379e5b/KEN_ALL.CSV).
The generator verifies its SHA-256 digest before parsing. It reads
municipalities and districts, splitting 郡 only where both the written
form and kana have a unique boundary. A competing locality can veto a
reading. Localities alone never supply a word. 三島郡 and 三宅町 remain
unresolved. Existing entries have priority. A postal entry cannot start
inside another kanji name except after an administrative suffix, so
小野田市 remains intact and 北海道帯広市 can still contain 帯広市.

The postal source supplies kana. Pitch is estimated separately using
NAIST geographical suffix connections. Preserve vowel sequences from a
matching place stem where possible. Defer 姫路市, 御坊市, 敦賀市 and 豊中市
while the case for changing their flat readings remains unclear.
No postcodes enter the generated tables. Both supplements are optional
offline inputs. The standard build continues to use its original index.

| Independent inputs | Spellings | Candidates | Distinct profiles | Inline candidates |
| --- | ---: | ---: | ---: | ---: |
| NAIST, Unicode and Japan Post | 237,326 | 241,906 | 198,533 | 897 |
| NAIST, Unicode, UniDic and Japan Post | 311,659 | 316,239 | 244,642 | 24,655 |

The combined trial adds 2,798 spellings to the UniDic experiment.
The isolated generator and the C decoder agree on every candidate,
including its class, connection attributes, pitch and morae.

| Against 2.7.0, same 128,234 spellings | Earlier UniDic trial at a7f6478 | Combined trial |
| --- | ---: | ---: |
| Identical plan | 69,827 | 71,016 |
| Pitch only | 23,354 | 22,666 |
| Grouping, with or without pitch | 4,393 | 4,386 |
| Different sound sequence | 30,404 | 29,910 |
| Silent | 254 | 254 |
| Audio without a phoneme trace | 2 | 2 |

The new boundaries restore 42 complete matches and the place names
restore another 1,147. No previous full match is lost. Ignoring pitch
and grouping, 501 sound sequences return to the reference. Seven leave
it. For these seven, Japan Post supports a different reading of the
municipality. Other uses of the same spelling can still be ambiguous.

| Place | Reading in 2.7.0 | Municipality in the postal source |
| --- | --- | --- |
| 大和村 | ダイワムラ | ヤマトソン |
| 川上村 | カワウエムラ | カワカミムラ |
| 玄海町 | ゲンカイマチ | ゲンカイチョウ |
| 西桂町 | ニシカツラマチ | ニシカツラチョウ |
| 豊浦町 | トヨウラマチ | トヨウラチョウ |
| 鮫川村 | サメカワムラ | サメガワムラ |
| 鮭川村 | サケカワムラ | サケガワムラ |

At `565ea13`, the expanded 43-example check compares the plan, PCM and index positions
at 11,025, 16,000 and 48,000 Hz. The standard build matches all 43 at each
rate. The combined trial matches 34. For example, 契約書 matches when
spoken alone, but 契約書を読みます。 still differs in pitch. The trial also
retains a pitch difference for 七飯町. Its 町 now sounds like チョー.
The trial is still unsuitable for replacing the standard dictionary.

## Ichidan verbs

The NAIST rows for 食べ in 食べない and 食べます share a spelling, reading and
accent. The generator previously lost the stem because the planner could
encode only one of the two grammatical forms individually. Recover the
existing verb profile when both rows agree and there is no competing
analysis. Require a kanji, a final i- or e-row kana and a dictionary form
ending in る. This excludes する and ずる entries that share the 一段 label.
Keep existing entries and defer 言いつけ and 言い付け because the initial
vowels can separate after お.

In the UniDic experiment, use the attested verb accents for 振り当て,
立てかけ, 縫い上げ, 読み上げ and 塞き止め. Check the pronunciation, verb
class and accent evidence before changing the pitch. A noun with the same
spelling cannot supply a verb accent. For example, UniDic gives both 0
and 4 for the verb 読み上げ. The flat choice also restores 読み上げる.

| Inputs after adding 1,993 stems | Spellings | Candidates | Distinct profiles | Inline candidates |
| --- | ---: | ---: | ---: | ---: |
| NAIST and Unicode | 236,516 | 241,096 | 196,799 | 997 |
| With Japan Post | 239,319 | 243,899 | 199,575 | 1,374 |
| With UniDic | 310,854 | 315,434 | 242,916 | 24,758 |
| With both | 313,652 | 318,232 | 245,686 | 25,134 |

| Against 2.7.0 | Before the stems (565ea13) | With the stems |
| --- | ---: | ---: |
| Identical plan | 71,016 | 71,803 |
| Pitch only | 22,666 | 22,851 |
| Grouping, with or without pitch | 4,386 | 4,270 |
| Different sound sequence | 29,910 | 29,061 |
| Silent | 254 | 247 |
| Audio without a phoneme trace | 2 | 2 |

The additional 787 exact matches include 565 changes in sound sequence,
207 in grouping, nine in pitch and six previously silent inputs. No
previously identical plan or sound sequence was lost in this step.
Of the 22,851 differences in pitch alone, 148 previously had different
sounds. The seventh previously silent input, the fragment 噎せ返, is
now audible but differs from the reference.

The final trial retains all 69,827 complete matches from `a7f6478` and
adds 1,976. Its seven new sound differences on previously matching sound
sequences are the geographic readings above. There are still 29,061
different sound sequences in the whole comparison. Keep this generator
separate from the production dictionary.

The 60 listening cases now include the isolated stem, finite forms and
connected speech. At each of the three rates, the standard build matches
60/60 and the combined trial matches 49/60, including ご飯を食べます。,
読み上げる。 and 聞こえる。 Of the remaining eleven cases, six differ in
pitch only, three in grouping and two in their municipal readings.
A broader experiment picking a default on-reading for ambiguous single
characters changed the sounds in 惹き付け and 蒔絵師. It is excluded.

## Reading isolated characters and inflected verbs after 95ba274

The experimental generator now distinguishes a character spoken on its
own from the same character inside a word. When the compound evidence is
inconclusive, it selects the first on-reading in the Unicode kJapaneseOn
order that also occurs in kJapanese. Order is a deterministic tie break.
It does not establish a preferred reading for an unknown word or name.
The fallback has no internal downstep. An unrestricted fallback changed
the readings of 惹き付け and 蒔絵師 in the earlier experiment.

The trial also includes individual readings for eight uncommon characters.
The choices follow [喰](https://www.kanjipedia.jp/kanji/0001719300),
[岾](https://kanji.jitenon.jp/kanjil/5995),
[椢](https://kanji.jitenon.jp/kanjil/5685),
[蟐](https://ja.wiktionary.org/wiki/%E8%9F%90),
[襾](https://kanji.jitenon.jp/kanjim/6034),
[駲](https://kanji.jitenon.jp/kanjil/5698),
[鵈](https://kanji.jitenon.jp/kanjil/5695) and
[閠](https://kanjitisiki.com/jis2/2-3/904.html).
For symbols the generator uses ReLoq's notation names and NAIST entries.
For a clipped verb like 捩じ込 it takes the reading of the full verb
捩じ込む in NAIST and removes the ending. The spelling 捌口 uses the
reading of はけ口. 塞止 uses the two on-readings ソク and シ.
These choices only apply when the spelling covers the entire input.
They do not change punctuation handling inside a sentence.

The NAIST analysis of an independent verb may coexist with a dependent
verb or a noun. For example, 冷め has an independent reading サメ.
For 窶れ the conditional of the shorter written form has an extra レ.
Keep the agreed stem of 窶れる. Where a noun already exists, preserve
its pitch when spoken alone or before a particle. Offer the extra stem
only before a possible inflection. This restores 調べます while keeping
調べを聞く. UniDic supplies the flat alternative for the verbs 受け入れ,
受け付け and 受付け. It also supplies accent 1 for the surname 蒔田.

Class 20 moves the downstep one mora earlier when speaking the bare
conditional form. A penultimate downstep on 食べれ therefore needs a
final position in its input profile. Retain the source positions for
flat forms, short bases such as 出れ and the reviewed earlier accents
in 打ち明けれ, 湛えれ and 育てれ.

The generator uses two private word classes only in the trial index.
The C lookup converts them to noun (0) or verb (20) for eligible input
and skips the individual candidate otherwise. All other candidates and
longer spellings remain available. The standard tables define neither
marker. The standalone C probe checks the two boundaries and decodes
every candidate with address and undefined behavior sanitizers.

| Inputs | Spellings | Candidates | Distinct profiles | Inline candidates |
| --- | ---: | ---: | ---: | ---: |
| NAIST and Unicode | 236,873 | 241,880 | 197,405 | 1,215 |
| With Japan Post | 239,676 | 244,683 | 200,181 | 1,592 |
| With UniDic | 311,211 | 316,218 | 243,508 | 24,967 |
| With both | 314,009 | 319,016 | 246,278 | 25,343 |

The Linux x64 comparison used a build of 2.7.0 at `d402d169` and the
two combined trials. The unchanged standard index matches 128,216
plans and keeps the 18 previously reviewed differences.

| Result for 128,234 spellings against 2.7.0 | Trial at 95ba274 | New trial |
| --- | ---: | ---: |
| Identical | 71,803 | 72,795 |
| Accent only | 22,851 | 22,141 |
| Grouping with or without accent | 4,270 | 4,361 |
| Different sounds | 29,061 | 28,937 |
| Silent | 247 | 0 |
| Audio without a phoneme trace | 2 | 0 |

993 additional plans match in full. One earlier full match and one
earlier accent-only difference changed their sounds. The changes are
intentional. The fragment 涸れかか starts with
[カレ](https://www.kanjipedia.jp/kotoba/0002061400) and 縺れ込 with
[モツレ](https://www.kanjipedia.jp/kotoba/0007314000).
For both full verbs 涸れかかる and 縺れ込む the plans now match 2.7.0.

A separate render of every comparable input produced nonzero PCM with
the expected start and end indices. All 247 previously silent inputs
also passed in forward and reverse order at 11,025, 16,000 and 48,000 Hz.
141 of those now have the complete 2.7.0 plan and 106 have different
sounds. Both ♀ and ♂ now have a matching plan. A nonzero buffer only
confirms that speech was produced. It cannot certify the reading.

At each of the same three rates the standard build matches the reference
in all 103 listening cases. The earlier trial matches 54, and the new
trial matches 89. Eight remaining cases differ in pitch alone, four in
grouping and two in their municipal readings. Keep this experiment
separate from the production dictionary.

## Shared noun and verb stems at `c4c0a89`

A word such as 植え付け has a noun reading and an inflected verb
reading. NAIST gives the verb stem a flat accent and places a downstep
on ケ in the full form 植え付ける. In the combined trial, prefer the
accent of the full verb when UniDic gives exactly that accent for both
the stem and the full verb. Check both readings, keep the noun intact
and leave ambiguous cases to the existing rules. The separately
reviewed UniDic choices include flat 受けいれ and 受入れ and accent 4
for 書きつけ. In 人馴れる both sources support accent 4 even though
2.7.0 uses a flat reading.

The comparison uses 405 spellings. 402 have an additional candidate
before an ending. For いい過ぎ and 言いすぎ the grammar keeps both initial
vowels separate, while 言い過ぎ keeps a long vowel. In 焼け出される
the grammar keeps the downstep on レ. In all three exceptional cases
the noun stays in the index.

For each spelling, compare six following particles and eight inflections.
These are mechanical probes of the boundary, so some combinations
are unlikely in running text. All 2,430 particle cases have the same
plan as the previous combined trial at `95ba274`. All 5,670 inputs
produced nonzero audio with the expected start and end indices.

| Verb plans against 2.7.0 | At 95ba274 | At 2a3f94f | New trial |
| --- | ---: | ---: | ---: |
| Identical | 214 | 1,840 | 2,024 |
| Accent only | 78 | 472 | 331 |
| Grouping with or without accent | 1,885 | 403 | 376 |
| Different sounds | 1,063 | 525 | 509 |

Of the 214 previous matches, 147 still match, 58 differ in grouping
with or without an accent change and nine differ in sound. Five forms
now use the voiced reading in
[義務付ける](https://kotobank.jp/word/%E7%BE%A9%E5%8B%99%E4%BB%98%E3%81%91%E3%82%8B-475797).
One uses the stem ツミタテ in
[積立てられる](https://kotobank.jp/word/%E7%A9%8D%E7%AB%8B%E3%81%A6%E3%82%8B-572497).
The other three have a long ヨー for the volitional ending よう
in ぶっ続けよう, 仰せよう and 取りとめよう.

## Compound verbs and names in context

The combined experiment now has 321,956 spellings and 331,275 candidates.
It still uses only the pinned public inputs and the project's kana encoder.
The normal build does not enable these candidates.

### Forming a verb

The generator collects independent continuative forms (連用形) from
NAIST. It skips competing readings such as オリ and フリ for 降り.
The 12,193 additional records carry a reading and two sets of permissions,
one for isolated stems and one for inflected words. These records cannot
produce a word on their own. At lookup time the engine can join one with
続ける, 始める, 終える, 損ねる, 終わる, 直す or 尽くす. The kana forms
つづける, はじめる and つくす have their own spellings in NAIST. An
existing lexical compound takes precedence. The ten-character and
fifteen-mora limits still apply to the entire candidate.

A short input such as 読み続けれ may include the final レ in the candidate.
In 読み続ければ the grammar handles the inflection. The bare character 直
does not suffice for 直す. The two forms of 書き also need different
treatment. The independent カキ comes from the regular verb 書く in
書き始めました, while メモ書き and お触れ書き retain the voiced ガキ.
The masks and pitch patterns are conservative heuristics. The generator
never reads a comparison result or a 2.7.0 library.

### Restricting ambiguous names

When a spelling has no ordinary entry, the optional UniDic supplement
can use a reading supported by both dictionaries for the same name role
and accent. All analyses must be proper names. A competing pronunciation
less than 1,500 cost units above the preferred NAIST entry vetoes the
choice. This margin is specific to the pinned data.

Of 66 spellings, 22 are eligible only in isolation (including 渋谷),
23 only as a surname before さん (including 中川), and 21 in either
context (including 岡田). An isolated reading requires agreement across
UniDic pronunciations. Both sources must agree on the surname reading
before さん. A preceding kanji, a continuation such as さんぽ or an
administrative suffix can block the match. The name lookup leaves 三次
alone and keeps the separate rules for 月見里 and 小鳥遊.

### Comparison with 2.7.0

| Input set | Count | Exact at `c4c0a89` | Exact now | Differing sounds before | Differing sounds now |
| --- | ---: | ---: | ---: | ---: | ---: |
| Comparable dictionary spellings | 128,234 | 72,795 | 73,432 | 28,937 | 28,759 |
| Inflected compound probes | 2,184 | 1,138 | 1,665 | 320 | 151 |
| Short inputs ending in れ or せ | 390 | 167 | 236 | 64 | 46 |
| Phrase and spelling controls | 1,441 | 701 | 1,099 | 229 | 112 |

Exact means that the sounds, accent and grouping agree. All earlier
exact matches and all previously matching sound sequences survived in
each set. Of the 637 additional exact dictionary plans, 133 previously
differed in sounds, 433 in grouping with or without pitch and 71 in
pitch alone. The remaining 54,802 differences include 22,083 in pitch
alone and 3,960 in grouping with or without pitch. The sets overlap.
They are mechanical comparisons and do not estimate accuracy on prose.

Grouping can change where only pitch differed before. In particular,
2.7.0 separates 取りつく and す in 取りつくす. The trial follows the
single verb [取り尽くす](https://www.japandict.com/%E5%8F%96%E3%82%8A%E5%B0%BD%E3%81%8F%E3%81%99).
For all six tested endings, its 16 kHz audio matches the corresponding
kanji spelling in 2.7.0. In 立ちつづければ the downstep now matches
2.7.0 while the trial groups the two verbs together.

The earlier 2,430 particle and 3,240 inflection plans are unchanged from
`c4c0a89`. All 128,234 spellings, all 4,015 new probes and all 5,670
earlier forms produced nonzero audio with correct index positions.
The four combinations of optional sources also passed the full C lookup
test under AddressSanitizer and UndefinedBehaviorSanitizer.

At 11,025, 16,000 and 48,000 Hz, the standard build matches the 103
listening examples byte for byte and the combined trial matches 89, as
before.

## Administrative names and local context after `0fa5e9c`

The optional `--areas` supplement reads dated records for current and
former municipalities, districts, wards and prefectures from the
[Statistical LOD of Japan area codes](https://data.e-stat.go.jp/lodw/en/rdfschema/downloadfile).
The input is [StandardAreaCode.ttl](https://data.e-stat.go.jp/lodw/download/rdfschema/StandardAreaCode.ttl)
with SHA-256 `13897ade73da6a64ef15c41969bd48d7bd9a9e1aeb4a44ec8801219745bdd319`.
Keep the source bytes unchanged. The reader only accepts this serialization.
See NOTICE for attribution and the CC BY 4.0 terms. No network request or
Turtle parser is needed during synthesis.

Each name starts with a Japanese label and its corresponding kana.
All dates count as evidence. A newer record cannot silently erase
an older pronunciation. Japan Post supplies a second check for conflicting
localities, so this supplement needs `--postal`. A locality by itself
cannot add a reading. The generator skips existing entries and names
shorter than three characters.

A single spoken form can apply without a qualifier if no locality
contradicts it. Where two readings compete, keep the earlier analysis
unless the immediately preceding prefecture or district makes the
choice unique. The parent stays a separate word. The match is local to
one request. The generator also reserves five former administrative
readings for a specific parent and defers seven names with established
flat accents.

| Input | End of the reading in the trial |
| --- | --- |
| 大阪府三島郡 | ミシマグン |
| 新潟県三島郡 | サントーグン |
| 茨城県結城郡八千代町 | ヤチヨマチ |
| 兵庫県多可郡八千代町 | ヤチヨチョー |
| 三島郡, 八千代町, 三宅町 without a qualifier | Unchanged from the preceding trial |

The source supplies kana. ReLoq chooses spoken vowel lengths using
matching NAIST stems and estimates accent separately. In particular,
a three-mora stem before チョー and a stem before ムラ normally use a flat
connection here. The original source has no pitch labels. The generator
also combines certain stems with existing NAIST nouns such as 県立,
県警 and 市立. This keeps the reading of 市立 in 京都市立小学校 and allows
立山町 to start its own word in 富山県立山町.

| Inputs in addition to NAIST and Unicode | Spellings | Candidates | Inline candidates |
| --- | ---: | ---: | ---: |
| Japan Post and e-Stat | 250,425 | 260,655 | 5,221 |
| UniDic and Japan Post | 321,956 | 331,275 | 27,287 |
| UniDic, Japan Post and e-Stat | 324,759 | 334,895 | 28,866 |

The full trial adds 1,809 unqualified names, 522 spellings with 1,339
contextual readings and 472 institutional compounds. The 403 different
prefixes are stored once. The C lookup checks their lengths and restores
ordinary place attributes before giving the reading to the planner.

### Measured changes

| 128,234 spellings against 2.7.0 | At `0fa5e9c` | With e-Stat |
| --- | ---: | ---: |
| Identical sound sequence, pitch and grouping | 73,432 | 74,593 |
| Pitch only | 22,083 | 21,584 |
| Grouping, with or without pitch | 3,960 | 3,948 |
| Different sound sequence | 28,759 | 28,109 |

All previous exact matches and previously matching sound sequences
survive. Of 1,161 new complete matches, 579 previously differed in
sounds, 570 in accent and 12 in grouping. Another 71 recover the sound
sequence with an accent difference. These counts measure agreement
on individual spellings. They do not measure intelligibility, and a
disagreement can be intentional. For example, 2.7.0 reads 茨城県 as
イバラギケン. The trial follows the [prefecture's own
reading](https://www.pref.ibaraki.jp/bugai/koho/kenmin/hibari/hibari-site/hibari202511kodomo/tokusyu03.html),
イバラキケン.

Both new input combinations passed the isolated C lookup check with
AddressSanitizer and UndefinedBehaviorSanitizer. All 3,620 additional
candidates were exercised as requests with their required prefixes.
Each request returned nonzero audio with valid indices. All 522 bare
spellings retained their prior plans. The 5,670 earlier noun and verb
forms and 4,015 compound probes retained their plans and passed the
audio check.

At 11,025, 16,000 and 48,000 Hz, 90 of 103 listening examples now
match 2.7.0 in plan, audio bytes and indices. The only change from
the preceding trial is the restored accent of 小野田市. The separate
area test covers 16 context readings, 14 controls and seven restored
recordings at each rate. The default word index is unchanged.

## Compound nouns and polite forms after `2f998db`

The direct index can now offer one noun made from an existing stem and
one affix. The generator verifies three prefixes, 22 suffixes and three
alternative readings against prefix and suffix records in the pinned
NAIST CSV. For 量 it normalizes リョウ to リョー. A standalone reading
alone cannot authorize an affix. Generation fails if any required
reading is missing. The resulting C declarations add 1,130 bytes of
source to the generated index. The full trial still has 324,759
spellings and 334,895 candidates on disk.

The lookup first checks the complete spelling. For a shorter match
it can propose a compound at the start of the input or after a
particle. It checks the following boundary and leaves any particle
for the grammar. Each proposal fits the existing limits of ten input
characters and fifteen morae. It cannot call the planner again or
extend another generated compound.

* In 注射器, 器 supplies キ. A competing noun such as 食器 in 洋食器
  keeps its doubled consonant. A role such as 管理者 takes シャ, while
  頑固者 takes モノ. The choice of accent depends on the suffix, the
  final sounds of the stem and a small set of lexical rules.
* お and ご can join a noun. お can also precede a verb in its
  continuative form, as in お読みください. In お言いつけ and お言い付け
  the two イ morae stay separate. The verb itself keeps its own reading.
* Single-kanji uses of お are limited to selected everyday nouns.
  お米 uses コメ. In お側が the complete entry お側 takes precedence
  over the unrelated noun 側が. In 措置費の the final accent of 措置費
  is audible before the particle, so the existing analysis stays in use.

These choices are rules for the trial. The released word list and
phoneme traces are used only for evaluation. The normal index does
not enable the compound lookup.

### Comparison with 2.7.0

| 128,234 spellings | At `2f998db` | With compound nouns |
| --- | ---: | ---: |
| Identical sounds, accent and grouping | 74,593 | 76,453 |
| Accent only | 21,584 | 21,145 |
| Grouping, with or without accent | 3,948 | 3,258 |
| Different sound sequence | 28,109 | 27,378 |

The 1,860 new complete matches include 601 sound changes, 706 accent
changes and 553 grouping changes. A further 130 entries recover the
sound sequence with some difference in prosody. Every prior complete
match and every previously matching sound sequence survives. All
128,234 requests produced nonzero audio with valid ECI positions.

The fixed noun suite compares 1,875 requests, including isolated words,
particles, polite requests, sentences and unrelated controls. Complete
matches increased from 574 to 1,497. Sound differences fell from 517 to
121. All 1,875 speech buffers passed the audio and position check.
The 5,670 earlier noun and verb forms and 2,574 compound verbs and
fragments retained their plans. Among 1,441 earlier context probes,
only お触れ書き changed, restoring the accent heard in 2.7.0.

A separate check took the 2,310 spellings whose plans changed between
trials. For each spelling X it compared Xを, Xです。, Xがある。 and
このXの against 2.7.0. Across these 9,240 probes, 7,410 additional plans
matched completely. No previous exact match or matching sequence of
sounds was lost. One limitation remains before がある. In 54 probes
the previous difference was confined to accent and the new phrasing
also differs. These include 45 forms in 剤, six in 線, two in 台 and
お茶碗. The available stem accents do not reliably predict which forms
should carry an accent in this context.

At 11,025, 16,000 and 48,000 Hz, 93 of the 103 listening examples
match 2.7.0 in plan, PCM and ECI positions. The three restored examples
are お米, お言いつけ and お言い付け. The dedicated speech test checks
25 restored requests and 19 controls at each rate. The default library
retains all 103 matches at each rate.

## Additional productive nouns after `e156ea3`

The direct index now checks five more prefixes and 24 more suffixes
against the pinned NAIST input. The table stores separate readings and
accent patterns for ambiguous endings. For example, 申立人 takes ニン,
宇宙人 takes ジン, 浦安橋 takes バシ and 鉄道橋 takes キョー. A complete
dictionary entry still wins. The composer checks for competing nouns
such as 物語 before treating the last kanji as a suffix. It can also
leave the earlier analysis in place for ambiguous roots such as 最高
before 値. The generator needs no reference speech or extracted plans.
These rules remain confined to the source-built trial.

| 128,234 spellings against 2.7.0 | At `e156ea3` | Extended trial |
| --- | ---: | ---: |
| Identical sounds, accent and grouping | 76,453 | 77,132 |
| Accent only | 21,145 | 20,941 |
| Grouping, with or without accent | 3,258 | 3,258 |
| Different sound sequence | 27,378 | 26,903 |

Of the 771 changed plans, 415 recovered both the sound sequence and
prosody, and 264 recovered the accent. Another 60 recovered the sound
sequence with an accent difference. The remaining 32 still differ from
the reference, 19 in accent and 13 in sound. The latter include 未発足,
甲板員 and 礼拝室. They need a separate reading review. All previous
complete matches and matching sound sequences survived. All 128,234
requests produced nonzero audio with valid indices.

The new `--changed-contexts` check uses only the spellings that differ
between consecutive trials. For the 771 above it tested 3,084 phrases,
covering Xを, Xです。, Xがある。 and このXの. Of these, 2,698 matched
2.7.0 completely. No previous complete match or matching sequence of
sounds was lost. お茶碗がある。 now matches including the accent and
grouping. The 53 earlier grouping cases in 剤, 線 and 台 remain open.

The fixed 1,875 noun requests gained nine complete matches, reaching
1,506. All 5,670 earlier noun and verb forms and 2,574 verb compounds
and fragments retained their plans. The dedicated speech test against
`2f998db` now covers 53 restored forms and 26 unchanged controls,
checking PCM, plans and indices at 11,025, 16,000 and 48,000 Hz.
The trial still matches 93 of the 103 listening examples at each rate.
The default build matches all 103.

## Time expressions, objects and noun boundaries after `20df79d`

The source-built trial adds 24 endings and eight alternate suffix
readings. The generator verifies each one as an actual suffix in NAIST.
For eight stems, the following kanji can select a different reading
from the same source. The key includes both the exact stem and the
suffix. A spelling already covered by the dictionary still takes
priority over composition.

| Input | Trial reading | Reason |
| --- | --- | --- |
| 検索中 | ケンサクチュー | Activity in progress |
| 身体中 | カラダジュー | Extent, with a different reading of 身体 |
| 免許証 | メンキョショー | A document |
| 貯金箱 | チョキンバコ | Voiced 箱 |
| 明日頃 | アスゴロ | Time expression. 明日 alone retains アシタ |
| 明後日頃 | アサッテゴロ | The stem retains the doubled consonant |
| この内容物の | コノ ナイヨーブツノ | 内 starts 内容物 |

The C lookup checks word boundaries and competing senses. For example,
the rule for clothes leaves 当日着 alone, and 力学 in 動力学 blocks a
split after 動力. The synthetic candidate still covers at most ten
written characters and fifteen morae. It never writes to the stem entry.

A longer entry such as この内 can consume the first kanji of a noun.
Before a supported compound the lookup now offers この, その, あの or
どの as an adnominal. The generator takes the pronunciation and accent
from the 連体詞 entry in NAIST. Using the grammatical class matters
even when the displayed plan agrees. Rendering この内容物の as separate
kana followed by the noun added 408 ms at 16 kHz. With the adnominal
the entire buffer and both ECI index positions agree with 2.7.0.
The standalone この先 and この前 keep their previous analyses.

| 128,234 spellings against 2.7.0 | At `20df79d` | With these rules |
| --- | ---: | ---: |
| Identical sounds, accent and grouping | 77,132 | 77,783 |
| Accent only | 20,941 | 20,796 |
| Grouping, with or without accent | 3,258 | 3,258 |
| Different sound sequence | 26,903 | 26,397 |

All 651 changed spellings recovered the full reference plan. Of those,
506 previously differed in their sound sequence and 145 in accent alone.
The comparison covers a dictionary inventory. It does not estimate
frequency in running text or establish the preferred reading of an
ambiguous name.

All 128,234 trial requests produced nonzero audio with valid indices.
The 651 changed spellings also matched the reference PCM and indices
at 16 kHz. With `--changed-contexts --check-audio` the comparison now
checks samples for these words and their four phrases, in addition to
checking that each candidate speaks. It reports audio differences
separately from changes to the phoneme plans.

Of the 2,604 phrases, 2,602 matched in sounds, accent and grouping.
Both remaining phrases recovered the right sounds. The trial accents
です in 割烹着です。 and connects が to ある in 割烹着がある。 where the
reference separates the phrases. These were also the only two
differences in the 2,604 comparisons of audio and index positions at
16 kHz.

The new `--noun-boundaries` test combines potential overlaps with longer
kanji spellings and checks the short expressions separately. In 2,225
probes, complete matches rose from 258 to 416. Another 16 recovered
the sound sequence with a different accent. All prior complete matches
and matching sound sequences survived. These constructed sequences
exercise boundaries and include combinations unlikely in ordinary text.

The dedicated speech test against `2f998db` now checks 88 restored forms
and 40 unchanged controls at 11,025, 16,000 and 48,000 Hz. It compares
the plan, PCM and ECI indices for every utterance.

## Reproduction

Use the [pinned source](JAPANESE-ISSUE81-ENCODING.md) and run these
commands from the project root. The test needs Python, a C compiler and
the address and undefined behavior sanitizers on Linux.

```sh
python3 -B tests/test_japanese_base.py ../naist.csv
python3 -B tools/generate_japanese_base.py ../naist.csv --output-dir ../base
```

For synthesis on Linux, `tools/build_japanese_trial.py` combines
generation and a fresh ECI build. Supply a new output directory. It
receives `libreloq_eci.so` and the three generated includes. The first
command below takes only the required NAIST snapshot. The second uses
all the optional sources and matches the current listening tests.

```sh
python3 -B tools/build_japanese_trial.py ../naist.csv --output-dir ../base-linux -j 4
python3 -B tools/build_japanese_trial.py ../naist.csv --unidic ../sys.dic \
    --postal ../KEN_ALL.CSV --areas ../StandardAreaCode.ttl \
    --output-dir ../trial/eci -j 4
```

The generator runs first with only the files allowed in the isolated
lookup test. The tool then stages native sources in the temporary tree,
omitting the three tracked lexical includes and all object files. It
places the newly generated includes there and invokes the ordinary
Linux ECI makefile. The regular checkout and library stay available
for comparison. This isolates the Japanese word index, pronunciation
pool and character extensions. The rest of the synthesizer still uses
its existing sources and data. See NOTICE for the separate dependencies.

```sh
python3 -B tools/compare_japanese_base.py eci/libreloq_eci.so \
    ../base-linux/libreloq_eci.so ../base-linux/japanese_words.inc --jobs 5
```

Add `--reverse` to change the order. To isolate the dictionary change,
generate the three previous tables with the dev7 generator and use them
with the same dev8 C sources in a separate checkout.

To reproduce the UniDic trial, obtain the optional system dictionary from
[unidic-lite 1.0.8](https://pypi.org/project/unidic-lite/1.0.8/).
The generator verifies the SHA-256 digest of `unidic_lite/dicdir/sys.dic`
before parsing its UTF-8 features. See NOTICE for the data terms.
There is no need to install MeCab or import the package.

```sh
python3 -B tests/test_japanese_base.py ../naist.csv --unidic ../sys.dic
python3 -B tools/generate_japanese_base.py ../naist.csv --unidic ../sys.dic \
    --output-dir ../base-unidic
```

For the combined trial, pass the same pinned system dictionary and the
CP932 postal snapshot to both commands. For the postal-only supplement,
omit `--unidic ../sys.dic`. Build each set of includes with the matching
C sources. To compare with the previous UniDic experiment, use the
generator at `a7f6478` for the previous library.

```sh
python3 -B tests/test_japanese_base.py ../naist.csv --unidic ../sys.dic --postal ../KEN_ALL.CSV
python3 -B tools/generate_japanese_base.py ../naist.csv --unidic ../sys.dic \
    --postal ../KEN_ALL.CSV --output-dir ../base-combined
```

To add the area codes, use a separate output directory. Keep the
combined trial at `0fa5e9c` as the comparison library. For the variant
without UniDic, omit `--unidic ../sys.dic` from the first two commands.
The listening test uses the full trial with all three supplements.

```sh
python3 -B tests/test_japanese_base.py ../naist.csv --unidic ../sys.dic \
    --postal ../KEN_ALL.CSV --areas ../StandardAreaCode.ttl
python3 -B tools/generate_japanese_base.py ../naist.csv --unidic ../sys.dic \
    --postal ../KEN_ALL.CSV --areas ../StandardAreaCode.ttl --output-dir ../base-areas
# Build the trial library with the three new includes before this step.
python3 -B tests/test_japanese_areas.py ../previous/libreloq_eci.so \
    ../prior-trial/eci/libreloq_eci.so ../trial/eci/libreloq_eci.so
```

For the noun comparison, build the full trial at `2f998db` and the
current revision with the same four inputs. In these commands
`previous` holds 2.7.0 and `prior-trial` holds the build at `2f998db`.

```sh
python3 -B tests/test_japanese_compound_nouns.py ../previous/libreloq_eci.so \
    ../prior-trial/eci/libreloq_eci.so ../trial/eci/libreloq_eci.so
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --previous ../prior-trial/eci/libreloq_eci.so \
    --noun-compounds --require-preserved --check-audio
```

To reproduce the second noun comparison, build the full trial at
`e156ea3` in `first-nouns`. Use the same input snapshots as above. The
second pass automatically selects the changed spellings and checks
their phrases. To restrict both passes to the fixed noun suite add
`--noun-compounds`.

```sh
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --previous ../first-nouns/eci/libreloq_eci.so \
    --changed-contexts --require-preserved --check-audio
```

For the comparison after `20df79d`, use the full trial from that revision
in `prior-trial`. That revision needs the manual build in a disposable
checkout. Generate the three includes with its own generator, copy them
to `vendor/openevv61/rom/jajp` there and run `make -C eci libreloq_eci.so`.
The new `--noun-boundaries` suite also checks short expressions that
could be misread when the following kanji form a separate compound.

```sh
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --previous ../prior-trial/eci/libreloq_eci.so \
    --changed-contexts --require-preserved --check-audio
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --previous ../prior-trial/eci/libreloq_eci.so \
    --noun-boundaries --require-preserved --check-audio
```

For the earlier compound verb comparison use `c4c0a89` as the prior trial.
For the shared-stem comparison use `95ba274`. To repeat the older dev8
comparison, generate the dev8 tables at `38764f0`. Each trial needs its
own matching C lookup.
The commands use the verified 2.7.0 library as the reference for speech
quality and the preceding trial for unchanged noun and verb plans.

```sh
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    eci/libreloq_eci.so --require-compatible
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --previous ../prior-trial/eci/libreloq_eci.so --require-preserved --check-audio
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --examples
python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --previous ../prior-trial/eci/libreloq_eci.so \
    --verb-forms ../naist.csv --check-audio
python3 -B tools/compare_japanese_readings.py ../prior-trial/eci/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --noun-forms ../naist.csv --require-compatible --check-audio
python3 -B tools/compare_japanese_readings.py ../prior-trial/eci/libreloq_eci.so \
    ../trial/eci/libreloq_eci.so --verb-forms ../naist.csv --require-compatible --check-audio
for mode in compound-verbs compound-fragments compound-contexts; do
    python3 -B tools/compare_japanese_readings.py ../previous/libreloq_eci.so \
        ../trial/eci/libreloq_eci.so --previous ../prior-trial/eci/libreloq_eci.so \
        --"$mode" --require-preserved --check-audio
done
```
