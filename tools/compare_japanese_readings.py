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


def compound_inputs(fragments):
    """Probe the inflection boundary, including the control spelling なおす."""
    heads = ('読み 聞き 話し 書き 作り 食べ 考え 答え 見 出 起き 生き 走り 追い 立ち 調べ 打ち 歩き 働き '
             '捜し 探し 覚え 笑い 言い 行き 寝 泣き 読み上げ 聴き 書き直し 取り 乗り 見せ 休み 使い '
             '呼び 飛び 学び 始め').split()
    forms = [
        ('続け つづけ 始め はじめ 終え 損ね', 'る れば た。 ます。 ない。', 'れ'),
        ('終わ', 'る り れば った。 ります。 らない。', ''),
        ('直 なお 尽く つく', 'す せば した。 します。 さない。', 'せ'),
    ]
    return [head + tail + ending for tails, full, short in forms
            for tail in tails.split() for head in heads
            for ending in (short if fragments else full).split()]


def compound_contexts():
    """Exercise phrase boundaries and unrelated spellings in running text."""
    words = [prefix + word + '。' for prefix in ('本を', '昨日から', 'もう一度')
             for word in compound_inputs(False) if word.endswith(('る', 'す'))]
    words += ['本を' + stem + ending + '。'
              for stem in ('読み始め', '読み続け', '読み終え', '読みはじめ', '読みつづけ',
                           '食べ続け', '話し始め', '書き始め', '見始め', '聞き続け')
              for ending in ('るといい', 'ればよい', 'てください', 'るな', 'ません',
                             'たいです', 'よう', 'ました', 'たら', 'られる')]
    words += ['書き', '書きました。', '書き始めました。', '本を読み続けた。', '聞き直す。',
              '読み終えれば。', '食べ続ける。', 'メモ書き', 'お触れ書き', '直書き', '後書き',
              '走り書き', '裏書き', '直後', '聞き取り', '三次', '小金井市', '上野市']
    words += [name + ending for name in ('渋谷', '中川', '岡田', '岩田', '福田', '佐賀')
              for ending in ('', 'さん', 'さんは', 'さんが来た。', 'さんぽ', 'の')]
    return words


def noun_compounds():
    """Exercise noun boundaries, productive forms and competing analyses."""
    stems = ('注射器 救命器 暖房器 変換器 測定器 計測器 充電器 発電機 計算機 電動機 読書量 大容量 参加費 使用料 '
             '購入費 措置費 交通費 授業料 発生率 視聴率 使用率 支持率 成功率 利用率 著作権 選挙権 権利者 '
             '利用者 使用者 読者 管理者 申請者 操作者 担当者 受信者 質問者 技術者 初心者 作業者 利用者様 '
             '高齢者 労働者 障害者 弱視者 当事者 弱者 研究者 学者 解読者 科学者 急患者 患者 教育者 '
             '不精者 利口者 頑固者 乱心者 若輩者 年少者 有力者 実力者 '
             '坂出港 船浮港 柳井港 成田空港 長崎港 横浜港 神戸港 到着港 貿易港 '
             '管理下 支配下 土俵下 線路下 取引所 郵便局 事業所 営業所 試験所 相談所 工場 作業所 保健所 '
             '農産品 不良品 製品 新製品 鉄製品 資本金 基本金 回数 申込金 回線 電線 山手線 逆光線 '
             '大胸筋 政府筋 関係筋 情報筋 薬剤 注射剤 接着剤 安定剤 '
             'お客様 田中様 鈴木様 山田様 皆様 お父様 母親様 お子様 元社長 元首相 元気 元気者 元日 元本 '
             'お仕事 お電話 お名前 お時間 お弁当 お茶 お手数 お願い お知らせ お読み お待ち お返し '
             'お調べ お見舞い お届け お手伝い お言いつけ お言い付け '
             'お米 お水 お肉 お塩 お魚 お皿 お薬 お箸 お酒 お芋 お茶碗 お米屋 お茶 お金 お顔 お声 お手 '
             'お体 お耳 お孫 お腹 お話 お茶漬け お土産 お箸代 お側 お助け お供 お前 お局 お床 お社 お礼 '
             'ご用件 ご教示 ご住所 ご住居 ご指導 ご注文 ご案内 ご利用 ご支援 ご希望 ございます '
             '洋食器 和食器 吹奏楽器 言い付ける 取引 所 品 者 様 器 物 港 著書 人 下 台 筋').split()
    words = [stem + ending for stem in stems
             for ending in ('', 'を', 'は', 'が', 'に', 'の', 'です。', 'があります。')]
    words += ['この' + stem + 'を確認します。' for stem in stems]
    words += [stem + ending
              for stem in ('お読み', 'お届け', 'お知らせ', 'お待ち', 'お伝え', 'お書き', 'お調べ',
                           'お話し', 'お返し', 'お答え', 'ご注文', 'ご利用', 'ご指導', 'ご確認')
              for ending in ('ください。', 'します。', 'しております。', 'でした。', 'になりました。', 'したい。')]
    words += ['利用者の名前を入力します。', '管理者に連絡してください。', '申請者が来た。', '注射器を使う。',
              '参加費を支払う。', '質問者です。', '表示をお読みください。', 'お待ちください。',
              'お電話をお待ちしています。', 'ご利用ありがとうございます。', 'お名前を教えてください。',
              'お願い申し上げます。', 'お読みになった。', '画面読み上げソフト', '読み上げ音声',
              'お米を買いました。', 'お水をください。', 'お側が落ち着きます。', 'お助けください。',
              'お触れ書き', '厚生労働省', '運転免許証', '契約書を読みます。', '小鳥遊さん',
              '月見里さん', '堺市役所', '言い付ける。', 'お言い付けを守る。', '入力された文字列を読み上げます。']
    return list(dict.fromkeys(words))


def noun_boundaries():
    """Probe a short demonstrative expression both alone and before a longer noun."""
    # The independent dictionary has e.g. この先 and この内. The last
    # character can instead belong to the following kanji expression.
    starts = {'この': '世先内分前実度方程節衛辺間際頃', 'その': '原子後日時道間頃',
              'あの': '世', 'どの': '事人方日時物道'}
    phrases = []
    spellings = [w for w in inventory() if re.fullmatch('[一-鿿々]{3,}', w)]
    for prefix, kanji in starts.items():
        phrases.extend(prefix + w + 'の' for w in spellings if w[0] in kanji)
        phrases.extend(prefix + c + tail for c in kanji
                       for tail in ('', 'に', 'と', 'が', 'です。', 'がある。', 'から。', 'の',
                                    'は', 'に行く。', 'に見た。', 'を見て。', 'を渡った。',
                                    'から始めます。', 'の意味。'))
    return list(dict.fromkeys(phrases))


def lost_matches(counts):
    """Count previous exact matches or matching sound sequences lost."""
    same_sounds = ('identical', 'accent only', 'grouping with or without accent')
    return sum(count for key, count in counts.items()
               if key[0] == 'transition' and key[1] in same_sounds
               and (key[2] not in same_sounds or (key[1] == 'identical' and key[2] != key[1])))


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


def changed_contexts(words):
    """Check particles and grouping on every spelling the trial actually changed."""
    return list(dict.fromkeys(text for w in sorted(words)
                              for text in (w + 'を', w + 'です。', w + 'がある。', 'この' + w + 'の')))


def compare(paths, words, collect_changes=False):
    totals, failures, changed = Counter(), [], []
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
                if collect_changes and previous[0] != new:
                    changed.append(word)
                prior = difference(old, previous[0])
                totals['previous', prior] += 1
                totals['transition', prior, result] += 1
    return totals, failures, changed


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


def audio_differences(release, candidate, words):
    """An identical sequence of phonemes can still contain a longer pause."""
    differences = []
    with voices(release, candidate) as cores:
        for core in cores:
            core.set_parameter(SAMPLE_RATE, 3)
        for word in words:
            old, new = (render(core, [EciIndex(1), word, EciIndex(2)]) for core in cores)
            if new[1] != [(1, 0), (2, len(new[0]))] or len(new[0]) % 2 or not new[0].strip(b'\0'):
                raise ValueError(f'Invalid trial audio or indices for {word}')
            if old != new:
                differences.append(word)
    return differences


def compare_audio(paths, words, jobs):
    jobs = min(jobs, len(words))
    with multiprocessing.Pool(jobs) as pool:
        batches = pool.starmap(audio_differences,
                               [(paths[0], paths[1], words[i::jobs]) for i in range(jobs)])
    different = sorted(w for batch in batches for w in batch)
    print(f'{len(words)-len(different)}/{len(words)} identical PCM and indices at 16 kHz')
    if different:
        print(f'First audio differences: {different[:10]}')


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
    mode.add_argument('--compound-verbs', action='store_true',
                      help='Compare inflected compound verbs including kana variants')
    mode.add_argument('--compound-fragments', action='store_true',
                      help='Compare short compound inputs ending in れ or せ separately')
    mode.add_argument('--noun-compounds', action='store_true',
                      help='Check compound nouns, honorifics and particles in context')
    mode.add_argument('--noun-boundaries', action='store_true',
                      help='Check この, その, あの and どの before longer nouns')
    mode.add_argument('--compound-contexts', action='store_true',
                      help='Exercise compounds in phrases and check ambiguous spellings')
    parser.add_argument('--changed-contexts', action='store_true',
                        help='Check four phrases per changed spelling against --previous. '
                           'With --check-audio also compare samples to the reference')
    parser.add_argument('--require-preserved', action='store_true',
                        help='Keep previous exact matches and previously matching sound sequences')
    parser.add_argument('--check-audio', action='store_true',
                        help='Also render every comparable spelling and require nonzero candidate PCM')
    parser.add_argument('--require-compatible', action='store_true',
                        help='Fail for any difference outside the reviewed changes')
    args = parser.parse_args()
    if args.changed_contexts and (not args.previous or args.examples):
        parser.error('--changed-contexts needs --previous and a spelling comparison')
    if args.require_preserved and not args.previous:
        parser.error('--require-preserved needs --previous')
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
    if args.compound_verbs or args.compound_fragments:
        words = compound_inputs(args.compound_fragments)
    elif args.compound_contexts:
        words = compound_contexts()
    elif args.noun_boundaries:
        words = noun_boundaries()
    elif args.noun_compounds:
        words = noun_compounds()
    elif source:
        words = contextual_inputs(source, args.verb_forms is not None)
    else:
        words = inventory()
    changed = check_inputs(paths, words, args, args.changed_contexts)
    if args.changed_contexts:
        phrases = changed_contexts(changed)
        print(f'{len(changed)} changed spellings, {len(phrases)} distinct phrases')
        if phrases:
            if args.check_audio:
                compare_audio(paths, changed, args.jobs)
            check_inputs(paths, phrases, args, False)
            if args.check_audio:
                compare_audio(paths, phrases, args.jobs)


def check_inputs(paths, words, args, collect_changes):
    jobs = min(args.jobs, len(words))
    with multiprocessing.Pool(jobs) as pool:
        results = pool.starmap(compare, [(paths, words[i::jobs], collect_changes) for i in range(jobs)])
    counts = sum((c for c, _, _ in results), Counter())
    failures = sorted(pair for _, batch, _ in results for pair in batch)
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
    if args.require_preserved and lost_matches(counts):
        raise SystemExit(f'{lost_matches(counts)} previously matching plans or sound sequences lost')
    if failures and args.require_compatible:
        raise SystemExit(f'First differences: {failures[:10]}')
    return [word for _, _, group in results for word in group]


if __name__ == '__main__':
    main()
