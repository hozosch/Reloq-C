"""Optional UniDic 2.1.2 input for the standalone Japanese dictionary.

Only the offline generator reads this file. The BSD notice for the data
in unidic-lite 1.0.8 is reproduced in NOTICE.
"""
from collections import defaultdict
import csv
import hashlib
import mmap
import re
import struct

from generate_japanese_naist import (
    UNSPECIFIED, connection_features, encode, lexical_connections, planner_flags,
)
from japanese_native_index import BEFORE_ENDING, HEAD, ISOLATED, SCOPED_NAME, TAIL

DIGEST = '122c4c91f026bf4b65bbe2dfd8b9f8eeb6ab56d8eb2a7287a68bca75708ba513'


def features(path):
    """Read the UTF-8 feature block of this exact MeCab system dictionary."""
    with path.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise ValueError('Unexpected UniDic sys.dic')
        # The header precedes the double array, token records and features.
        header = struct.Struct('<10I32s')
        fields = header.unpack_from(data)
        start = header.size + fields[6] + fields[7]
        if start + fields[8] != len(data):
            raise ValueError('Unexpected UniDic feature block')
        for _ in range(fields[3]):
            end = data.find(b'\0', start)
            if end <= start:
                raise ValueError('Missing UniDic record')
            text = data[start:end].decode('utf-8')
            row = next(csv.reader([text])) if '"' in text else text.split(',')
            if len(row) != 26:
                raise ValueError('Unexpected UniDic column count')
            # See dicrc for orth, part of speech, pron and aType.
            yield row[8], (*row[:4], row[9], row[23])
            start = end + 1
        if start != len(data):
            raise ValueError('Unconsumed UniDic records')


def unanimous(entries):
    """Require one noun class, pronunciation and single downstep."""
    if not entries or any(r[0] != '名詞' or r[1] not in ('普通名詞', '固有名詞')
                          for r in entries):
        return None
    options = {(r[1], r[4], r[5]) for r in entries}
    if len(options) != 1:
        return None
    kind, kana, pitch = options.pop()
    if not re.fullmatch('[ァ-ヶー]{1,30}', kana) or not pitch.isdigit():
        return None
    return kind, kana, int(pitch)


def name_role(role, detail):
    if role == '人名' and detail in ('姓', '名'):
        return role, detail
    if role in ('地域', '地名'):
        return '地域', '一般'
    return '一般', '*'


def corroborate(options, groups, naist):
    """Where NAIST has entries, require agreement including the name role."""
    present, match = set(), set()
    roles = defaultdict(set)
    for row in naist:
        w = row[0]
        if w not in options:
            continue
        present.add(w)
        kind, kana, accent = options[w]
        if (row[4] != '名詞' or (row[5] == '固有名詞') != (kind == '固有名詞')
                or row[12] != kana or row[13].partition('/')[0] != str(accent)):
            continue
        if kind == '固有名詞':
            roles[w].add(name_role(row[6], row[7]))
        else:
            match.add(w)
    for w, shared in roles.items():
        # A place and a family name may happen to sound alike. Keep only
        # attested connections, e.g. do not import a surname for 三代.
        groups[w] = {r for r in groups[w] if name_role(r[2], r[3]) in shared}
        if groups[w]:
            match.add(w)
    for word in present - match:
        del options[word]


def scoped_name(entries, analyses):
    """Limit a preferred reading to an isolated name or an explicit surname."""
    if not entries or not analyses or any(r[:2] != ('名詞', '固有名詞') for r in entries):
        return None
    if any(row[4:6] != ['名詞', '固有名詞'] for row in analyses):
        return None
    lowest = min(int(row[3]) for row in analyses)
    best = [row for row in analyses if int(row[3]) == lowest]
    readings = {(row[12], row[13].partition('/')[0]) for row in best}
    if len(readings) != 1:
        return None
    kana, pitch = readings.pop()
    if not pitch.isdigit() or not re.fullmatch('[ァ-ヶー]{1,30}', kana):
        return None
    # The gap is a conservative selection rule for the pinned NAIST
    # costs. Never choose between closely competing pronunciations.
    if any(row[12] != kana and int(row[3]) - lowest < 1500 for row in analyses):
        return None
    roles = {name_role(row[6], row[7]) for row in best}
    roles &= {name_role(r[2], r[3]) for r in entries
              if r[4] == kana and pitch in r[5].split(',')}
    if not roles:
        return None
    isolated = all(r[4] == kana for r in entries)
    family = ('人名', '姓')
    surname = (family in roles
               and all(r[4] == kana for r in entries if r[2:4] == family)
               and all(row[12] == kana for row in analyses if tuple(row[6:8]) == family))
    if isolated or surname:
        return kana, int(pitch), roles, isolated, surname


def scoped_names(groups, words, rows, name_boundary):
    # Collect before corroborate() narrows the name roles. Leave
    # administrative suffixes available for the postal dictionary.
    pending = {w: [] for w, entries in groups.items()
               if w not in words and not name_boundary(w) and w[-1] not in '市町村郡区'
               and re.fullmatch('[一-鿿々]{2,6}', w)
               and all(r[:2] == ('名詞', '固有名詞') for r in entries)}
    for row in rows:
        if row[0] in pending:
            pending[row[0]].append(row)
    return {w: choice for w, analyses in pending.items()
            if (choice := scoped_name(groups[w], analyses))}


def noun(word, kind, sounds, accent, roles):
    """Map the noun to the planner's existing connection rules."""
    if kind == '固有名詞':
        # Only the connection attributes depend on this priority.
        order = [('人名', '姓'), ('人名', '名'), ('地域', '一般'), ('一般', '*')]
        head = ['名詞', '固有名詞', *min(roles, key=order.index), '*', '*']
        pos = 126
    else:
        pos = 0
        head = ['名詞', '一般', '*', '*', '*', '*']
    n = len(sounds)
    flags = planner_flags(word, n, pos, head)
    flags = lexical_connections(word, n, pos, head, compound=False, conditional=False,
                                flags=flags)
    x, y = connection_features(*flags, pos, n, len(word))
    return bytes([x, y, pos, accent]) + sounds


# Reviewed choices among independently documented accents. UniDic lists
# both 0 and 1 for 電車, and 2 for both the name and place 高梨.
REVIEWED = {
    '電車': ('普通名詞', 'デンシャ', 1), '高梨': ('固有名詞', 'タカナシ', 2),
    '振り当て': ('動詞', 'フリアテ', 4), '立てかけ': ('動詞', 'タテカケ', 4),
    '縫い上げ': ('動詞', 'ヌイアゲ', 4), '読み上げ': ('動詞', 'ヨミアゲ', 0),
    '塞き止め': ('動詞', 'セキトメ', 0),
    '受け入れ': ('動詞', 'ウケイレ', 0), '受けいれ': ('動詞', 'ウケイレ', 0),
    '受入れ': ('動詞', 'ウケイレ', 0), '受け付け': ('動詞', 'ウケツケ', 0),
    '書きつけ': ('動詞', 'カキツケ', 4),
    '受付け': ('動詞', 'ウケツケ', 0), '蒔田': ('固有名詞', 'マキタ', 1),
}


def reviewed_accent(group, entries, choice, sounds):
    """No changes to morae, other analyses, word class or connection flags."""
    kind, kana, accent = choice
    if not group or not entries or not 0 <= accent <= len(sounds):
        return group
    p = group[0]
    if len(group) > 1 and not (kind == '動詞' and p[2] == BEFORE_ENDING
                               and all(q[2] in (0, 1, 3) and q[4:] == sounds for q in group[1:])):
        return group
    classes = {'普通名詞': (0,), '固有名詞': (126, ISOLATED), '動詞': (20, BEFORE_ENDING)}
    if p[2] not in classes[kind] or p[4:] != sounds:
        return group
    if kind == '動詞':
        # The independent noun 読み上げ has its own accent. Only the
        # verb rows can support a change to an ichidan stem.
        entries = [r for r in entries if r[0] == '動詞']
    elif any(r[:2] != ('名詞', kind) for r in entries):
        return group
    if not entries or not all(r[4] == kana and str(accent) in r[5].split(',') for r in entries):
        return group
    return (p[:3] + bytes([accent]) + sounds,) + group[1:]


def verb_accents(stems, groups, rows):
    """Only take a full verb's accent when both UniDic forms confirm it."""
    lemmas = defaultdict(set)
    for row in rows:
        word = row[0]
        if (word.endswith('る') and word[:-1] in stems and row[10] == word
                and row[4:6] == ['動詞', '自立'] and row[8:10] == ['一段', '基本形']):
            lemmas[word[:-1]].add((row[12], row[13].partition('/')[0]))
    choices = {}
    for w, forms in lemmas.items():
        if len(forms) != 1:
            continue
        kana, accent = next(iter(forms))
        if not kana.endswith('ル') or not accent.isdigit():
            continue
        for word, pron in ((w, kana[:-1]), (w + 'る', kana)):
            evidence = {(r[4], r[5]) for r in groups.get(word, ()) if r[0] == '動詞'}
            if evidence != {(pron, accent)}:
                break
        else:
            choices[w] = ('動詞', kana[:-1], int(accent))
    return choices


def compound_boundaries(words, added):
    """Mark overlapping AB + C and A + BC without deleting either noun."""
    # Restrict C to productive nominal suffixes. A name or verb in BC
    # must not suppress a reading, nor may BC itself displace another AB.
    tails = {w for w in added if re.fullmatch('[一-鿿][化性製法系糖書管差画層表痛]', w)
             and words[w][0][2] == 0}
    middle = {w[0] for w in tails}
    heads = {w for w, group in words.items() if len(w) == 2 and w[1] in middle
             and w not in added and re.fullmatch('[一-鿿]{2}', w)
             and any(p[2] in (0, 1, 3) for p in group)}
    return dict.fromkeys(heads, HEAD) | dict.fromkeys(tails, TAIL)


def supplement(words, naist, source, supported, name_boundary):
    stems = {w for w, group in words.items() if group[0][2] == BEFORE_ENDING}
    needed = stems | {w + 'る' for w in stems} | REVIEWED.keys()
    groups = defaultdict(set)
    for w, entry in features(source):
        if w in words and w not in needed:
            continue
        if len(w) >= 2 and re.search('[一-鿿]', w) and supported(w):
            groups[w].add(entry)
    options = {}
    for w, entries in groups.items():
        if w in words:
            continue
        choice = unanimous(entries)
        if choice and not (choice[0] == '固有名詞' and name_boundary(w)):
            options[w] = choice
    with naist.open(encoding='utf-8', newline='') as stream:
        names = scoped_names(groups, words, csv.reader(stream), name_boundary)
    with naist.open(encoding='utf-8', newline='') as stream:
        corroborate(options, groups, csv.reader(stream))
    with naist.open(encoding='utf-8', newline='') as stream:
        choices = verb_accents(stems, groups, csv.reader(stream)) | REVIEWED
    encoded = encode([*(choice[1] for choice in (*options.values(), *choices.values())),
                      *(choice[0] for choice in names.values())])
    added = set()
    for w, (kind, kana, accent) in options.items():
        sounds = encoded[kana]
        if 1 <= len(sounds) <= 15 and UNSPECIFIED not in sounds and accent <= len(sounds):
            roles = {name_role(r[2], r[3]) for r in groups[w]}
            words[w] = (noun(w, kind, sounds, accent, roles),)
            added.add(w)
    for w, choice in choices.items():
        if w in words:
            words[w] = reviewed_accent(words[w], groups[w], choice, encoded[choice[1]])
    boundaries = compound_boundaries(words, added)
    for w, (kana, pitch, roles, isolated, surname) in names.items():
        sounds = encoded[kana]
        if w in words or not 1 <= len(sounds) <= 15 or UNSPECIFIED in sounds or pitch > len(sounds):
            continue
        profile = noun(w, '固有名詞', sounds, pitch, roles)
        # Only plain kanji with an unused second connection byte qualify.
        # The lookup consumes the flags before passing the name on.
        if profile[1] == 0:
            flags = int(isolated) | (int(surname) << 1)
            words[w] = (bytes([profile[0], flags, SCOPED_NAME]) + profile[3:],)
    return boundaries
