#!/usr/bin/env python3
"""Locate selected current language data inside ReLoq builds without running them.

Use a matching source tree. Historical comparisons use the existing release
inventories. A byte match is evidence of inclusion, never a licensing verdict.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import zipfile

from audit_issue81_payloads import arrays
from audit_issue81_releases import digest, images
from audit_issue81_settings import MAGIC, ROOT, character_action_copies, inventory, matches

PROVIDER = ROOT / 'vendor/openevv61'


def inputs():
    """Track complete groups, including the rebuilt Japanese spelling banks."""
    yield 'word_actions', PROVIDER / 'src/reloq61_word_actions.inc', r'(english|korean)_action_(words|pairs)'
    yield 'chinese', PROVIDER / 'rom/cjk/reloq_cjk_data.inc', 'chinese_strings|mandarin_literals|mandarin_selected'
    yield 'japanese', PROVIDER / 'rom/jajp/japanese_words.inc', r'japanese_words_\d+'
    for path in sorted((PROVIDER / 'lang').glob('*/delta_sets_*.c')):
        yield 'lookup', path, 'set_table|act_table|setent_store|actent_store'


def probes():
    baseline = json.loads((ROOT / 'docs/issue81-release-270.json').read_text(encoding='utf-8'))
    common = set(baseline['common_matches'])
    catalog, payloads = {}, {}
    for group, path, pattern in inputs():
        count = 0
        for name, blob in arrays(path, pattern):
            count += 1
            # Empty descriptors can match arbitrary alignment padding.
            if len(blob) < 64 or not any(blob):
                continue
            key = digest(blob)
            payloads[key] = blob
            row = catalog.setdefault(key, {'group': group, 'size': len(blob),
                                           'in_all_270_images': key in common, 'sources': []})
            row['sources'].append(f'{path.relative_to(ROOT).as_posix()}#{name}')
        if not count:
            raise ValueError(f'No arrays recognized in {path}')
    if {r['group'] for r in catalog.values()} != {'lookup', 'chinese', 'japanese', 'word_actions'}:
        raise ValueError('Missing source group')
    return catalog, payloads


def rule_entries():
    """Count definitions in the mixed rule files. This is a review queue only."""
    result = Counter()
    for path in sorted((PROVIDER / 'lang').glob('*/delta_rules_c??_*.c')):
        tag = path.parent.name
        pattern = rb'^int32_t reloq_' + re.escape(tag.encode()) + rb'_\w+\(void \*state,\s*int32_t p0[^()]*\)\r?$'
        result[tag] += len(re.findall(pattern, path.read_bytes(), re.M))
    if not result:
        raise ValueError('Missing rule sources')
    return dict(result)


def native_images(path):
    if path.suffix.lower() in ('.gz', '.apk', '.nvda-addon', '.zip', '.linda-addon'):
        yield from images(path)
    else:
        yield path.name, path.read_bytes()


def inspect(path, catalog, payloads, settings):
    results = []
    for name, image in native_images(path):
        if not image.startswith(MAGIC):
            raise ValueError(f'Invalid native image: {name}')
        found = [key for key, blob in payloads.items() if blob in image]
        results.append({'input': path.name, 'member': name, 'sha256': digest(image),
                        'historical_settings': sorted(matches(image, settings)),
                        'shared_character_action_copies': character_action_copies(image),
                        'by_group': dict(Counter(catalog[key]['group'] for key in found)),
                        'also_in_all_270_images': sum(catalog[key]['in_all_270_images'] for key in found),
                        'matched': found})
    if not results:
        raise ValueError(f'No core images in {path}')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', type=Path, nargs='+', help='native cores, add-ons, APKs or .tar.gz files')
    parser.add_argument('--require-no-matches', action='store_true',
                        help='exit 1 for any tracked match, including current language data')
    args = parser.parse_args()
    settings = inventory()
    catalog, payloads = probes()
    builds = [item for path in args.paths for item in inspect(path, catalog, payloads, settings)]
    report = {'scope': 'Selected exact sequences only. Distribution rights require separate review.',
              'rule_definitions_in_mixed_sources': rule_entries(),
              'probes': catalog, 'images': builds}
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.require_no_matches and any(b['matched'] or b['historical_settings'] or
                                       b['shared_character_action_copies'] for b in builds):
        return 1
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
