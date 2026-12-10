#!/usr/bin/env python3
"""Compare source-candidate substitutions with a separate Japanese ECI core.

This is a diagnostic only: the source index and candidates are constructed
without reading reference output. Trying each candidate gives an optimistic
upper bound, not a practical selection algorithm or an audible acceptance.
"""
import argparse
import ctypes as C
import hashlib
import json
import lzma
from pathlib import Path
import random
import re
import sys
import tempfile
import csv

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'nvda'),str(ROOT/'tests'),str(ROOT/'tools')]
from _reloq_eci_direct import DirectEciEngine, PROCESS_TAGS
from compare_japanese_openevv import extract, without_marks
import test_independent_japanese_latin as latin
from independent_latin_mora import candidates as projected_morae, arpabet_candidate

NEO_SHA = '471ae4ac077a7d5f5b40ac5c3d097cdf5d658a71b1cc042db5bdb176790ba2c5'
CMU_SHA = '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'
CONTEXTS = {'alone': ('',''), 'no': ('','の音です。'), 'wo': ('','を使います。')}
EXAMPLES = ['he','He','window','Window','windows','Windows','NVDA','nVDA','hello','live','read','computer']


def keys(path, count):
    with path.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest() == NEO_SHA
    words=set()
    with lzma.open(path,'rt',encoding='utf8',newline='') as f:
        for row in csv.reader(f):
            if len(row)==13 and re.fullmatch('[A-Za-z]{2,16}',row[0]) and re.fullmatch('[ァ-ヺー]{1,80}',row[12]):
                words.add(row[0].lower())
    if len(words) < count: raise ValueError('Insufficient independent source words')
    return sorted(random.Random(81081210).sample(sorted(words),count))


def cmu_keys(path,count):
    with path.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest() == CMU_SHA
    words=set()
    with path.open(encoding='utf8') as f:
        for line in f:
            match=re.fullmatch(r'([a-z]{2,16})(?:\(\d+\))? +[A-Z0-9 ]+\s*',line)
            if match: words.add(match[1])
    if len(words) < count: raise ValueError('Insufficient independent English words')
    return sorted(random.Random(81081211).sample(sorted(words),count))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--latin',type=Path,required=True);p.add_argument('--library',type=Path,required=True)
    p.add_argument('--neologd',type=Path,required=True);p.add_argument('--cmudict',type=Path,required=True)
    p.add_argument('--count',type=int,default=128)
    p.add_argument('--candidate-library',type=Path);p.add_argument('--report',type=Path)
    args=p.parse_args()
    if not 1<=args.count<=10000:p.error('Invalid sample count')
    with tempfile.TemporaryDirectory() as d:
        candidate=args.candidate_library.resolve() if args.candidate_library else Path(d)/'candidate.so'
        if not args.candidate_library:latin.compile_library(candidate)
        lib=C.CDLL(str(candidate));latin.configure(lib)
        data=C.create_string_buffer(args.latin.read_bytes());index=latin.LatinIndex()
        assert lib.rjp_latin_init(C.byref(index),data,len(data)-1)
        engine=DirectEciEngine(args.library.resolve(),dialect=0x80000,encoding='utf8',native_voice=True)
        engine.set_parameter(PROCESS_TAGS,1)
        report={'description':'Source candidates substituted as text into the existing Japanese ECI core. No production change.',
                'limitations':'A best-candidate oracle is not a selection rule; matching phonemes is not a listening test.',
                'source_sha256':NEO_SHA,'sample_seed':81081210,'sample_count':args.count,
                'results':{},'examples':{}}
        try:
            groups=(('independent_random',keys(args.neologd,args.count)),
                    ('independent_cmudict',cmu_keys(args.cmudict,args.count)),('examples',EXAMPLES))
            for group, words in groups:
                results={name:{'inputs':0,'with_source_candidates':0,'any_exact':0,'any_equal_without_accent':0,
                               'with_projected_candidates':0,'any_projected_exact':0,'any_combined_exact':0,
                               'with_english_only_candidates':0,'any_english_only_exact':0,
                               'any_english_only_equal_without_accent':0,'any_all_exact':0}
                         for name in CONTEXTS}
                for word in words:
                    _, entries = latin.find(lib,index,word)
                    candidates=sorted({(row[0],row[3]) for row in entries
                        if row[0] != 'aligned_cmu_neologd' and
                        ((row[2]=='KANA' and re.fullmatch('[ァ-ヺー]{1,80}',row[3])) or row[2]=='RELOQ_PHONES')})
                    projected=sorted({('cmu_neologd_alignment',value)
                                      for value, _, _ in projected_morae(entries)})
                    english_only=sorted({('cmu_only',value) for row in entries if row[0]=='cmudict'
                                         for value in (arpabet_candidate(row[3]),) if value})
                    stored = {row[3] for row in entries if row[0] == 'aligned_cmu_neologd'}
                    assert stored == {value for _, value in projected}, word
                    for context,(prefix,suffix) in CONTEXTS.items():
                        target=extract(engine._phonemes_for_probe(prefix+word+suffix))
                        if not target: continue
                        exact=[];equal=[];projected_exact=[];english_exact=[];english_equal=[]
                        for source,reading in candidates + projected + english_only:
                            value=extract(engine._phonemes_for_probe(prefix+reading+suffix))
                            if source == 'cmu_neologd_alignment':
                                if value == target: projected_exact.append((source,reading))
                            elif source == 'cmu_only':
                                if value == target: english_exact.append((source,reading))
                                if without_marks(value) == without_marks(target): english_equal.append((source,reading))
                            else:
                                if value==target:exact.append((source,reading))
                                if without_marks(value)==without_marks(target):equal.append((source,reading))
                        result=results[context];result['inputs']+=1
                        result['with_source_candidates']+=bool(candidates)
                        result['any_exact']+=bool(exact)
                        result['any_equal_without_accent']+=bool(equal)
                        result['with_projected_candidates']+=bool(projected)
                        result['any_projected_exact']+=bool(projected_exact)
                        result['any_combined_exact']+=bool(exact or projected_exact)
                        result['with_english_only_candidates']+=bool(english_only)
                        result['any_english_only_exact']+=bool(english_exact)
                        result['any_english_only_equal_without_accent']+=bool(english_equal)
                        result['any_all_exact']+=bool(exact or projected_exact or english_exact)
                        if group=='examples':
                            report['examples'].setdefault(word,{})[context]={
                                'candidates':len(candidates),'any_exact':bool(exact),
                                'any_equal_without_accent':bool(equal),
                                'projected_candidates':len(projected),
                                'any_projected_exact':bool(projected_exact),
                                'english_only_candidates':len(english_only),
                                'any_english_only_exact':bool(english_exact),
                                'any_english_only_equal_without_accent':bool(english_equal)}
                report['results'][group]=results
        finally:engine.close()
        report['reference_sha256']=hashlib.file_digest(args.library.open('rb'),'sha256').hexdigest()
        output=json.dumps(report,indent=2,ensure_ascii=True)+'\n'
        if args.report:args.report.write_text(output,encoding='utf8')
        print(output,end='')

if __name__=='__main__':main()
