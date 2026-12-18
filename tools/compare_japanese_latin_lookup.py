#!/usr/bin/env python3
"""Compare two Japanese builds with the same OW policy. Use 2.4.2 for keys only."""
import argparse
from pathlib import Path
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from audit_issue81_payloads import arrays
from test_japanese_width_integration import (
    AUDIO, EciIndex, JAPANESE_READINGS, PROCESS_TAGS, SAMPLE_RATE, engine, extract, render,
)


def keys(source):
    path = source / 'vendor/openevv61/rom/jajp/rom_dict_jajp.c'
    english, supplement = set(), set()
    for name, body in arrays(path, r'jajp_s_sz(?:Eng|SuppD)\d+'):
        for start in range(0, len(body), 1000):
            pos = start
            while pos < start + 1000 and body[pos]:
                size, chars = body[pos:pos+2]
                if not 4 + 2 * chars <= size <= start + 1000 - pos:
                    raise ValueError(f'Invalid record in {name}')
                raw = body[pos+4:pos+4+2*chars]
                pos += size
                word = raw.decode('cp932')
                if 'SuppD' in name:
                    if not ('Ａ' <= word[0] <= 'Ｚ' or 'ａ' <= word[0] <= 'ｚ'):
                        continue
                    target = supplement
                else:
                    target = english
                target.add(unicodedata.normalize('NFKC', word))
    assert len(english) == 3243 and len(supplement) == 45
    return sorted(english), sorted(supplement)


# Include ordinary dictionary hits alongside productive and synthetic spellings.
CONTEXT_WORDS = (
    'nVDA he hello Window Windows windows armed player academic musician technician '
    'science conscious sender ending controller identifies qualification press preparation '
    'swan swanger wanger uplink uplifts watch your houses graphs girls meters friendship '
    'useful technical electrically identify Japanese computer ReLoq '
    'muni community communication ammunition beautifully ability biology '
    'assembly young younger forecast shortage affection performer woodland '
    'earthly achievement statements woman women womenfolk carefully '
    'classless childish musicianly sciencefiction '
    'apple Apple keyboard keyboardInput bookshelf database microphone '
    'window Ｗｉｎｄｏｗｓ Ｈｅｌｌｏ helloWorld '
    'element Element elements elementary elementName Ｅｌｅｍｅｎｔ '
    'reader accommodation videocassette photographer regulation acceptance '
    'surfboard traveling capacity cutting happiness alphaBeta readers earthbound '
    'browser Browser disk editor manual elementary assistance director '
    'comfortable typography caption software browserWindow Web font '
    'macintosh Macintosh readme README quiz penguin Massachusetts Georgia '
    'checkout Checkout checkOut checkouts Ｃｈｅｃｋｏｕｔ weekend skateboard network '
    'networking networkName nightdress headAche pineapple library machine '
    'chamber weathercock pickpocket policeman checkoutCounter bonnet '
    'McDonald McKenzie McArthur Sylvia synthesis synergy overland islander '
    'photography photographs underground grandchild homeowner schoolteacher '
    'freedom compulsory advisory position question suggestion analysis '
    'accountability accusation creation creative imaginary identify identity '
    'beauty build breathe double trouble receive friendship friendly childhood '
    'nightfall polygraph northland southbound waterproof motorboat municipality '
    'hypothesis highland shortwave aerodynamics kilometer kilometres themselves'
).split()


def compare(cores, groups, contexts=False, previous_keys=None, use_kana=False):
    targets = JAPANESE_READINGS if use_kana else {}
    changed = []
    if previous_keys:
        from japanese_loan_trial import KEYS, selection
        before, after = selection(previous_keys), selection(KEYS)
        changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if not changed:
            raise ValueError('The selected loanword lists are identical')
    for core in cores:
        core.set_parameter(PROCESS_TAGS, 1)
    for group in groups:
        for word in group:
            for suffix in ('', 'の音です。', 'を使います。'):
                text = word + suffix
                reference = targets.get(word, word) + suffix
                a = extract(cores[0]._phonemes_for_probe(reference))
                b = extract(cores[1]._phonemes_for_probe(text))
                if not a or a != b:
                    raise AssertionError((text, reference, a, b))
        revised = 3 * len(set(group) & targets.keys())
        print(f'{len(group)*3 - revised} matching phoneme comparisons, '
              f'{revised} matching Japanese targets', flush=True)
    if contexts:
        # Exercise the case-sensitive supplement before and after the
        # shared loan lookup. Keep the tests independent of the aliases
        # selected for generation. The original cases were checked above.
        variants = sorted({word + 'x' for word in groups[1]} |
                          {word.swapcase() for word in groups[1]} |
                          {word[:-1] for word in groups[1]})
        for word in variants:
            text = 'これは' + word + 'を使います。'
            a, b = [extract(core._phonemes_for_probe(text)) for core in cores]
            if not a or a != b:
                raise AssertionError((text, a, b))
        print(f'{len(variants)} matching supplement boundary comparisons')
    extra = ()
    if contexts:
        extra = tuple(text for word in CONTEXT_WORDS
                      for text in (word + 'の音です。', 'これは' + word + 'を使います。'))
        extra += tuple('これは' + word + 'の音です。' for word in groups[1])
        for text in (*CONTEXT_WORDS, *extra):
            a, b = [extract(core._phonemes_for_probe(text)) for core in cores]
            if not a or a != b:
                raise AssertionError((text, a, b))
        print(f'{len(CONTEXT_WORDS) + len(extra)} further matching phoneme comparisons')
    total = indexed_changes = 0
    for rate in (1, 3, 6):
        for core in cores:
            core.set_parameter(SAMPLE_RATE, rate)
        for text in AUDIO + ('NASAの音です。', 'FUJITSUを使います。', 'nVDAの音声', 'WXYZ') + extra:
            for indexed in (False, True):
                parts = [EciIndex(1), text, EciIndex(2)] if indexed else [text]
                a, b = [render(core, parts) for core in cores]
                if not a[0] or a != b or (indexed and [i for i, _ in a[1]] != [1, 2]):
                    raise AssertionError((rate, text, indexed))
                total += 1
        for word in changed:
            # An isolated Latin token has a longer final pause than kana.
            # Use explicit punctuation for both sides of this PCM check.
            stop = '。' if word in targets else ''
            for left, form, right in (('', word, stop), ('', word.capitalize(), 'の音です。'),
                                      ('これは', word.upper(), 'を使います。')):
                text = left + form + right
                reference = left + targets.get(word, form) + right
                a, b = [render(core, [EciIndex(1), value, EciIndex(2)])
                        for core, value in zip(cores, (reference, text))]
                if not a[0] or a != b or [i for i, _ in a[1]] != [1, 2]:
                    raise AssertionError((rate, text, 'changed loan'))
                indexed_changes += 1
    print(f'{total} matching audio comparisons including {total // 2} with indices')
    if changed:
        print(f'{indexed_changes} additional matching indexed comparisons for {len(changed)} changed loans')


def compare_abbreviations(cores):
    """Cover real punctuation around the stems of the eleven unreachable keys."""
    stems = ('close', 'grown', 'jr', 'ltd', 'mrs', 'mr', 'ms', 'mt', 'no', 'passer', 'prof')
    for core in cores:
        core.set_parameter(PROCESS_TAGS, 1)
    count = 0
    for stem in stems:
        for word in (stem, stem.capitalize(), stem.upper()):
            for form in (word, word + '.', word + '．', word + '。', word + '-up', word + 'x'):
                for text in (form, 'これは' + form + 'の音です。'):
                    a, b = [extract(core._phonemes_for_probe(text)) for core in cores]
                    if not a or a != b:
                        raise AssertionError((text, a, b))
                    count += 1
    print(f'{count} matching phoneme comparisons around abbreviation and compound boundaries')


def compare_segmented(cores, supplement):
    """Check PCM and callback offsets on both sides of a Latin span."""
    words = sorted(set(supplement) | {
        'Window', 'window', 'windows', 'Ｗｉｎｄｏｗｓ', 'hello', 'he', 'NVDA',
        'behavior', 'behaviour', 'ctrl', 'jpeg', 'xmas', 'tunnel', 'wireless',
        'channel', 'copyright', 'exchange', 'impress', 'data', 'judy', 'negotiate',
        'sony', 'suite', 'vacant', 'virus', 'fizz', 'i', 'misunderstanding', 'pcmcia',
        'Mr.', 'Mrs.', 'Ms.', 'Mt.', 'Jr.', 'Ltd.', 'No.', 'Prof.', 'close-up',
        'grown-up', 'passer-by',
    })
    for core in cores:
        core.set_parameter(PROCESS_TAGS, 1)
    count = 0
    for rate in range(7):
        for core in cores:
            core.set_parameter(SAMPLE_RATE, rate)
        for word in words:
            for ending in ('の音です。', 'を使います。'):
                parts = [EciIndex(1), 'これは', EciIndex(2), word, EciIndex(3), ending, EciIndex(4)]
                a, b = [render(core, parts) for core in cores]
                if not a[0] or a != b or [i for i, _ in a[1]] != [1, 2, 3, 4]:
                    raise AssertionError((rate, word, ending, a[1], b[1]))
                count += 1
    print(f'{count} matching segmented audio and index comparisons for {len(words)} words')


def compare_apostrophes(cores, english):
    """Cover both generated and retained contractions, including near misses."""
    words = [key for key in english if "'" in key]
    if len(words) != 38:
        raise ValueError('Expected the complete 2.4.2 apostrophe set')
    phones = audio = 0
    for core in cores:
        core.set_parameter(PROCESS_TAGS, 1)
    for word in words:
        for mark in ("'", '’', '＇', "''", '“', '‘', 'ʼ', '-'):
            token = word.replace("'", mark)
            sentence = 'これは' + token + 'です。'
            for text in (token, sentence, '「' + token + '」を使います。', token + 'sの音です。'):
                a, b = [extract(core._phonemes_for_probe(text)) for core in cores]
                if not a or a != b:
                    raise AssertionError((text, a, b))
                phones += 1
            if mark in ('＇', '’'):
                parts = [EciIndex(1), sentence, EciIndex(2)]
                a, b = [render(core, parts) for core in cores]
                if not a[0] or a != b or [i for i, _ in a[1]] != [1, 2]:
                    raise AssertionError(('apostrophe', sentence))
                audio += 1
    print(f'{phones} matching phoneme and {audio} matching indexed audio comparisons '
          f'for {len(words)} apostrophe keys')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('approved', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--kana-targets', action='store_true',
                        help='compare the 20 revised words to their Japanese text in the first core')
    parser.add_argument('--contexts', action='store_true',
                        help='also test spelling patterns inside Japanese phrases')
    parser.add_argument('--previous-keys', type=Path,
                        help='also test audio for changes from an earlier japanese_loan_keys.txt')
    parser.add_argument('--apostrophes', action='store_true',
                        help='also test internal apostrophes, punctuation and word boundaries')
    parser.add_argument('--segmented', action='store_true',
                        help='also compare index positions around Latin spans at all seven rates')
    args = parser.parse_args()
    groups = keys(args.reference_source)
    cores = []
    try:
        for path in (args.approved, args.candidate):
            cores.append(engine(path))
        if args.contexts:
            compare_abbreviations(cores)
        if args.apostrophes:
            compare_apostrophes(cores, groups[0])
        compare(cores, groups, args.contexts, args.previous_keys, args.kana_targets)
        if args.segmented:
            compare_segmented(cores, groups[1])
    finally:
        for core in cores:
            core.close()
