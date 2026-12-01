"""Keep independently authored C rules when rebuilding the remaining module.

Only transitional entry names live here. The implementations and spelling
data are maintained by hand in src/, outside the rule-generation pipeline.
"""
GERMAN={
    'normalize_ger_letters':'reloq61_normalize_german_letters',
    'ger_legal_initial_cons':'reloq61_german_onset',
    'ger_legal_root_final_cons':'reloq61_german_root_coda',
    'ger_legal_word_final_cons':'reloq61_german_word_coda',
    'legal_root_cons_plus_t':'reloq61_german_dental_coda',
    'legal_root_cons_plus_son':'reloq61_german_sonorant_coda',
}
def binding(language,name):
    adapter=GERMAN.get(name)if language=='dede61'else None
    if adapter is None:return None
    return (f'/* Independently authored C: {name}. */\n'
        f'extern int32_t {adapter}(void *,const int32_t *,int);\n'
        f'static int32_t evv_{name}(void *state, const int32_t *args, int nargs)\n'
        '{\n'+f'    return {adapter}(state,args,nargs);\n'+'}\n\n')


def intonation_policy(language,name,body):
    """Apply product question policy after phonetic timing is established."""
    if language in ('enus61','engb61','dede61','ptbr','eses61','esmx61','frfr61','frca61','itit61','fifi','jajp61','kokr61') and name=='insert_f0':
        offset=-32 if language in ('eses61','esmx61','frfr61','frca61','itit61') else -40
        limiter=('reloq61_english_pitch_limit_exp' if language in ('enus61','engb61') else
                 'reloq61_german_pitch_limit_exp' if language=='dede61' else
                 'reloq61_percent_pitch_limit_exp' if language in ('frca61','fifi','jajp61','kokr61') else
                 'reloq61_pitch_limit_exp')
        marker=f'    r0 = (ARG((int32_t)AT(int32_t, {offset})), ARG(FIELD(0)), CALL(fixed_exp, 2));'
        assert body.count(marker)==2
        body=('#include "reloq61_pitch_declination.h"\n'+body.replace(marker,
            f'    AT(int32_t, {offset}) = {limiter}(AT(int32_t, {offset}));\n'+marker))
    if language=='zhcn61' and name=='generate_tone':
        # s17 is the syllable counter reset at each phrase. These two
        # exponentials attenuate the phrase baseline by syllable position;
        # the remaining tone-shaping exponentials stay entirely untouched.
        prefix=('    r1 = ((int32_t)AT(int16_t, -250));\n'
                '    AT(int32_t, -56) = (r1);\n'
                '    AT(int32_t, -40) = ((int32_t)AT(int32_t, -56));\n'
                '    r1 = (delta_muldiv((int32_t)AT(int32_t, -40), 10000, 1, 0));\n'
                '    AT(int32_t, -40) = (r1);\n'
                '    r1 = (delta_muldiv((int32_t)AT(int32_t, -40), (int32_t)AT(int32_t, -192), 10000, 1));\n'
                '    AT(int32_t, -40) = (r1);\n')
        assert body.count(prefix)==2
        body=('#include "reloq61_pitch_declination.h"\n'+body.replace(prefix,
            prefix+'    AT(int32_t, -40) = reloq61_percent_pitch_limit_exp(AT(int32_t, -40));\n'))
    if language=='enus61' and name=='insert_f0':
        marker=('    DROP(3);\n    AT(int32_t, -52) = (r0);\n'
                '    if (AT(int32_t, -52) == 0) goto L1894;')
        assert body.count(marker)==1
        hook=('    DROP(3);\n'
              '    if (r0 && reloq61_english_question_time(state,\n'
              '        STATE(int32_t, w52), AT(int16_t, -146),\n'
              '        STATE(int16_t, s470), STATE(int32_t, f34),\n'
              '        &STATE(int32_t, f38))) r0=0;\n'
              '    AT(int32_t, -52) = (r0);\n'
              '    if (AT(int32_t, -52) == 0) goto L1894;')
        return ('extern int reloq61_english_question_time(void *, int32_t,\n'
            '    int16_t, int16_t, int32_t, int32_t *);\n'+body.replace(marker,hook))
    if language!='enus61' or name!='init_phrase_inton_vars':return body
    marker='    DROP(1);\n    if ((int16_t)(STATE(int16_t, s113))'
    assert body.count(marker)==1
    hook=('    DROP(1);\n'
          '    reloq61_english_question_tones(state, STATE(int32_t, w52),\n'
          '        STATE(int16_t, s280), &STATE(int16_t, s272),\n'
          '        &STATE(int16_t, s273));\n'
          '    if ((int16_t)(STATE(int16_t, s113))')
    declaration=('/* Question policy affects F0 only, after word analysis and timing. */\n'
        'extern void reloq61_english_question_tones(void *, int32_t, int16_t,\n'
        '    int16_t *, int16_t *);\n')
    return declaration+body.replace(marker,hook)


def syllable_policy(language,name,body):
    """Keep the productive trans- boundary in native English syllables."""
    if language not in ('enus61','engb61') or name!='assign_eng_syll_init_con':
        return body
    entry='    memcpy(base + 16, &p2, 4);\n'
    assert body.count(entry)==1
    body=body.replace(entry,entry+
        '    const int32_t reloq_previous_syllable=reloq61_english_previous_syllable(state,p2);\n')
    marker=('    r0 = reloq61_typed_succeed(DELTA_ENTRY_succeed, state);\n'
            '    RELOQ_RULE_RETURN(0);')
    assert body.count(marker)==1
    return ('#include "reloq61_english_word_edges.h"\n'+body.replace(marker,
        '    r0 = reloq61_typed_succeed(DELTA_ENTRY_succeed, state);\n'
        '    reloq61_english_explicit_syllable(state,p1,p2,reloq_previous_syllable);\n'
        '    reloq61_english_trans_syllable(state,p2);\n'
        '    RELOQ_RULE_RETURN(0);'))
