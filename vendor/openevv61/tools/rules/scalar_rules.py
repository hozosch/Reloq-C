"""Move closed scalar entrypoints to authored C language modules.

This pass removes complete former bodies. It does not translate or retain
their instruction-shaped statements. Native entry shims keep their names.
"""
from pathlib import Path
import re
FUNCTION=re.compile(r'int32_t (reloq_\w+)\(void \*state, int32_t p0(?:, int32_t p\d+)*\)\n\{.*?\n\}',re.S)
def authored_names(tag):
    root=Path(__file__).resolve().parents[2]
    source='\n'.join(p.read_text()for p in (root/'lang'/tag).glob('*_rules_'+tag+'.c')
        if not p.name.startswith('delta_'))
    names=set(re.findall(r'int32_t (reloq_\w+)\(void \*state,int32_t p0(?:,int32_t p\d+)*\)',source))
    names.update(shared_bindings(tag))
    return names

def shared_bindings(tag):
    """Match the typed C headers included by the language adapter."""
    root=Path(__file__).resolve().parents[2]
    bindings={}
    for module in ('acoustic', 'segment'):
        path=root/'lang'/tag/f'{module}_rules_{tag}.c'
        if not path.is_file():
            continue
        source=path.read_text()
        for family in ('segment','timing','voice','phone','step','contour','melody'):
            header=f'reloq61_{family}_bindings.h'
            if f'#include "{header}"' not in source:
                continue
            macro='RELOQ61_'+family.upper()
            if f'#define {macro}(name) reloq_{tag}_##name' not in source:
                raise ValueError(f"{tag}: missing native {family} binding")
            functions=re.findall(r'^int32_t '+macro+r'\((\w+)\)',(root/'src'/header).read_text(),re.M)
            if not functions:
                raise ValueError(f"{tag}: empty {family} bindings")
            for name in functions:
                bindings[f'reloq_{tag}_{name}']=path.name
    return bindings

def move(tag,units):
    names=authored_names(tag)
    shared=shared_bindings(tag)
    def replace(m):
        if m[1]not in names:return m[0]
        if m[1] in shared:
            return f'/* {m[1]} is implemented in {shared[m[1]]}. */'
        module='compound_rules_'if m[1] in ('reloq_dede61_split_initial_compound','reloq_dede61_split_final_compound')else \
            'segment_rules_'if m[1].endswith(('_addStreamArrayPtVal','_doAV','_doAF','_doFNP','_doFNZ','_apply_speed_anno','_insert_dur','_distribute_nucdur'))else \
            'voice_rules_'if m[1].endswith(('_apply_vocal_tract_val', '_apply_head_size_val', '_apply_pitch_baseline_val', '_apply_pitch_fluct_val', '_apply_roughness_val', '_apply_breathiness_val', '_apply_speed_val', '_apply_volume_val', '_define_all_params_for_silence'))else \
            'boundary_rules_'if m[1].endswith(('_precedes_number', '_is_afterslash_char', '_merge_adjacent_spaces', '_insert_space', '_separate_tokens', '_copy_token', '_is_valid_date'))else \
            'input_rules_'if m[1].endswith(('_count_cumulative_chars','_count_chars','_count_sylls','_count_normalized_inp','_count_unnormalized_inp','_count_input','_single_chars_count_inp','_set_min_token_vals','_set_chi_min_syll_vals','_set_kor_min_token_vals','_num_words_in_range','_num_tokens_in_range','_space','_inside_orig_inp_token','_mark_uppercase'))else \
            'number_rules_'if m[1] in ('reloq_dede61_add_ger_point_digits','reloq_dede61_convert_ger_double',
                                       'reloq_dede61_convert_ger_single_digit','reloq_dede61_convert_ger_teens')else \
            'decimal_rules_'if m[1].endswith(('_modulus','_strip_last_digit','_string_to_number','_string_to_short'))else \
            'math_rules_'if m[1].endswith('_absval')else \
            'digit_rules_'if m[1].endswith(('_token_to_number','_token_to_digit'))else \
            'acoustic_rules_'if m[1].endswith(('_do_fric_amps','_addStreamArraySsVal','_add_filtered_val','_run_filters','_doF','_span_ph_L','_span_ph_L_dur',
                                         '_set_seg_default_acoustic_vals','_modulate_burst'))else \
            'character_rules_'if m[1].endswith('_eng_char_name')else \
            'spelling_rules_'if m[1].endswith(('_print_eng_SPR','_print_ger_SPR','_lang_specific_SPR'))else \
            'text_rules_'if m[1].endswith('_convert_to_lowercase')else \
            'token_rules_'if m[1].endswith('_reset_token_vars')else \
            'record_rules_'if m[1].endswith(('_in_syllable','_test_stress_annot','_find_most_stressed_syll'))else \
            'phonotactic_rules_'if ('eng_legal_'in m[1]or m[1]=='reloq_enus61_legal_initial_consonants')else'scalar_rules_'
        return '/* '+m[1]+' is implemented in '+module+tag+'.c. */'
    converted=[(name,FUNCTION.sub(replace,text))for name,text in units]
    if tag=='dede61':
        # The first full-root miss precedes prefix and ending removal. A
        # successful split rejoins the ordinary compound stress calculation.
        def admit_compounds(text):
            start=text.find('int32_t reloq_dede61_break_into_ger_morphs(void *state, int32_t p0)\n{')
            if start<0 or 'reloq_dede61_computer_compound(' in text:return text
            pos=text.index('L1087:;',start)+len('L1087:;')
            assert pos<text.index('L2163:;',start)<text.index('\n}',start)
            return text[:pos]+"""
    extern int reloq_dede61_computer_compound(delta_state *,int32_t);
    if (!reloq_dede61_computer_compound(state, FIELD(0))) goto L2163;"""+text[pos:]
        converted=[(name,admit_compounds(text)) for name,text in converted]
    if tag=='eses61':
        # The Catalan character rule owns the selection as well as the
        # letters. Enter after loading the range, before any name lookup.
        def catalan_names(text):
            start=text.find('int32_t reloq_eses61_span_char_name(void *state,')
            if start<0 or 'reloq61_ca_insert_name(' in text:return text
            end=text.index('\n}',start)
            lookup=text.index('reloq61_typed_actd_lookup(',start,end)
            load=text.index('reloq61_typed_lpta_rpta_loadp(',start,lookup)
            pos=text.index('\n',text.index('\n',load)+1,lookup)
            separator=text.index('L16184:;',lookup,end)
            if not separator<text.index('reloq_call_eses61_insert_space(',separator,end)<text.index('L18009:;',separator,end):
                raise ValueError('unexpected character name exits')
            return text[:start]+'#include "reloq61_catalan.h"\n'+text[start:pos]+"""
    /* Catalan owns the entire spelling alphabet, including digits.
     * Bypass the Castilian name lookup and its plural and "uno" rules. */
    if(delta_lang_now()->id==RELOQ61_CATALAN) {
        if(reloq61_ca_insert_name(state))goto L18009;
        goto L16184; /* common separator */
    }"""+text[pos:]
        converted=[(name,catalan_names(text)) for name,text in converted]
    # This entry was authored before scalar language-call boundaries were
    # introduced. Keep its compatibility shim on the same C implementation.
    if tag=='enus61':
        adapter='''extern int32_t reloq_enus61_run_filters(void *,int32_t,int32_t,int32_t);
static int32_t evv_run_filters(void *state, const int32_t *args, int nargs)
{
    return reloq_enus61_run_filters(state,nargs>0?args[0]:0,nargs>1?args[1]:0,nargs>2?args[2]:0);
}'''
        pattern=r'(?:extern int(?:16|32)_t reloq_enus61_(?:filter_endpoint|run_filters)\([^\n]+\);\n)?static int32_t evv_run_filters\(void \*state, const int32_t \*args, int nargs\)\n\{.*?\n\}'
        converted=[(name,re.sub(pattern,lambda _:adapter,text,flags=re.S))for name,text in converted]
    return converted
if __name__=='__main__':
    root=Path(__file__).resolve().parents[2]
    for tag in ['enus61','dede61','engb61','eses61','esmx61','fifi',
                'frca61','frfr61','itit61','jajp61','ptbr','zhcn61','kokr61']:
        paths=sorted((root/'lang'/tag).glob('delta_rules_c??_*.c'))
        for name,text in move(tag,[(p,p.read_text())for p in paths]):
            if name.read_text()!=text:name.write_text(text)
