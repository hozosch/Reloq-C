#!/usr/bin/env python3
"""Compare research Kana candidates with two separately sourced word lists.

This compares written Katakana, not audio or Japanese pitch accent. The
JMdict list was filtered by its publisher's separate loanword project, but
an English gloss is not necessarily the etymological source. The JTCA list
contains one style's spelling, not all accepted variants. Neither list nor
the aggregate results are used to train the existing source models.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from generate_independent_japanese_kana import split_for_validation

JMDICT_SHA256 = 'cd74d535ffb7a576bca8e34b60889e87514ecf3fb6048b65f17ca7a954867950'
JTCA_SHA256 = 'b02b483f2cfadee50dc108cb9e3c11ab2164ee540ea1b5c14975d1614cf07c23'
TABLE_COLUMNS = {
    'gairaigo_combined': 'ok integer, entry_sequence integer, japanese text, '
                         'reading text, gloss text, strict_eng text, wasei text',
    'katakana_guide': 'english text, japanese text',
}


def load_rows(path, table, expected_digest):
    """Load only the known table's INSERTs, after verifying the whole file."""
    if table not in TABLE_COLUMNS:
        raise ValueError('Unknown source table')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError('Unexpected loanword source digest')
    prefix = f'INSERT INTO "{table}" VALUES '
    with sqlite3.connect(':memory:') as db:
        db.execute(f'CREATE TABLE {table} ({TABLE_COLUMNS[table]})')
        for line in data.decode('utf8').splitlines():
            if line.startswith(prefix):
                db.execute(line)
        if table == 'katakana_guide':
            return list(db.execute('SELECT english, japanese FROM katakana_guide'))
        return list(db.execute('SELECT ok, strict_eng, gloss, wasei, reading '
                               'FROM gairaigo_combined'))


def source_pairs(rows, source):
    """Collect possible readings without pretending their glosses are phonetic."""
    if source not in ('jtca', 'jmdict'):
        raise ValueError('Unknown loanword source')
    entries = defaultdict(set)
    for row in rows:
        if source == 'jtca':
            word, reading = row
        else:
            accepted, strict_english, gloss, wasei, reading = row
            if accepted != 1 or wasei:
                continue
            word = strict_english or gloss
        if not isinstance(word, str) or not re.fullmatch('[A-Za-z]{2,30}', word):
            continue
        if len(word) <= 5 and word.isupper():
            continue
        if not isinstance(reading, str) or not re.fullmatch('[ァ-ヺー]{1,60}', reading):
            continue
        entries[word.lower()].add(reading)
    return dict(entries)


def fold_foreign_yoon(reading):
    """Compare the temporary engine workaround, without asserting sound parity."""
    return reading.replace('ウィ', 'ウイ').replace('ウェ', 'ウエ').replace('ウォ', 'ウオ')


def score(candidate, entries):
    total = {'words': 0, 'exact': 0, 'folded_yoon': 0, 'canonical': 0, 'missing': 0}
    matches = {}
    for word, reference in sorted(entries.items()):
        if not split_for_validation(word):
            continue
        value, _, kind, _ = candidate.word(word)
        if not value:
            total['missing'] += 1
            continue
        if kind == 2:
            total['canonical'] += 1
            continue
        if kind != 1:
            raise ValueError('Unexpected generated word type')
        total['words'] += 1
        exact = value in reference
        folded = fold_foreign_yoon(value) in {fold_foreign_yoon(x) for x in reference}
        total['exact'] += exact
        total['folded_yoon'] += folded
        matches[word] = (exact, folded)
    return total, matches


def main():
    from audit_independent_source_kana import KanaCandidate, StopConsensusCandidate

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('jmdict', 'jtca', 'library', 'model', 'cmu-index', 'oov-model'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--curated-model', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    references = {
        'jmdict': source_pairs(load_rows(args.jmdict, 'gairaigo_combined', JMDICT_SHA256), 'jmdict'),
        'jtca': source_pairs(load_rows(args.jtca, 'katakana_guide', JTCA_SHA256), 'jtca'),
    }
    candidates = {
        'voicevox': KanaCandidate(args.library, args.model, model_origin='voicevox'),
        'voicevox_final_vowels': KanaCandidate(args.library, args.model, args.cmu_index,
                                               args.oov_model, method='source_final_vowels',
                                               model_origin='voicevox'),
    }
    if args.curated_model:
        candidates.update({
            'curated': KanaCandidate(args.library, args.curated_model, model_origin='curated'),
            'curated_final_vowels': KanaCandidate(args.library, args.curated_model, args.cmu_index,
                                                  args.oov_model, method='source_final_vowels',
                                                  model_origin='curated'),
        })
        candidates['curated_stop_consensus'] = StopConsensusCandidate(
            candidates['curated_final_vowels'], candidates['voicevox_final_vowels'])
    report = {'sources': {}, 'cross_source': {}, 'user_cases': {}}
    for name, entries in references.items():
        results, matches = {}, {}
        for candidate_name, candidate in candidates.items():
            results[candidate_name], matches[candidate_name] = score(candidate, entries)
        old = matches['voicevox']
        for candidate_name in candidates:
            if candidate_name == 'voicevox':
                continue
            new = matches[candidate_name]
            common = old.keys() & new.keys()
            results['paired_' + candidate_name] = {
                'words': len(common),
                'gained_exact': sum(not old[w][0] and new[w][0] for w in common),
                'lost_exact': sum(old[w][0] and not new[w][0] for w in common),
            }
        if args.curated_model:
            old, new = matches['curated_final_vowels'], matches['curated_stop_consensus']
            common = old.keys() & new.keys()
            results['paired_consensus_vs_curated_final'] = {
                'words': len(common),
                'gained_exact': sum(not old[w][0] and new[w][0] for w in common),
                'lost_exact': sum(old[w][0] and not new[w][0] for w in common),
            }
            old, new = matches['voicevox_final_vowels'], matches['curated_stop_consensus']
            common = old.keys() & new.keys()
            results['paired_consensus_vs_voicevox_final'] = {
                'words': len(common),
                'gained_exact': sum(not old[w][0] and new[w][0] for w in common),
                'lost_exact': sum(old[w][0] and not new[w][0] for w in common),
            }
        report['sources'][name] = results
    shared = {w for w in references['jmdict'].keys() & references['jtca'].keys()
              if split_for_validation(w)}
    report['cross_source'] = {
        'held_words_shared': len(shared),
        'held_words_with_common_spelling': sum(bool(references['jmdict'][w] & references['jtca'][w])
                                               for w in shared),
        'held_words_without_common_spelling': sum(not (references['jmdict'][w] & references['jtca'][w])
                                                  for w in shared),
    }
    for name, candidate in candidates.items():
        windows, upper = candidate.word('windows'), candidate.word('Windows')
        he, upper_he = candidate.word('he'), candidate.word('HE')
        report['user_cases'][name] = {'windows_case_equal': windows == upper,
                                      'windows_is_canonical': windows[2] == 2,
                                      'he_case_equal': he == upper_he}
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.write_text(rendered, encoding='utf8')
    print(rendered, end='')


if __name__ == '__main__':
    main()
