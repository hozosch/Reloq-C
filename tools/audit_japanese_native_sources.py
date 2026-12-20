#!/usr/bin/env python3
"""Account for the current Japanese candidate records without a release checkout.

Compare each external link with the generated pronunciation metadata and
written form. This counts logical dependencies after repacking. It cannot
establish permission to redistribute any of the source data.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from audit_issue81_payloads import arrays
from generate_japanese_naist import (
    ACCENT_PREFIX, JP, MAX_MORAE, POOL, UNSPECIFIED, annotate, selected_rows,
)


def records(index=None):
    pages = {int(name.split('_')[-1]): data for name, data in
             arrays(index if index is not None else JP / 'japanese_words.inc', r'japanese_words_\d+')}
    visited = set()

    def walk(prefix, offset, span):
        page = len(prefix)//2
        pos = offset
        end = pos + span
        if (page, pos) in visited or page not in pages or len(prefix) >= 20:
            raise ValueError(f'Invalid index link to {page} at {pos}')
        visited.add((page, pos))
        data = pages[page]
        if end >= len(data) or data[end] != 255:
            raise ValueError(f'Invalid index span in page {page}')
        while pos < end:
            if data[pos] != 255:
                raise ValueError(f'Invalid separator at {pos}')
            raw = prefix + data[pos+1:pos+3]
            word = raw.decode('cp932')
            a, b = divmod(data[pos+3], 16)
            pos += 4
            child = length = 0
            for value in data[pos:pos+a]:
                child = child*128 + value
            for value in data[pos+a:pos+a+b]:
                length = length*128 + value
            pos += a+b
            if length:
                yield from walk(raw, child, length)
            limit = data.index(255, pos, end+1)
            while pos < limit:
                header = data[pos]
                pos += 1
                n, mask = divmod(header, 16)
                if not header:
                    raise ValueError(f'Invalid record at {word}')
                if not n:
                    pos += 4 + header
                    yield word, None
                    continue
                if mask & 8:
                    n += 15
                    mask &= 7
                if n > MAX_MORAE:
                    raise ValueError(f'Invalid table length at {word}')
                pos += 3 - mask.bit_count()
                accent = None
                if data[pos] >= ACCENT_PREFIX:
                    accent = data[pos]-ACCENT_PREFIX
                    pos += 1
                index = data[pos]*255 + data[pos+1]
                pos += 2
                yield word, (n, index, accent, mask)
            if pos != limit:
                raise ValueError(f'Overrun at {word}')

    yield from walk(b'', 0, len(pages[0])-1)


def profiles(path=None):
    source = POOL if path is None else path
    traits = {int(name.split('_')[-1]): data for name, data in arrays(source, r'jp_traits_\d+')}
    entries = {}
    for name, data in arrays(source, r'jp_naist_\d+'):
        n = int(name.split('_')[-1])
        table = traits[n]
        if len(data) % (n+1) or len(table) % 4:
            raise ValueError(f'Misaligned source table for {n} morae')
        for index, start in enumerate(range(0, len(data), n+1)):
            at = data[start] * 4
            if at + 4 > len(table):
                raise ValueError(f'Bad profile at {n}, {index}')
            entries[n, index] = table[at:at+4] + data[start+1:start+n+1]
    return entries


def audit(naist):
    sources = selected_rows(naist)
    tagged = annotate(naist, sources)
    expected = {(word, encoded) for word, encoded in tagged.values()}
    tables = profiles()
    used = set()
    counts = Counter()
    coverage = defaultdict(set)
    residual = Counter()
    for word, link in records():
        counts['candidates'] += 1
        coverage[word].add(link is not None)
        if link is None:
            counts['inline_pronunciation_and_accent'] += 1
            residual[len(word)] += 1
            continue
        n, index, accent, mask = link
        packed = tables[n, index]
        if (word, packed) not in expected:
            raise ValueError(f'No source for {word}, length {n}, record {index}')
        used.add((word, packed))
        counts['generated_pronunciation'] += 1
        for i, field in enumerate(('first_flag', 'second_flag', 'word_class')):
            if mask & (1 << i):
                if packed[i] == UNSPECIFIED:
                    raise ValueError(f'Missing source {field} for {word}')
                counts['generated_' + field] += 1
                if i < 2 and packed[i] != 0:
                    counts['nonzero_' + field] += 1
        if mask & 3 == 3:
            counts['generated_flag_pair'] += 1
            if not any(packed[:2]):
                counts['neutral_flag_pair'] += 1
        if mask == 7 and accent is None:
            counts['all_fields_from_profile'] += 1
        if accent is None:
            if packed[3] == UNSPECIFIED:
                raise ValueError(f'No accent for {word}')
            counts['generated_accent'] += 1
        elif not 0 <= accent <= 15:
            raise ValueError(f'Invalid retained accent for {word}')
        elif packed[3] == UNSPECIFIED:
            counts['retained_accent_without_prediction'] += 1
        elif accent == packed[3]:
            raise ValueError(f'Redundant retained accent for {word}')
        else:
            counts['retained_accent_different_prediction'] += 1
    if used != expected:
        raise ValueError(f'{len(expected - used)} unused source records')
    for field in ('word_class', 'first_flag', 'second_flag'):
        counts['retained_' + field] = counts['candidates'] - counts['generated_' + field]
    return {
        'candidate_fields': dict(counts),
        'spellings': {
            'all_generated': sum(flags == {True} for flags in coverage.values()),
            'mixed': sum(len(flags) == 2 for flags in coverage.values()),
            'all_inline': sum(flags == {False} for flags in coverage.values()),
        },
        'inline_candidates_by_spelling_length': dict(sorted(residual.items())),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--naist', required=True, type=Path)
    print(json.dumps(audit(parser.parse_args().naist), indent=2))
