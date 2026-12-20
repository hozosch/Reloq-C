#!/usr/bin/env python3
"""Compare Japanese speech before and after the NAIST migration on Linux.

Use the 2.4.2 source for the spelling inventory only. Both libraries must
have the same Latin handling. Do not query the six wrapped records with
the old decoder, which can read outside their individual records.
"""
import argparse
from contextlib import contextmanager, ExitStack
import multiprocessing
from pathlib import Path
import random
import sys

from generate_japanese_naist import ROOT, ROWS, selected_rows
from migrate_japanese_words import LONG, original

sys.path.insert(0, str(ROOT / 'tests'))
from test_japanese_width_integration import (
    EciIndex, PROCESS_TAGS, SAMPLE_RATE, engine, extract, render,
)

CONTROLS = (
    '学校 日本 日本語 辞書 今日 東京 大阪 音声 明日 銀行 入力 設定 図書館 電車 駅 大人 '
    '生物 行った 橋 雨 飴 コンピューター カタカナ 山田 人 髙山 Windows hello he Chicago '
    'windowpane Switzerland Netherlands'
).split()
SENTENCES = (
    '今日はいい天気です。', '駅から学校まで電車で行きます。', '日本語の音声を選択してください。',
    '明日の予定を確認します。', '東京都に住んでいます。', '設定を開いてください。',
    '音声辞書に単語を追加します。', 'Windowsの設定を変更します。', 'NVDAの音声を聞きます。',
    'NetherlandsとSwitzerlandです。', 'ヘルプを表示します。', 'シカゴとChicagoの音です。',
    '音声入力を使います。', '１２月１８日です。',
)


@contextmanager
def voices(*paths):
    with ExitStack() as stack:
        cores = []
        for path in paths:
            core = engine(path)
            stack.callback(core.close)
            core.set_parameter(PROCESS_TAGS, 1)
            cores.append(core)
        yield cores


def compare_phones(previous, candidate, texts):
    # For silent inputs the ECI probe may return stale text including a
    # spoken backquote. Confirm silence using both engines' real output.
    silent = []
    with voices(previous, candidate) as cores:
        for text in texts:
            a, b = [core._phonemes_for_probe(text) for core in cores]
            if a == b and extract(a) and 'bak.0ku.0ku.1O.0to' not in a:
                continue
            for core in cores:
                pcm, marks = render(core, [EciIndex(1), text, EciIndex(2)])
                if pcm or marks != [(1, 0), (2, 0)]:
                    raise AssertionError((text, a, b, len(pcm), marks))
            silent.append(text)
    return silent


def indexed(cores, chunks):
    expected = list(range(1, len(chunks) + 2))
    parts = [EciIndex(1)]
    for i, text in enumerate(chunks, 2):
        parts.extend([text, EciIndex(i)])
    outputs = [render(core, parts) for core in cores]
    pcm, marks = outputs[0]
    if not pcm or [i for i, _ in marks] != expected or outputs[-1] != outputs[0]:
        raise AssertionError((chunks, [(len(samples), indices) for samples, indices in outputs]))


def compare_audio(previous, candidate, sample):
    with voices(candidate) as cores:
        for word in LONG:
            if not extract(cores[0]._phonemes_for_probe(word)):
                raise AssertionError(word)
            indexed(cores, [word])
    with voices(previous, candidate) as cores:
        for word in ('聳やかす', '聳やかした', '架かる', '扨置く', '舐め回す'):
            indexed(cores, [word])
        for rate in range(7):
            for core in cores:
                core.set_parameter(SAMPLE_RATE, rate)
            for word in sample:
                for tail in ('の音です。', 'を使います。'):
                    indexed(cores, ['これは', word, tail])
        for sentence in SENTENCES:
            indexed(cores, [sentence])
    print(f'{len(sample)*14} indexed audio comparisons and {len(SENTENCES)} sentences matched, '
          f'{len(LONG)} extended inputs rendered on the candidate', flush=True)


def field_changes(prior_index, prior_pool=None):
    """Include changed override masks even when the recipe text stayed the same."""
    from audit_japanese_native_sources import profiles, records
    old_traits = profiles(prior_pool) if prior_pool is not None else None
    new_traits = profiles() if prior_pool is not None else None

    def sources(link, traits):
        if link is None:
            return None
        _, _, accent, mask = link
        # A reordered pool changes numeric IDs even for unchanged entries.
        # A proposal can change even if both versions override it. Compare
        # the resolved profile instead of the numeric pool position.
        return accent, mask, traits[link[:2]] if traits is not None else None

    changed = set()
    for (old, a), (word, b) in zip(records(prior_index), records(), strict=True):
        if old != word:
            raise ValueError(f'Incompatible spelling order at {old!r} and {word!r}')
        if sources(a, old_traits) != sources(b, new_traits):
            changed.add(word)
    return changed


def compare_new_readings(previous, candidate, selected, prior_recipes, long_support,
                         jobs=1, prior_index=None, prior_pool=None):
    """Check audio and offsets for changed sequences and sources of fields."""
    from japanese_naist_accent import ESTIMATORS
    existing = set(prior_recipes.read_text(encoding='ascii').splitlines())
    words = set()
    for line in ROWS.read_text(encoding='ascii').splitlines():
        if line not in existing:
            seq = tuple(line.split())
            if seq[-1] in ESTIMATORS:
                seq = seq[:-1]
            words.add(selected[seq][0])
    if prior_index is not None:
        changed = field_changes(prior_index, prior_pool)
        print(f'{len(words)} recipe changes by spelling, {len(changed)} spellings with '
              'changed fields or profiles', flush=True)
        words.update(changed)
    if not long_support:
        words.difference_update(LONG)
    if not words:
        raise ValueError('No affected spellings compared with the supplied recipe list')
    ordered = sorted(words)
    workers = min(jobs, len(ordered))
    with multiprocessing.Pool(workers) as pool:
        chunks = [ordered[i::workers] for i in range(workers)]
        results = pool.starmap(compare_part, [(previous, candidate, chunk) for chunk in chunks])
    total, silent = map(sum, zip(*results))
    print(f'{len(words)} affected spellings, {total} matching audio and index results, '
          f'{silent} silent results', flush=True)


def compare_part(previous, candidate, words):
    total = silent = 0
    with voices(previous, candidate) as cores:
        for word in sorted(words):
            for tail in ('', 'の音です。', 'を使います。'):
                parts = [EciIndex(1), word + tail, EciIndex(2)]
                a, b = [render(core, parts) for core in cores]
                if a != b or a[1] != [(1, 0), (2, len(a[0]))]:
                    raise AssertionError((word, tail, a[1], b[1]))
                total += 1
                silent += not a[0]
    return total, silent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--naist', type=Path, required=True)
    parser.add_argument('--previous-recipes', type=Path,
                        help='Also compare indexed audio for new source sequences and pitch sources')
    parser.add_argument('--previous-index', type=Path,
                        help='Also include changes to field sources from a prior japanese_words.inc')
    parser.add_argument('--previous-pool', type=Path,
                        help='Compare actual proposals in a prior reloq_japanese_naist.inc as well')
    parser.add_argument('--previous-has-long-support', action='store_true',
                        help='Include long keys in the extra check only with a corrected prior decoder')
    parser.add_argument('--before-extensions', action='store_true',
                        help='Check previously missing CP932 words separately')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    if args.previous.samefile(args.candidate):
        parser.error('Supply two different libraries')
    if args.previous_pool and not args.previous_index:
        parser.error('--previous-pool requires --previous-index')
    if args.previous_index and not args.previous_recipes:
        parser.error('--previous-index requires --previous-recipes')
    if args.previous_has_long_support and not args.previous_recipes:
        parser.error('--previous-has-long-support requires --previous-recipes')
    if args.previous_recipes and args.before_extensions:
        parser.error('Use a baseline with the same CP932 coverage for --previous-recipes')
    words = sorted(original(args.reference_source)[1].keys() - LONG.keys())
    selected = selected_rows(args.naist)
    if args.previous_recipes:
        compare_new_readings(args.previous, args.candidate, selected,
                             args.previous_recipes, args.previous_has_long_support, args.jobs,
                             args.previous_index, args.previous_pool)
    surfaces = sorted({word for word, _ in selected.values()})
    controls = CONTROLS
    if args.before_extensions:
        from test_japanese_extensions import check, extension_words
        check(args.previous, args.candidate)
        restored = set(extension_words())
        words = [w for w in words if w not in restored]
        surfaces = [w for w in surfaces if w not in restored]
        controls = ['高山' if w == '髙山' else w for w in controls]
    rng = random.Random(81)
    audio = rng.sample(surfaces, 100) + controls
    context = rng.sample(surfaces, 1200)
    words.extend('これは' + w + 'の音です。' for w in context)
    words.extend(w + 'を使います。' for w in context)
    with multiprocessing.Pool(args.jobs) as pool:
        sound = pool.apply_async(compare_audio, (args.previous, args.candidate, audio))
        results = pool.starmap(compare_phones, [
            (args.previous, args.candidate, words[i::args.jobs]) for i in range(args.jobs)])
        sound.get()
    silent = sorted(text for group in results for text in group)
    signs = []
    for text in silent:
        try:
            text.encode('shift_jis')
        except UnicodeEncodeError:
            if len(text) == 1:
                continue
        signs.append(text)
    print(f'{len(words)-len(silent)} matching nonempty phoneme traces, '
          f'{len(silent)} silent PCM and index matches, '
          f'{len(silent)-len(signs)} outside Shift-JIS, remaining inputs {signs}')


if __name__ == '__main__':
    main()
