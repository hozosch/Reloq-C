#!/usr/bin/env python3
"""Evaluate independently described Latin CV patterns against speech oracles.

Inputs are generated from a general kana spelling pattern, CMUdict and the
BSD nvdajp custom word list. Reference output is used only for evaluation; no
OpenEVV table, word bank or synthesized output creates replacement data.
The results are a finite synthetic sample, not a population-wide guarantee.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'nvda'),str(ROOT/'tools')]
from _reloq_eci_direct import DirectEciEngine,PROCESS_TAGS
from compare_japanese_openevv import extract,without_marks,openevv_phonemes
from generate_japanese_loanwords import CMUDICT_SHA256,checked
from generate_japanese_romaji import custom_words

SEED=9212812
UNITS=tuple(c+v for c in 'bkmnprsdtz' for v in 'aio' if not (c in 'dtz' and v=='i'))
CONTEXTS=(('alone','',''),('no','','の音です。'),('wo','これは','を使います。'))


def english_words(path):
    checked(path,CMUDICT_SHA256)
    with path.open(encoding='utf8') as stream:
        return {match[1] for line in stream
                if (match:=re.fullmatch(r'([a-z]+)(?:\(\d+\))? +[A-Z0-9 ]+\s*',line))}


def possible(word):
    return (len(word) in (4,6,8) and not word.startswith('no') and
            all(word[i:i+2] in UNITS for i in range(0,len(word),2)) and
            any(c in 'sdtz' for c in word[::2]))


def guarded_prefix(word, english, custom):
    return any(word[:i] in english or word[:i] in custom for i in range(4,len(word)-1))


def samples(cmu,count):
    english=english_words(cmu);custom=set(custom_words());rng=random.Random(SEED);words=set()
    while len(words)<count:
        word=''.join(rng.choices(UNITS,k=rng.choice((2,3,4))))
        if possible(word) and word not in english and word not in custom and not guarded_prefix(word,english,custom):
            words.add(word)
    return sorted(words)


def annotation(word):
    """Use ordinary source-backed romaji and the first-mora stress candidate."""
    if not possible(word): raise ValueError('Input outside candidate pattern')
    syllables=('Si' if word[i:i+2]=='si' else word[i:i+2]
               for i in range(0,len(word),2))
    return '`['+''.join('.'+('1' if i==0 else '0')+s for i,s in enumerate(syllables))+']'


def evaluate(pairs):
    exact=accentless=0
    for expected,actual in pairs:
        if not expected or not actual: raise ValueError('A speech oracle returned no phoneme groups')
        exact+=expected==actual
        accentless+=without_marks(expected)==without_marks(actual)
    return {'total':len(pairs),'exact':exact,'without_accent':accentless}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cmudict',type=Path,required=True)
    p.add_argument('--reference',type=Path,help='Separately supplied accepted ECI core')
    p.add_argument('--openevv-probe',type=Path,help='Separately built OpenEVV CLI probe')
    p.add_argument('--count',type=int,default=128);p.add_argument('--report',type=Path)
    args=p.parse_args()
    if not args.reference and not args.openevv_probe:p.error('Supply at least one reference')
    if not 1<=args.count<=20000:p.error('Invalid sample count')
    words=samples(args.cmudict,args.count)
    report={'source_sha256':CMUDICT_SHA256,'seed':SEED,'words':len(words),
            'note':'Synthetic unknown words; phoneme equivalence is not a proof of PCM, distribution rights, or full language coverage.',
            'reference':{},'openevv':{},'openevv_annotation_mode':{}}
    engine=None
    if args.reference:
        engine=DirectEciEngine(args.reference.resolve(),dialect=0x80000,encoding='utf8',native_voice=True)
        engine.set_parameter(PROCESS_TAGS,1)
    try:
        for name,prefix,suffix in CONTEXTS:
            originals=[prefix+w+suffix for w in words]
            proposed=[prefix+annotation(w)+suffix for w in words]
            if engine:
                before=[extract(engine._phonemes_for_probe(s)) for s in originals]
                after=[extract(engine._phonemes_for_probe(s)) for s in proposed]
                report['reference'][name]=evaluate(list(zip(before,after)))
            if args.openevv_probe:
                before=openevv_phonemes(args.openevv_probe,originals)
                # The OpenEVV probe normally treats backticks as text. The
                # annotation mode must be enabled to test the proposed
                # phonetic expression, and checked on the original sentences
                # too, so a change of input mode cannot be mistaken for a
                # pronunciation difference.
                with_annotations=openevv_phonemes(args.openevv_probe,originals,'pa')
                report['openevv_annotation_mode'][name]=evaluate(list(zip(before,with_annotations)))
                if before!=with_annotations:
                    raise ValueError('OpenEVV annotation mode changed normal input; comparison is invalid')
                after=openevv_phonemes(args.openevv_probe,proposed,'pa')
                report['openevv'][name]=evaluate(list(zip(before,after)))
    finally:
        if engine:engine.close()
    for key in ('reference','openevv_probe'):
        path=getattr(args,key,None)
        if path:
            with path.open('rb') as f:report[key+'_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    text=json.dumps(report,indent=2,ensure_ascii=True)+'\n'
    if args.report:args.report.write_text(text,encoding='utf8')
    print(text,end='')

if __name__=='__main__':main()
