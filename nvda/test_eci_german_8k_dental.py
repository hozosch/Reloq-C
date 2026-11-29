"""Verify preserved German 8-kHz s/z and restored dental releases."""
import argparse
from array import array
from pathlib import Path
from _reloq_eci_direct import (DirectEciEngine, EciIndex, GENDER, HEAD_SIZE,
    NATIVE_SPEED, NATIVE_VOLUME, ORIGINAL_ACOUSTIC_CLOCK, PROCESS_TAGS, SAMPLE_RATE)


def render(e, text):
    chunks, marks = [], []
    assert e.speak([text, EciIndex(7)], chunks.append, marks.append)
    data = b''.join(chunks)
    assert data and len(data) % 2 == 0 and marks == [7]
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, required=True)
    p.add_argument('--baseline', type=Path, required=True)
    args = p.parse_args()
    engines = [DirectEciEngine(path.resolve(), dialect=0x40000, encoding='utf8',
                               native_voice=True) for path in (args.baseline,args.library)]
    checks = 0
    try:
        for e in engines:
            for key, value in ((NATIVE_VOLUME,30),(NATIVE_SPEED,55),(SAMPLE_RATE,0),
                               (GENDER,0),(PROCESS_TAGS,1)):
                e.set_parameter(key,value)
        for head in (0,10,20,25,26,29,30):
            for clock in (0,1):
                for e in engines:
                    e.set_parameter(HEAD_SIZE,head)
                    e.set_parameter(ORIGINAL_ACOUSTIC_CLOCK,clock)
                for text in ('`[.1sA]','`[.1zA]','Susi.','Wasser.'):
                    a,b=(render(e,text) for e in engines)
                    if head<=25:assert a==b,(text,head,clock,'previous s/z changed')
                    else:assert len(a)==len(b),(text,head,clock,'s/z timing')
                    if text=='`[.1sA]':assert max(map(abs,array('h',b)[:400]))>20
                    checks+=1
                for text in ('`[.1tA]','`[.1dA]','Tasse.','Dame.'):
                    a,b=(render(e,text) for e in engines)
                    assert len(a)==len(b) and a!=b,(text,head,clock,'dental release')
                    assert max(map(abs,array('h',b)))<=max(2200,max(map(abs,array('h',a)))+350),(text,head,clock,'peak')
                    checks+=1
    finally:
        for e in engines:e.close()
    print(f'German 8-kHz s/z/t/d: {checks} audio, timing and peak checks')


if __name__=='__main__':main()
