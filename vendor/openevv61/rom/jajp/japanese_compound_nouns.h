/* Productive noun compounds in the direct Japanese dictionary only.
   Use one attested stem and one affix. Never call the planner recursively. */
static uint16_t jp_noun_char(const uint8_t *in, int i)
{
    const uint8_t *s = (const uint8_t *)IC_CHAR(in, i);
    return reloq_jp_sjis_pair_to_unicode(s[0], s[1]);
}

static int jp_noun_edge(uint16_t c)
{
    switch (c) {
    case u'に': case u'で': case u'の': case u'が': case u'を': case u'は':
    case u'へ': case u'も': case u'と': case u'や': return 1;
    default: return 0;
    }
}

static int jp_noun_root(const uint8_t *in, int start, int end, int continuative,
                        struct jp_candidate *root)
{
    uint32_t offset = 0, span = japanese_words[0].size - 1;
    const uint8_t *p = NULL, *limit = NULL;
    if (start < 0 || start >= end || end > IC_COUNT_AT(in) || end - start > 10) return 0;
    for (int i = start; i < end; ++i) {
        if (!span) return 0;
        p = japanese_word_node(i - start, offset, span, ju_MakeUshort(IC_CHAR(in, i)),
                               &offset, &span, &limit, NULL);
        if (!p) return 0;
    }
    /* 0 and 1 mark nouns, 3 adjectival stems and 126 proper names.
       Reject ambiguous readings rather than guessing between them. */
    int found = 0;
    while (p < limit) {
        struct jp_candidate row;
        p = jp_read_candidate(p, limit, &row);
        if (!p) return 0;
        unsigned cls = row.attributes[2];
        if (cls == JP_VERB_HEAD) {
            /* Only お before an actual continuative can use the verb record. */
            if (!continuative) continue;
            *root = row;
            return 1;
        }
        if (continuative && cls != 0 && cls != 1) continue;
        if (cls != 0 && cls != 1 && cls != 3 && cls != 126) return 0;
        if (found && (root->length != row.length ||
                      memcmp(root->morae, row.morae, row.length))) return 0;
        *root = row;
        found = 1;
    }
    return found;
}

static int jp_noun_pair(const uint8_t *in, int start, int end, const uint16_t *pairs)
{
    if (end - start != 2) return 0;
    uint16_t a = jp_noun_char(in, start), b = jp_noun_char(in, start + 1);
    while (pairs[0] && pairs[1]) {
        if (a == pairs[0] && b == pairs[1]) return 1;
        if (!pairs[2]) break;
        pairs += 3; /* Two characters and a space. */
    }
    return 0;
}

static int jp_noun_boundary(const uint8_t *in, int at)
{
    int left = IC_COUNT_AT(in) - at;
    if (!left) return 1;
    uint16_t c = jp_noun_char(in, at);
    if (jp_noun_edge(c)) return 1;
    if (c == u'く' && left >= 4)
        return jp_noun_char(in, at+1) == u'だ' && jp_noun_char(in, at+2) == u'さ' &&
               jp_noun_char(in, at+3) == u'い';
    if (c == u'し' && left >= 2) {
        uint16_t next = jp_noun_char(in, at+1);
        return next == u'ま' || next == u'た' || next == u'て';
    }
    return 0;
}

/* お読み, お届け and similar nominal uses of a continuation form.
   Keep the longest supported stem, with any following particle separate. */
static int jp_polite_stem(const uint8_t *in, int at, int known, struct jp_candidate *out,
                          uint8_t *speech, unsigned *hira)
{
    int after = at + 1, kana = 0;
    while (after < IC_COUNT_AT(in) && after - at < 10 &&
           (IC_KIND_AT(in, after) == KIND_KANJI || IC_KIND_AT(in, after) == KIND_HIRAGANA)) {
        kana += IC_KIND_AT(in, after) == KIND_HIRAGANA;
        ++after;
    }
    for (; kana && after - at >= 3 && after > known; --after) {
        /* A complete entry such as お側 followed by が takes precedence
           over a second dictionary entry spanning the particle (側が). */
        if (after == known + 1 && jp_noun_edge(jp_noun_char(in, known))) return 0;
        struct jp_candidate root;
        if (jp_noun_boundary(in, after) && jp_noun_root(in, at+1, after, 1, &root)) {
            /* The interjection お助け keeps its separate opening. */
            if (jp_noun_pair(in, at+1, after, u"助け")) return 0;
            if (!root.length || root.length >= JP_MAX_MORAE) return 0;
            speech[0] = jp_mora(JP_VOWEL, JP_O);
            memcpy(speech + 1, root.morae, root.length);
            /* The nominal 言い in お言いつけ has two separate イ morae.
               The independent verb still uses its ordinary pronunciation. */
            if (root.length >= 2 && jp_noun_char(in, at+1) == u'言' &&
                jp_noun_char(in, at+2) == u'い' &&
                speech[1] == jp_mora(JP_VOWEL, JP_I) && speech[2] == jp_length(JP_I))
                speech[2] = speech[1];
            *hira = 1 + kana;
            *out = (struct jp_candidate){speech, root.length + 1, 0, {0, 0, 0}};
            return after - at;
        }
        kana -= IC_KIND_AT(in, after - 1) == KIND_HIRAGANA;
    }
    return 0;
}

/* A competing final noun can require a different reading or a doubled
   consonant. For example, prefer 洋 + 食器 and 吹奏 + 楽器. */
static int jp_noun_overlap(const uint8_t *in, int end, uint16_t last)
{
    switch (last) {
    case u'下': case u'剤': case u'品': case u'器': case u'度': case u'所':
    case u'性': case u'国': case u'体': case u'人': case u'地': case u'日':
    case u'家': case u'橋': case u'語': case u'業': case u'店':
    case u'社': case u'車': case u'員':
    case u'林': case u'線': case u'量': case u'金': {
        struct jp_candidate other;
        return jp_noun_root(in, end-2, end, 0, &other);
    }
    case u'者':
        return jp_noun_pair(in, end-2, end, u"学者 読者 患者");
    default: return 0;
    }
}

static const struct jp_noun_affix *jp_noun_ending(const uint8_t *in, int at, int end,
                                                  unsigned cls, uint16_t last)
{
    const struct jp_noun_affix *suffix = NULL;
    for (unsigned i = 0; i < sizeof jp_noun_suffixes / sizeof *jp_noun_suffixes; ++i) {
        if (jp_noun_suffixes[i].letter == last) {
            suffix = &jp_noun_suffixes[i];
            break;
        }
    }
    if (!suffix || jp_noun_overlap(in, end, last)) return NULL;
    if (cls == 126 && last != u'店' && last != u'口' && last != u'橋' &&
        last != u'港' && last != u'様' && last != u'線' && last != u'林')
        return NULL;
    if (last == u'下' && cls != 1) return NULL;
    int stop = end - 1;
    /* Keep the established analysis of these compounds, including the
       final accent of 措置費 that surfaces before a following particle. */
    if ((last == u'費' && jp_noun_pair(in, at, stop, u"措置")) ||
        (last == u'量' && jp_noun_pair(in, at, stop, u"拠出")) ||
        (last == u'度' && jp_noun_pair(in, at, stop, u"寄与"))) return NULL;
    uint16_t prev = jp_noun_char(in, end-2);
    switch (last) {
    case u'人':
        /* Contracting parties and office holders usually take ニン.
           Origin, residence and group membership can take ジン. */
        if (jp_noun_pair(in, at, stop, u"日出 色目")) return NULL;
        if (jp_noun_pair(in, at, stop, u"国際 宇宙 企業 金融 移住 在留 帰化 越境 放送 職業 "
                                      u"文化 社会 経済 財界")) return &jp_noun_jin;
        break;
    case u'橋':
        /* Named bridges generally use バシ, bridge types use キョー. */
        if (jp_noun_pair(in, at, stop, u"小天 鹿浜")) return NULL;
        if (cls == 1 || prev == u'道' || jp_noun_pair(in, at, stop, u"天然 空中 道路 関門 蓬莱"))
            return &jp_noun_bridge;
        break;
    case u'口':
        if (prev == u'人' || prev == u'気') return NULL;
        if (jp_noun_pair(in, at, stop, u"下水 取水 汚水 子宮 噴射")) return &jp_noun_opening;
        break;
    case u'家':
        if (prev == u'爵' || prev == u'宮' || jp_noun_pair(in, stop-2, stop, u"太子"))
            return &jp_noun_family;
        if (jp_noun_pair(in, at, stop, u"陰陽 有職 男色")) return NULL;
        break;
    case u'車':
        if (jp_noun_pair(in, at, stop, u"摩擦")) return &jp_noun_wheel;
        break;
    case u'地':
        /* Fabric uses ジ, unlike geographical チ. */
        if (jp_noun_pair(in, at, stop, u"木綿 浴衣 生絹 毛織 深雪")) return NULL;
        break;
    case u'日':
        if (jp_noun_pair(in, at, stop, u"稼働 営業")) return &jp_noun_interval;
        if (jp_noun_pair(in, at, stop, u"受注 恒星")) return NULL;
        break;
    case u'薬':
        if (jp_noun_pair(in, at, stop, u"風邪 世帯 胃腸 頭痛")) return &jp_noun_medicine;
        break;
    case u'室':
        if (jp_noun_char(in, at) == u'御') return NULL;
        break;
    case u'語':
        if (prev == u'物' || jp_noun_pair(in, at, stop, u"頭字")) return NULL;
        break;
    case u'社':
        if (jp_noun_pair(in, at, stop, u"攻玉 木耳")) return NULL;
        break;
    case u'店':
        if (stop - at == 3 && jp_noun_char(in, at) == u'小' &&
            jp_noun_pair(in, at+1, stop, u"間物")) return NULL;
        break;
    case u'力':
        if (prev == u'応' || jp_noun_pair(in, at, stop, u"神通 誓願 念仏")) return NULL;
        break;
    case u'体':
        if (jp_noun_pair(in, at, stop, u"硝子")) return NULL;
        break;
    case u'値':
        if (jp_noun_pair(in, at, stop, u"最高 最安 小売")) return NULL;
        break;
    case u'国':
        if (jp_noun_pair(in, at, stop, u"赤道")) return NULL;
        break;
    case u'集':
        if (jp_noun_pair(in, at, stop, u"古今 宝物 山家 拾玉 水沫")) return NULL;
        break;
    }
    if (last == u'者') {
        /* Descriptions of character normally take モノ. Roles take シャ. */
        if (jp_noun_pair(in, at, stop, u"修行 修験 意見")) return NULL;
        if ((cls == 3 && !jp_noun_pair(in, at, stop, u"年少 年長 有力 適格")) ||
            jp_noun_pair(in, at, stop, u"乱心 前科 夫婦 弱輩 愛嬌 愛敬 横着 無宿 若輩"))
            return &jp_noun_mono;
    }
    if (last == u'所') {
        if (jp_noun_pair(in, at, stop, u"勝負 将棋 武者")) return NULL;
        if (jp_noun_pair(in, at, stop, u"作業 停泊 収容 取引 実習 工作 工業 放送 "
                                      u"相談 給油 補導 製油 製鋼 鉄工 鐵工"))
            return &jp_noun_jo;
    }
    if (last == u'筋' && jp_noun_pair(in, at, stop, u"大胸 梨状 縫工 肋間 菱形"))
        return &jp_noun_kin;
    return suffix;
}

static unsigned jp_suffix_accent(const uint8_t *in, int at, int end,
                                 const struct jp_noun_affix *suffix,
                                 const struct jp_candidate *root)
{
    if (suffix == &jp_noun_medicine) return root->length + 1;
    /* Some nouns keep the accent on the stem before 剤. This also
       affects the break between a following particle and a predicate. */
    if (suffix->flat && (suffix->letter != u'剤' ||
                         !jp_noun_pair(in, at, end-1, u"安定 接着"))) return 0;
    unsigned n = root->length;
    const uint8_t *s = root->morae;
    if (n > 1 && (s[n-1] / 8 == JP_LONG || s[n-1] == 0xfe || s[n-1] == YOMI_SOKUON ||
        (suffix->letter != u'港' && s[n-1] == jp_mora(JP_VOWEL, JP_I) && s[n-2] % 8 == JP_A)))
        --n;
    return n;
}

/* The caller has already searched for complete dictionary spellings.
   Only extend a shorter match at a word boundary. */
static int jp_compound_noun(const uint8_t *in, int at, int known, struct jp_candidate *out,
                            uint8_t *speech, unsigned *hira)
{
    int count = IC_COUNT_AT(in);
    if (at < 0 || at > count - 2 || known >= count ||
        (at && !jp_noun_edge(jp_noun_char(in, at-1)))) return 0;
    uint16_t first = jp_noun_char(in, at);
    if (IC_KIND_AT(in, at) != KIND_KANJI && first != u'お' && first != u'ご') return 0;
    if (IC_KIND_AT(in, at + 1) != KIND_KANJI) return 0;
    if (first == u'お') {
        int length = jp_polite_stem(in, at, known, out, speech, hira);
        if (length) return length;
    }
    int end = at + 1;
    while (end < count && end - at < 10 && IC_KIND_AT(in, end) == KIND_KANJI) ++end;
    if ((end - at < 3 && first != u'お') || known >= end ||
        (end < count && !jp_noun_boundary(in, end))) return 0;

    const struct jp_noun_affix *prefix = NULL, *suffix = NULL;
    for (unsigned i = 0; i < sizeof jp_noun_prefixes / sizeof *jp_noun_prefixes; ++i)
        if (jp_noun_prefixes[i].letter == first) prefix = &jp_noun_prefixes[i];
    struct jp_candidate root;
    unsigned pitch;
    if (prefix && jp_noun_root(in, at+1, end, 0, &root)) {
        if (root.attributes[2] > 1 || root.length + prefix->length > JP_MAX_MORAE) return 0;
        if (end - at == 2) {
            if (root.attributes[2] != 0) return 0;
            /* Use a single kanji only for everyday nouns with the
               same reading in isolation and after お. */
            switch (jp_noun_char(in, at+1)) {
            case u'米': case u'水': case u'酒': case u'魚': case u'餅': case u'芋':
            case u'酢': case u'皿': case u'耳': case u'手': case u'腕': case u'声':
            case u'咳': case u'尻': case u'骨': case u'顔': case u'心': case u'孫':
            case u'車': case u'馬': case u'色': case u'宿': case u'墓': case u'歳':
                pitch = 0;
                break;
            case u'匙': case u'乳': case u'肉': case u'塩': case u'豆': case u'薬':
            case u'体': case u'机': case u'鞄': case u'袖':
                pitch = 2;
                break;
            default: return 0;
            }
        } else if (first == u'各' || first == u'現') {
            if (root.accent || root.attributes[2] || known > at+1) return 0;
            pitch = 1;
        } else if (first == u'未' || first == u'諸' || first == u'主') {
            pitch = 2;
        } else if (first == u'元') {
            /* Former office or title. Leave other uses of 元 alone. */
            switch (jp_noun_char(in, end-1)) {
            case u'長': case u'相': case u'員': case u'官': case u'師': case u'優':
            case u'役': case u'僚': case u'監': case u'将': case u'督': case u'者':
            case u'頭': case u'裁': case u'任': case u'諭': case u'授': case u'軍':
            case u'人': case u'掌': case u'取': case u'告': case u'生': break;
            default: return 0;
            }
            pitch = 1;
        } else {
            if (first == u'ご' && jp_noun_pair(in, at+1, end, u"教示 住居 用件")) return 0;
            pitch = root.accent == 1 ? 2 : 0;
            if (jp_noun_pair(in, at+1, end, u"茶碗 名前 電話 仕事 時間 値段 名刺 指導 支援 返事 夫人")) pitch = 2;
            if (jp_noun_pair(in, at+1, end, u"住所 住職")) pitch = 0;
        }
        memcpy(speech, prefix->speech, prefix->length);
        memcpy(speech + prefix->length, root.morae, root.length);
    } else {
        if (IC_KIND_AT(in, at) != KIND_KANJI || known != end - 1 ||
            !jp_noun_root(in, at, end-1, 0, &root)) return 0;
        suffix = jp_noun_ending(in, at, end, root.attributes[2], jp_noun_char(in, end-1));
        if (!suffix || root.length + suffix->length > JP_MAX_MORAE) return 0;
        pitch = jp_suffix_accent(in, at, end, suffix, &root);
        memcpy(speech, root.morae, root.length);
        memcpy(speech + root.length, suffix->speech, suffix->length);
        /* Coalesce the repeated /i/ of e.g. 組合 + 員 into a long vowel. */
        if (suffix->letter == u'員' && root.length && speech[root.length-1] % 8 == JP_I &&
            jp_noun_pair(in, at, end-1, u"組合 修理 巡視 従事"))
            speech[root.length] = jp_length(JP_I);
    }
    unsigned n = root.length + (suffix ? suffix->length : prefix->length);
    *out = (struct jp_candidate){speech, n, pitch, {0, 0, 0}};
    *hira = first == u'お' || first == u'ご';
    return end - at;
}
