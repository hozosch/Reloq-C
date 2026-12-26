#!/usr/bin/env python3
"""Compare Japanese speech plans with 2.7.0. Never feed them to a generator."""
import argparse
from collections import Counter
import multiprocessing
from pathlib import Path
import re

from audit_japanese_native_sources import records
from compare_japanese_native import EciIndex, LONG, SAMPLE_RATE, extract, render, voices
from generate_japanese_extensions import extensions
from migrate_japanese_words import REVISED
from test_japanese_width_integration import NATIVE_READINGS, NATIVE_SENTENCES

# Do not exercise the old decoder on isolated incomplete inputs. The
# tests for the current engine cover these separately, including history.
INCOMPLETE = set('囁 聳やか 舐め尽く 訝し ＼ 架 痺 靡 悄気込 扨置 架か 竦み上が 褄ど 堪 忝な 舐め回 褄取 辷 ．'.split())


def inventory():
    words = sorted({word for word, _ in records()})
    extra = set(extensions(set(''.join(words)))) | {'￠', '￡'}
    return [w for w in words if w not in LONG and w not in INCOMPLETE
            and not extra.intersection(w)]


def contextual_inputs(naist, verbs):
    """Exercise the same spellings in verbal and nominal contexts."""
    from generate_japanese_base import BEFORE_ENDING, CONTEXTUAL_VERBS, direct_words
    groups = direct_words(naist)
    stems = {w for w, profiles in groups.items() if profiles[0][2] == BEFORE_ENDING}
    stems.update(CONTEXTUAL_VERBS)
    endings = (('ます。', 'た。', 'る。', 'れば。', 'ない。', 'てください。', 'よう。', 'られる。')
               if verbs else 'のをにがでも')
    return [word + ending for word in sorted(stems) for ending in endings]


def difference(old, new):
    """Report one difference per spelling, giving sound changes priority."""
    if not old:
        raise ValueError('Missing reference pronunciation')
    if new is None:
        return 'audio without phoneme trace'
    if not new:
        return 'silent'
    if old == new:
        return 'identical'
    a, b = [re.sub(r'\.[01]', '.', plan) for plan in (old, new)]
    if a == b:
        return 'accent only'
    if a.replace('] `[', '') == b.replace('] `[', ''):
        return 'grouping with or without accent'
    return 'sounds'


def reading(core, word):
    plan = extract(core._phonemes_for_probe(word))
    if plan and 'bak.0ku.0ku.1O.0to' not in plan:
        return plan
    # The phoneme probe can echo stale text after a silent input.
    audio, marks = render(core, [EciIndex(1), word, EciIndex(2)])
    if marks != [(1, 0), (2, len(audio))]:
        raise ValueError(f'Invalid index positions for {word}')
    # A fallback spoken symbol (e.g. ♀) may produce audio without a
    # trace. Keep these out of the silent and sound-change counts.
    return None if audio else ''


def reviewed(word, old, new):
    # The 17 katakana revisions are verified in the word migration tests.
    if word in REVISED:
        return difference(old, new) == 'sounds'
    if word == 'ｇｒｏｗｎ－ｕｐ':
        return new == old.replace('o.0u', 'O', 1)
    return False


def compare(paths, words):
    totals, failures = Counter(), []
    with voices(*paths) as cores:
        for word in words:
            old, new, *previous = [reading(core, word) for core in cores]
            if not old:
                raise ValueError(f'No 2.7.0 output for {word}')
            result = difference(old, new)
            totals['current', result] += 1
            if result != 'identical' and not reviewed(word, old, new):
                failures.append((word, result))
            if previous:
                prior = difference(old, previous[0])
                totals['previous', prior] += 1
                totals['transition', prior, result] += 1
    return totals, failures


def missing_audio(candidate, words):
    """Render in a separate session, independent of the phoneme probe."""
    missing = []
    with voices(candidate) as (core,):
        for word in words:
            audio, marks = render(core, [EciIndex(1), word, EciIndex(2)])
            if marks != [(1, 0), (2, len(audio))] or len(audio) % 2:
                raise ValueError(f'Invalid audio or index positions for {word}')
            if not audio or not audio.strip(b'\0'):
                missing.append(word)
    return missing


def examples(release, candidate):
    """Compare actual samples, including the end index, as well as plans."""
    texts = (*NATIVE_READINGS, *NATIVE_SENTENCES, '高梨さん')
    mismatches = set()
    with voices(release, candidate) as cores:
        for rate in (1, 3, 6):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
            failed = []
            for text in texts:
                old, new = (reading(core, text) for core in cores)
                chunks = [EciIndex(1), text, EciIndex(2)]
                a, b = [render(core, chunks) for core in cores]
                if not a[0] or a[1] != [(1, 0), (2, len(a[0]))]:
                    raise ValueError(f'Invalid reference audio for {text}')
                if old != new or a != b:
                    reason = difference(old, new) if old != new else 'audio or indices'
                    failed.append((text, reason))
                    mismatches.add(text)
            print(f'Rate {rate}, {len(texts)-len(failed)}/{len(texts)} identical', failed)
    return mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path, help='Linux x64 2.7.0 library')
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--previous', type=Path, help='Also compare an earlier trial')
    parser.add_argument('--jobs', type=int, default=4)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--examples', action='store_true',
                      help='Only compare audio and plans for the native listening examples')
    mode.add_argument('--verb-forms', type=Path, metavar='NAIST',
                      help='Compare eight inflections for each shared noun and verb stem')
    mode.add_argument('--noun-forms', type=Path, metavar='NAIST',
                      help='Compare the same stems followed by six case or topic particles')
    parser.add_argument('--check-audio', action='store_true',
                        help='Also render every comparable spelling and require nonzero candidate PCM')
    parser.add_argument('--require-compatible', action='store_true',
                        help='Fail for any difference outside the reviewed changes')
    args = parser.parse_args()
    paths = [args.release, args.candidate]
    if args.previous:
        paths.append(args.previous)
    if args.jobs < 1 or len({p.resolve() for p in paths}) != len(paths):
        parser.error('Supply distinct libraries and a positive worker count')
    if args.examples:
        if args.previous or args.check_audio:
            parser.error('--previous and --check-audio cannot be combined with --examples')
        if examples(*paths) and args.require_compatible:
            raise SystemExit('Native listening examples changed')
        return
    source = args.verb_forms or args.noun_forms
    words = contextual_inputs(source, args.verb_forms is not None) if source else inventory()
    jobs = min(args.jobs, len(words))
    with multiprocessing.Pool(jobs) as pool:
        results = pool.starmap(compare, [(paths, words[i::jobs]) for i in range(jobs)])
    counts = sum((c for c, _ in results), Counter())
    failures = sorted(pair for _, batch in results for pair in batch)
    print(f'{len(words)} comparable spellings')
    for key, n in sorted(counts.items()):
        print(' / '.join(key), n)
    print(f'{len(failures)} differences outside the reviewed changes')
    if args.check_audio:
        with multiprocessing.Pool(jobs) as pool:
            batches = pool.starmap(missing_audio, [(args.candidate, words[i::jobs]) for i in range(jobs)])
        missing = sorted(w for batch in batches for w in batch)
        print(f'{len(words)-len(missing)}/{len(words)} nonzero candidate buffers with valid indices')
        if missing:
            raise SystemExit(f'First silent inputs: {missing[:10]}')
    if failures and args.require_compatible:
        raise SystemExit(f'First differences: {failures[:10]}')


if __name__ == '__main__':
    main()
