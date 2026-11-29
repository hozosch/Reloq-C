"""The original English s+stop sounds, with the separate s/z-before-r fix."""
import argparse
from pathlib import Path
from _reloq_eci_direct import DirectEciEngine, EciIndex, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE
from test_eci_german_clock_native import phonemes, render

def engine(path,dialect):
    e=DirectEciEngine(path.resolve(),dialect=dialect,encoding='utf8',native_voice=True)
    e.set_parameter(PROCESS_TAGS,1)
    return e

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--library',type=Path,required=True)
    ap.add_argument('--original',type=Path,required=True)
    ap.add_argument('--sr-reference',type=Path,required=True)
    ap.add_argument('--dictionary',type=Path)
    args=ap.parse_args()
    original=('scout','sky','school','scat','skates','script','transcribe','space',
              'spice','spill','speak','still','stop','states','steps','sports',
              'spring','strain','split','describe','discuss','discredit','misprint',
              'displace','this car','cats','the space station stops',
              '`[.1trAns.2krIpt]','`[.1trAn.2skrIpt]','`[.1skhWt]')
    sr=('misrate','misread','Israeli','transracial','Lebensraum','`[.1sri]','`[.1zri]')
    checks=0
    for dialect in (0x10000,0x10001):
        current,before,confirmed=engine(args.library,dialect),engine(args.original,dialect),engine(args.sr_reference,dialect)
        try:
            for text in original:
                assert phonemes(current,text)==phonemes(before,text),(hex(dialect),text,'phonemes')
                checks+=1
            for rate in (1,3,6):
                for speed in (50,105,220,250):
                    for item in (current,before,confirmed):
                        item.set_parameter(SAMPLE_RATE,rate);item.set_parameter(NATIVE_SPEED,speed)
                    for text in original:
                        assert render(current,[text,EciIndex(7)])==render(before,[text,EciIndex(7)]), \
                            (hex(dialect),rate,speed,text,'original')
                        checks+=1
                    for text in sr:
                        assert render(current,[text,EciIndex(7)])==render(confirmed,[text,EciIndex(7)]), \
                            (hex(dialect),rate,speed,text,'s/z before r')
                        checks+=1
            if args.dictionary:
                for item in (current,before,confirmed):
                    item.set_dictionary_path(args.dictionary.resolve());item.set_parameter(NATIVE_SPEED,50)
                for word in ('transcript','transcranial','discretization','transcribe','scout','space','still'):
                    assert render(current,[word])==render(before,[word]),(hex(dialect),word,'dictionary')
                    checks+=1
                for word in ('transrational','transreceiver','Lebensraum'):
                    assert render(current,[word])==render(confirmed,[word]),(hex(dialect),word,'s/z dictionary')
                    checks+=1
        finally:current.close();before.close();confirmed.close()
    for dialect,text in ((0x40000,'Du wachst, wenn ihr wachst.'),(0x120000,'Καλημέρα σας!')):
        current,before=engine(args.library,dialect),engine(args.original,dialect)
        try:
            assert render(current,[text])==render(before,[text]),hex(dialect)
            checks+=1
        finally:current.close();before.close()
    print('English original s+stop and retained s/z-before-r:',checks,'comparisons')

if __name__=='__main__':main()
