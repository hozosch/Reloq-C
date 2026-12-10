#!/usr/bin/env python3
"""Check selected independently sourced candidates against an external core.

This is a finite phoneme-level diagnostic; it does not activate the research
path or prove full OpenEVV pronunciation or audible identity.
"""
import argparse
import ctypes as C
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'nvda'),str(ROOT/'tools'),str(ROOT/'tests')]
from _reloq_eci_direct import DirectEciEngine,PROCESS_TAGS
from compare_japanese_openevv import extract
from independent_latin_mora import arpabet_candidate
import test_independent_japanese_latin as latin


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--latin',type=Path,required=True);p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--candidate-library',type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as d:
        dll=args.candidate_library.resolve() if args.candidate_library else Path(d)/'candidate.so'
        if not args.candidate_library:latin.compile_library(dll)
        lib=C.CDLL(str(dll));latin.configure(lib)
        data=C.create_string_buffer(args.latin.read_bytes());index=latin.LatinIndex()
        assert lib.rjp_latin_init(C.byref(index),data,len(data)-1)
        core=DirectEciEngine(args.reference.resolve(),dialect=0x80000,encoding='utf8',native_voice=True)
        core.set_parameter(PROCESS_TAGS,1)
        count=0
        try:
            for word,source in (('he','aligned_cmu_neologd'),('He','aligned_cmu_neologd'),
                                ('window','canonical_family'),('Window','canonical_family'),
                                ('windows','canonical_family'),('Windows','canonical_family')):
                _, rows=latin.find(lib,index,word)
                candidates={r[3] for r in rows if r[0]==source and r[2]=='RELOQ_PHONES'}
                english={value for r in rows if r[0]=='cmudict'
                         for value in (arpabet_candidate(r[3]),) if value}
                assert candidates, (word,source)
                assert english, (word,'cmudict')
                for prefix,suffix in (('',''),('','の音です。'),('','を使います。')):
                    reference=extract(core._phonemes_for_probe(prefix+word+suffix))
                    for kind, choices in ((source,candidates),('cmudict_general',english)):
                        matches=[c for c in choices if extract(core._phonemes_for_probe(prefix+c+suffix))==reference]
                        assert reference and matches, (word,kind,suffix,reference,choices)
                        count+=1
        finally:core.close()
        print(f'{count} he/window(s) phoneme comparisons passed, including Japanese particles')

if __name__=='__main__':main()
