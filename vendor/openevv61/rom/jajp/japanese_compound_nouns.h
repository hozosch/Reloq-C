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
    if (cls == 126 && last != u'路' && last != u'店' && last != u'口' &&
        last != u'橋' && last != u'港' && last != u'様' && last != u'線' && last != u'林')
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
    case u'着':
        /* Only articles of clothing take ギ. Leave arrivals such as 当日着 alone. */
        if (!jp_noun_pair(in, at, stop, u"不断 休養 体操 体育 作業 割烹 労働 外出 室内 家庭 手術 "
                                       u"日常 柔道 海水 稽古 練習 訪問 運動 部屋 野良 防寒 防水 "
                                       u"普段 就寝 水泳 競技 仕事 剣道")) return NULL;
        break;
    case u'物':
        /* Substances and the products of a process take ブツ. Leave
           作物, 人物 and other overlapping compounds to lexical lookup. */
        if (prev == u'作' || prev == u'人' || prev == u'大' || prev == u'織' ||
            jp_noun_pair(in, at, stop, u"御供 秤量 内海")) return NULL;
        if (jp_noun_pair(in, at, stop, u"細工 往来 頂戴 冷蔵 養殖 冷凍 戦争 輸入 "
                                      u"恋愛 翻訳 商売 加工 暗記 完熟 直送 国産"))
            return &jp_noun_thing;
        if (cls == 1 || prev == u'産' || prev == u'泌' || prev == u'化' ||
            jp_noun_pair(in, at, stop, u"内容 形象 忘憂 管状 受寄 固形 古生 自然 可分 "
                                      u"無主 不用 中量 目的 可塑 異常 石造 過剰 懸濁 "
                                      u"標準 郵便 可燃")) break;
        if (jp_noun_pair(in, at, stop, u"婦人 近海 刑事 紳士 戦記 長期 半端 伝記 厄介 "
                                      u"生鮮 噴飯 本場 無地 短期 高級 修羅 年代 邪魔 "
                                      u"露地 盛夏 神事 近代 天然 来年 季節 海外 "
                                      u"国内 歴史 説話 怪談 正月 雑話 好色 白浪 実録 翌日"))
            return &jp_noun_thing;
        return NULL;
    case u'高':
        /* Amounts and totals. Schools and heights are separate uses. */
        if (cls == 1) {
            if (jp_noun_pair(in, at, stop, u"計算 付属")) return NULL;
        } else if (!jp_noun_pair(in, at, stop, u"事業 仮払 借受 全面 割増 土地 売上 売掛 天井 威丈 "
                                              u"年産 手持 歩合 異彩 繰入 買掛 金利")) return NULL;
        break;
    case u'間':
        if (prev == u'時' || prev == u'人' ||
            jp_noun_pair(in, at, stop, u"田舎 西洋 木戸 各戸 工手")) return NULL;
        break;
    case u'中':
        /* Throughout a period or place, as opposed to an activity in progress. */
        if (jp_noun_pair(in, at, stop, u"同年 年内 来年 本年 近所 列島 大学 身体")) return &jp_noun_through;
        if (jp_noun_pair(in, at, stop, u"修業")) return NULL;
        break;
    case u'頃':
    case u'末':
        if (last == u'末' && jp_noun_pair(in, at, stop, u"来年 来月")) return &jp_noun_end;
        /* Require a time expression. 身頃 is part of a garment. */
        if (jp_noun_pair(in, at, stop, u"中旬 吉日")) return NULL;
        switch (prev) {
        case u'月': case u'日': case u'年': case u'期': case u'週': case u'旬':
        case u'春': case u'夏': case u'秋': case u'冬': case u'朝': case u'夜':
        case u'時': case u'代': case u'紀': break;
        default: if (!jp_noun_pair(in, at, stop, u"師走 秋口")) return NULL;
        }
        break;
    case u'時':
        if (jp_noun_pair(in, at, stop, u"御飯 収穫 食事")) return &jp_noun_occasion;
        if (jp_noun_pair(in, at, stop, u"高潮 生下 預入")) return NULL;
        break;
    case u'紙':
        if (prev == u'表') return NULL;
        if (prev == u'目' || jp_noun_pair(in, at, stop, u"障子 化粧 奉書")) return &jp_noun_paper;
        break;
    case u'船':
        if (jp_noun_pair(in, at, stop, u"荷役")) return NULL;
        if (jp_noun_pair(in, at, stop, u"鵜飼 丸木 兄弟 蜜柑 奉書")) return &jp_noun_vessel;
        break;
    case u'路':
        /* Regional roads use ジ. A waterway can contain the noun 水路. */
        if (prev == u'水' || jp_noun_pair(in, at, stop, u"相州 並木 中小 小馬 青梅")) return NULL;
        if (cls == 126 || prev == u'州' || jp_noun_pair(in, at, stop, u"東国 瀬戸 甲斐 陸奥"))
            return &jp_noun_road;
        break;
    case u'場':
        if (jp_noun_pair(in, at, stop, u"炊事 乗降 脱衣 博打 掲示 狩猟")) return &jp_noun_site;
        if (!jp_noun_pair(in, at, stop, u"運動 競技 操車 駐車 水泳 浄水 演芸")) return NULL;
        break;
    case u'内':
        if (jp_noun_pair(in, at, stop, u"仲間 大河")) return NULL;
        break;
    case u'学':
        if (prev == u'力' || jp_noun_pair(in, at, stop, u"体育")) return NULL;
        break;
    case u'部':
        if (jp_noun_pair(in, at, stop, u"左前 下半")) return NULL;
        break;
    case u'級':
        if (prev == u'学' || jp_noun_pair(in, at, stop, u"女王 中高 名主")) return NULL;
        break;
    case u'油':
        if (jp_noun_pair(in, at, stop, u"食品 機械 料理 発酵 大豆")) return NULL;
        break;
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
    uint16_t last = suffix->letter;
    uint16_t prev = jp_noun_char(in, end-2);
    if (last == u'頃' && prev == u'旬') return 0;
    if (suffix == &jp_noun_end) return root->accent;
    if (last == u'部') {
        if (jp_noun_pair(in, at, end-1, u"上座")) return 0;
        if (jp_noun_pair(in, at, end-1, u"外資 全学")) return 1;
    }
    if (last == u'末') {
        if (prev == u'月' && root->accent == 1) return 1;
        if (jp_noun_pair(in, at, end-1, u"今週 今月 去年")) return root->length + 1;
        if (jp_noun_pair(in, at, end-1, u"今年 師走")) return 0;
    }
    if (last == u'式' && jp_noun_pair(in, at, end-1, u"記名 西洋")) return 0;
    if (last == u'箱' && jp_noun_pair(in, at, end-1, u"御祓")) return 0;
    if (last == u'油' && jp_noun_pair(in, at, end-1, u"胚芽")) return 0;
    if (last == u'時' && jp_noun_pair(in, at, end-1, u"指標")) return 0;
    if (last == u'館' && jp_noun_pair(in, at, end-1, u"設置")) return 0;
    if (last == u'畑' && jp_noun_pair(in, at, end-1, u"秘書")) return 0;
    if (last == u'物' && jp_noun_pair(in, at, end-1, u"吐瀉 発見")) return 0;
    if (suffix == &jp_noun_vessel && jp_noun_pair(in, at, end-1, u"兄弟 奉書")) return root->length;
    if (last == u'頃' || last == u'畑' || suffix == &jp_noun_vessel ||
        suffix == &jp_noun_medicine) return root->length + 1;
    if (last == u'高' && jp_noun_pair(in, at, end-1, u"土地 天井 発注 売掛 割増 借受 売買 威丈")) return 0;
    if (last == u'間' && (jp_noun_char(in, at) == u'各' ||
                         jp_noun_pair(in, at, end-1, u"現物"))) return 1;
    if (last == u'紙' && jp_noun_pair(in, at, end-1, u"大手 障子 化粧")) return 0;
    if (last == u'着' && jp_noun_pair(in, at, end-1, u"野良 部屋 割烹")) return 0;
    /* Some nouns keep the stem accent before an otherwise flat ending.
       This can also affect the phrase break after a following particle. */
    if (suffix == &jp_noun_road) {
        if (jp_noun_pair(in, at, end-1, u"房州")) return 1;
        if (jp_noun_pair(in, at, end-1, u"安芸")) return 2;
        if (jp_noun_pair(in, at, end-1, u"陸奥 因幡 奥州")) return 3;
    }
    if (suffix->flat &&
        !(last == u'剤' && jp_noun_pair(in, at, end-1, u"安定 接着")) &&
        !(last == u'証' && jp_noun_pair(in, at, end-1, u"免許 許可")) &&
        !(last == u'船' && jp_noun_pair(in, at, end-1, u"実験 近海 社有")) &&
        !(last == u'中' && jp_noun_pair(in, at, end-1, u"空輸 収集 記事"))) return 0;
    unsigned n = root->length;
    const uint8_t *s = root->morae;
    /* A small group of roots ending in ク or ツ keeps the downstep
       one mora earlier. Other roots, e.g. 教育 before 館, keep ク. */
    if (n > 1 && ((last == u'間' && jp_noun_pair(in, at, end-1, u"開設 顧客")) ||
                  (last == u'館' && jp_noun_pair(in, at, end-1, u"明徳")) ||
                  (last == u'紙' && jp_noun_pair(in, at, end-1, u"全国")) ||
                  (last == u'時' && jp_noun_pair(in, at, end-1, u"開局")))) return n - 1;
    /* Final /i/ of 水 and 類 normally shares the preceding syllable.
       社会 and 依頼 keep it separate before 学 and 時 respectively. */
    if (n > 1 && s[n-1] == jp_mora(JP_VOWEL, JP_I)) {
        if ((prev == u'水' && (last == u'紙' || last == u'着' || last == u'式')) ||
            (prev == u'類' && last == u'学')) return n - 1;
        if ((last == u'学' && prev == u'会') || (last == u'高' && prev == u'彩') ||
            (last == u'時' && (prev == u'頼' || prev == u'会'))) return n;
    }
    if (n > 1 && (s[n-1] / 8 == JP_LONG || s[n-1] == 0xfe || s[n-1] == YOMI_SOKUON ||
        (suffix->letter != u'港' && s[n-1] == jp_mora(JP_VOWEL, JP_I) && s[n-2] % 8 == JP_A)))
        --n;
    return n;
}

/* The written root and the following suffix must both match. This does
   not alter a standalone reading or introduce a new word boundary. */
static void jp_noun_stem_variant(const uint8_t *in, int at, int end, uint16_t last,
                                 struct jp_candidate *root)
{
    for (unsigned i = 0; i < sizeof jp_noun_stems / sizeof *jp_noun_stems; ++i) {
        if (jp_noun_stems[i].suffix == last && end - at == jp_noun_stems[i].chars &&
            !memcmp(IC_CHAR(in, at), jp_noun_stems[i].text, 2 * (end - at))) {
            root->morae = jp_noun_stems[i].speech;
            root->length = jp_noun_stems[i].length;
            return;
        }
    }
}

static const struct jp_noun_affix *jp_noun_suffix(const uint8_t *in, int at, int end,
                                                  struct jp_candidate *root)
{
    if (!jp_noun_root(in, at, end-1, 0, root)) return NULL;
    uint16_t last = jp_noun_char(in, end-1);
    const struct jp_noun_affix *suffix = jp_noun_ending(in, at, end, root->attributes[2], last);
    if (!suffix) return NULL;
    jp_noun_stem_variant(in, at, end-1, last, root);
    return root->length + suffix->length <= JP_MAX_MORAE ? suffix : NULL;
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
        if (IC_KIND_AT(in, at) != KIND_KANJI || known != end - 1) return 0;
        suffix = jp_noun_suffix(in, at, end, &root);
        if (!suffix) return 0;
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

/* Keep この先 as a word. In この先月末の, 先 belongs to 先月末.
   Offer the adnominal reading before a supported compound even when
   no shorter spelling overlaps. Falling back to separate kana can
   introduce an audible pause despite an identical phoneme sequence. */
static int jp_noun_modifier(const uint8_t *in, int at, struct jp_candidate *out)
{
    int count = IC_COUNT_AT(in), start = at+2;
    if (at < 0 || count-at < 5 || IC_KIND_AT(in, at) != KIND_HIRAGANA ||
        IC_KIND_AT(in, at+1) != KIND_HIRAGANA || IC_KIND_AT(in, start) != KIND_KANJI ||
        jp_noun_char(in, at+1) != u'の') return 0;
    uint16_t first = jp_noun_char(in, at);
    for (unsigned i = 0; i < sizeof jp_noun_modifiers / sizeof *jp_noun_modifiers; ++i) {
        if (jp_noun_modifiers[i].first != first) continue;
        int end = start+1;
        while (end < count && end-start < 10 && IC_KIND_AT(in, end) == KIND_KANJI) ++end;
        if (end-start < 3 || (end < count && !jp_noun_boundary(in, end))) return 0;
        /* These roots have competing financial or geographical senses. */
        if (jp_noun_pair(in, start, end-1, u"内入 日出 先買")) return 0;
        struct jp_candidate root;
        if (!jp_noun_suffix(in, start, end, &root)) return 0;
        /* Class 12 is an adnominal. Retain the hiragana flag. */
        *out = (struct jp_candidate){jp_noun_modifiers[i].speech, 2,
                                     jp_noun_modifiers[i].accent, {0, 1, 12}};
        return 1;
    }
    return 0;
}
