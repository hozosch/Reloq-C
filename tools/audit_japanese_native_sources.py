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
    ACCENT_PREFIX, JP, PLANNER_POS, POOL, UNSPECIFIED, annotate, selected_rows,
)


def records():
    pages = {int(name.split('_')[-1]): data for name, data in
             arrays(JP / 'japanese_words.inc', r'japanese_words_\d+')}
    visited = set()

    def walk(prefix, offset, span):
        page = len(prefix)//2 * 10 + (offset >> 17)
        pos = offset & 0x1ffff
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
                n = header & 15
                if header == 0:
                    pos += 4 + 16 + (data[pos] >> 4)
                    yield word, None
                elif n and header < 224:
                    pos += 3 + n
                    yield word, None
                else:
                    source_pos = bool(n and header >= 225)
                    defaults = source_pos and header < 240
                    n = n if source_pos else header >> 4
                    pos += 0 if defaults else (2 if source_pos else 3)
                    accent = None
                    if data[pos] >= ACCENT_PREFIX:
                        accent = data[pos]-ACCENT_PREFIX
                        pos += 1
                    index = data[pos]*255 + data[pos+1]
                    pos += 2
                    yield word, (n, index, accent, source_pos, defaults)
            if pos != limit:
                raise ValueError(f'Overrun at {word}')

    yield from walk(b'', 0, len(pages[0])-1)


def audit(naist):
    sources = selected_rows(naist)
    tagged = annotate(naist, sources)
    expected = {(word, encoded) for word, encoded in tagged.values()}
    tables = {int(name.split('_')[-1]): data for name, data in arrays(POOL, r'jp_naist_\d+')}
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
        n, index, accent, source_pos, defaults = link
        offset = index*(n+1)
        packed = tables[n][offset:offset+n+1]
        if (word, packed) not in expected:
            raise ValueError(f'No source for {word}, length {n}, record {index}')
        used.add((word, packed))
        counts['generated_pronunciation'] += 1
        if source_pos:
            if not 0 < packed[0] >> 4 < len(PLANNER_POS):
                raise ValueError(f'Invalid word class for {word}')
            counts['generated_word_class'] += 1
        if defaults:
            if accent is not None:
                raise ValueError(f'Unexpected accent override in compact entry for {word}')
            counts['neutral_flags_source_class_and_accent'] += 1
        if accent is None:
            if packed[0] == UNSPECIFIED:
                raise ValueError(f'No accent for {word}')
            counts['generated_accent'] += 1
        elif not 0 <= accent <= 15:
            raise ValueError(f'Invalid retained accent for {word}')
        elif packed[0] == UNSPECIFIED:
            counts['retained_accent_without_prediction'] += 1
        elif accent == packed[0] & 15:
            raise ValueError(f'Redundant retained accent for {word}')
        else:
            counts['retained_accent_different_prediction'] += 1
    if used != expected:
        raise ValueError(f'{len(expected - used)} unused source records')
    counts['retained_word_class'] = counts['candidates'] - counts['generated_word_class']
    counts['retained_two_other_attributes'] = (counts['candidates'] -
                                               counts['neutral_flags_source_class_and_accent'])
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
