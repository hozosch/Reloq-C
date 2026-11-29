"""Compare head-size transition windows against the dev31 voice model."""
import argparse
from array import array
from pathlib import Path
from _reloq_eci_direct import DirectEciEngine,EciIndex,GENDER,HEAD_SIZE,NATIVE_SPEED,NATIVE_VOLUME,SAMPLE_RATE

TEXTS={
 0x40000:'Susi.',0x10000:'Sue sees six ships.',0x10001:'Sue sees six ships.',
 0x20000:'Susana ve seis casas.',0x20001:'Susana ve seis casas.',
 0x30000:'Six chats chassent.',0x30001:'Six chats chassent.',
 0x50000:'Sei gatti cercano casa.',0x70000:'Seis casas e sorrisos.',
 0x90000:'Siiri seisoo sisällä.',0x60000:'四十三个学生学习。',
 0x60001:'四十三個學生學習。',0x80000:'寿司を食べます。',
 0xa0000:'새소리가 들립니다.',0x120000:'Σήμερα σε έξι σπίτια.',
 0x130000:'Siete casas y seis niños.',
}
HEADS=(0,20,25,26,27,28,29,30,31,35,36,37,38,39,40,41,45,50,100)


def render(e,text):
    pieces,marks=[],[]
    assert e.speak([text,EciIndex(7)],pieces.append,marks.append)
    data=b''.join(pieces)
    assert data and len(data)%2==0 and marks==[7]
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,required=True)
    p.add_argument('--baseline',type=Path,required=True)
    args=p.parse_args();checks=0;unchanged=0
    for lang,text in TEXTS.items():
        engines=[DirectEciEngine(path.resolve(),dialect=lang,encoding='utf8',native_voice=True)
                 for path in (args.baseline,args.library)]
        try:
            for e in engines:e.set_parameter(NATIVE_SPEED,55);e.set_parameter(NATIVE_VOLUME,30)
            reference_peaks={}
            for rate in (0,1,3,2,4,5,6):
                for gender in (0,1):
                    for head in HEADS:
                        for e in engines:
                            for key,value in ((SAMPLE_RATE,rate),(GENDER,gender),(HEAD_SIZE,head)):
                                e.set_parameter(key,value)
                        old,new=(render(e,text) for e in engines)
                        assert len(old)==len(new),(hex(lang),rate,gender,head,'timing')
                        window=(gender==0 and 25<head<=30) or (rate!=0 and 35<head<=40)
                        if not window:
                            assert old==new,(hex(lang),rate,gender,head,'outside transitions')
                            unchanged+=1
                        a,b=(max(map(abs,array('h',data))) for data in (old,new))
                        reference=a
                        if window:
                            edge=31 if head<=30 else 41
                            key=(rate,gender,edge)
                            if key not in reference_peaks:
                                engines[0].set_parameter(HEAD_SIZE,edge)
                                reference_peaks[key]=max(map(abs,array('h',render(engines[0],text))))
                            reference=reference_peaks[key]
                        assert b<=max(2200,a+400,reference+400),(hex(lang),rate,gender,head,'new peak',a,b,reference)
                        checks+=1
        finally:
            for e in engines:e.close()
    print(f'Head-size transitions: {checks} voice and peak checks, {unchanged} unchanged outside windows')


if __name__=='__main__':main()
