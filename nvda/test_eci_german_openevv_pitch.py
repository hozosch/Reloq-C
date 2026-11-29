"""Exercise the German four-percent OpenEVV declination against both prior limits."""
import argparse
from pathlib import Path
from _reloq_eci_direct import (DirectEciEngine, EciIndex, HEAD_SIZE, NATIVE_INFLECTION,
    NATIVE_PITCH, NATIVE_SPEED, PROCESS_TAGS, SAMPLE_RATE)
from test_eci_german_clock_native import render, phonemes

PART='Eine Sprecherin beschreibt das neue Haus in einer langen Geschichte '
LONG=PART*8+'und geht danach wieder nach Hause.'


def engine(path, language):
    e=DirectEciEngine(path.resolve(),dialect=language,encoding='utf8',native_voice=True)
    for key,value in ((PROCESS_TAGS,1),(SAMPLE_RATE,3),(HEAD_SIZE,50),(NATIVE_SPEED,50),
                      (NATIVE_PITCH,65),(NATIVE_INFLECTION,30)):
        e.set_parameter(key,value)
    return e


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library',type=Path,required=True)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--reference',type=Path,required=True)
    args=parser.parse_args();checks=0;distinct=0
    old,reference,current=(engine(p,0x40000) for p in (args.baseline,args.reference,args.library))
    try:
        for speed in (30,50,80):
            for pitch in (40,65,90):
                for inflection in (0,30,60,100):
                    for e in (old,reference,current):
                        for k,v in ((NATIVE_SPEED,speed),(NATIVE_PITCH,pitch),(NATIVE_INFLECTION,inflection)):
                            e.set_parameter(k,v)
                    pieces=[PART*4,EciIndex(7),PART*4+'und geht danach wieder nach Hause.',EciIndex(8)]
                    baseline=render(old,pieces);previous=render(reference,pieces);new=render(current,pieces)
                    assert len(new[0])==len(baseline[0])==len(previous[0]) and new[1]==baseline[1]==previous[1],(speed,pitch,inflection,'timing')
                    if inflection==0:assert new==baseline==previous,(speed,pitch,'zero inflection')
                    elif new!=baseline and new!=previous:distinct+=1
                    checks+=1
        assert distinct,'German four-percent limit never differs from both earlier limits'
        for text in ('Hallo Welt.','Kommst du nach Hause?','Du wachst, wenn ihr wachst.'):
            newer,prior=render(current,[text]),render(reference,[text])
            assert len(newer[0])==len(prior[0]) and newer[1]==prior[1],(text,'short timing')
            checks+=1
        assert phonemes(current,LONG)==phonemes(reference,LONG)==phonemes(old,LONG),'phonemes changed'
        checks+=1
    finally:
        for e in (old,reference,current):e.close()
    for language,part in ((0x10000,'The artist described the beautiful house in the woods '),
                          (0x10001,'The artist described the beautiful house in the woods '),
                          (0x20000,'Una persona describe una casa cerca del bosque ')):
        old,current=(engine(p,language) for p in (args.baseline,args.library))
        try:
            for inflection in (0,30,100):
                for e in (old,current):e.set_parameter(NATIVE_INFLECTION,inflection)
                assert render(old,[part*8])==render(current,[part*8]),(hex(language),inflection)
                checks+=1
        finally:old.close();current.close()
    print(f'German 4% OpenEVV pitch: {checks} reference, marker, inflection and other-language checks; {distinct} changed long contours')


if __name__=='__main__':main()
