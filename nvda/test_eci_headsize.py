"""Exercise all native languages around the former head-size discontinuities.

Low-volume output estimates the real internal peaks before the existing output
limiter; simply checking 16-bit clipping would mask newly introduced peaks.
"""
import argparse
from array import array
import json
import math
from pathlib import Path
from statistics import median

from _reloq_eci_direct import (DirectEciEngine, EciIndex, GENDER, HEAD_SIZE,
    NATIVE_SPEED, NATIVE_VOLUME, SAMPLE_RATE, SAMPLE_RATES)


TEXTS = {
    0x40000:'Susi sieht sechs Fische. Mama.',
    0x10000:'Sue sees six ships. Mama.', 0x10001:'Sue sees six ships. Mama.',
    0x20000:'Susana ve seis casas.', 0x20001:'Susana ve seis casas.',
    0x30000:'Six chats chassent.', 0x30001:'Six chats chassent.',
    0x50000:'Sei gatti cercano casa.', 0x70000:'Seis casas e sorrisos.',
    0x90000:'Siiri seisoo sisällä.', 0x60000:'四十三个学生学习。',
    0x60001:'四十三個學生學習。', 0x80000:'寿司を食べます。',
    0xa0000:'새소리가 들립니다.', 0x120000:'Σήμερα σε έξι σπίτια.',
    0x130000:'Siete casas y seis niños.',
}


def capture(engine,text):
    pieces=[];marks=[]
    assert engine.speak([text,EciIndex(7)],pieces.append,marks.append)
    data=b''.join(pieces)
    assert data and len(data)%2==0 and marks==[7]
    return data


def peak(data):
    return max(abs(x) for x in array('h',data))


def high_energy(data,count):
    x=array('h',data)[:count]
    return sum((x[i]-x[i-1])**2 for i in range(1,len(x)))/max(1,len(x)-1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library',type=Path,required=True)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    rows=[];normal_matches=0;speed_cases=0
    for language,text in TEXTS.items():
        engines=[DirectEciEngine(path.resolve(),dialect=language,encoding='utf8',native_voice=True)
                 for path in (args.baseline,args.library)]
        try:
            for e in engines:
                e.set_parameter(NATIVE_SPEED,75);e.set_parameter(NATIVE_VOLUME,30)
            for code in (0,1,3,2,4,5,6):
                for gender in (0,1):
                    for head in (0,10,20,22,29,30,31,40,41,49,50):
                        for e in engines:
                            e.set_parameter(SAMPLE_RATE,code);e.set_parameter(GENDER,gender);e.set_parameter(HEAD_SIZE,head)
                        before,after=(capture(e,text) for e in engines)
                        assert len(before)==len(after),(hex(language),code,gender,head,'timing')
                        if language==0x90000 and code in (0,1,6) and head in (22,30,31,40,41):
                            assert capture(engines[1],text)==after,(hex(language),code,gender,head,'reused provider')
                        if head==50:
                            assert before==after,(hex(language),code,gender,'normal voice changed')
                            normal_matches+=1
                        old,new=peak(before),peak(after)
                        assert new<22000,(hex(language),code,gender,head,'low-volume PCM clipping')
                        if head<50:
                            # 2200 at volume 30 corresponds to roughly 33500
                            # before the existing 16-bit output protection.
                            # Already-large reference peaks get a small margin;
                            # the check prevents a new runaway resonance.
                            assert new<=max(2200,old+300),(hex(language),code,gender,head,'new source peak',old,new)
                        rows.append({'language':hex(language),'hz':SAMPLE_RATES[code],
                            'gender':gender,'head':head,'before_peak':old,'after_peak':new,
                            'before_hf':round(high_energy(before,len(before)//2),3),
                            'after_hf':round(high_energy(after,len(after)//2),3),
                            'estimated_unbounded_peak':round(new*2768.533/181.907),
                            'ratio':round((new+1)/(old+1),3)})
            # Some short consonant/vowel transitions peak differently when
            # the same language rules run at slow or very fast speeds.
            for code in (0,1,3,6):
                for gender,head in (((0,30),(1,40),(0,0)) if code==0 else ((0,30),(1,40))):
                    for speed in (30,100):
                        for e in engines:
                            for k,v in ((SAMPLE_RATE,code),(GENDER,gender),(HEAD_SIZE,head),(NATIVE_SPEED,speed)):
                                e.set_parameter(k,v)
                        before,after=(capture(e,text) for e in engines)
                        assert len(before)==len(after),(hex(language),code,gender,head,speed,'timing')
                        old,new=peak(before),peak(after)
                        assert new<=max(2200,old+300),(hex(language),code,gender,head,speed,'new source peak',old,new)
                        speed_cases+=1
        finally:
            for e in engines:e.close()
    # The missing German /s/ bank at 8 kHz was visible even with the
    # limiter inactive. Compare the first quarter-second of the same text.
    engines=[DirectEciEngine(path.resolve(),dialect=0x40000,encoding='utf8',native_voice=True)
             for path in (args.baseline,args.library)]
    try:
        for e in engines:
            for k,v in ((NATIVE_VOLUME,30),(NATIVE_SPEED,55),(SAMPLE_RATE,0),(GENDER,0),(HEAD_SIZE,30)):
                e.set_parameter(k,v)
        old,new=(capture(e,'Susi.') for e in engines)
        old_energy=high_energy(old,2000);new_energy=high_energy(new,2000)
        assert new_energy>old_energy*1.5,('German 8-kHz frication not restored',old_energy,new_energy)
    finally:
        for e in engines:e.close()
    transitions=[]
    for hz in SAMPLE_RATES.values():
        before_gaps=[];after_gaps=[]
        for language in TEXTS:
            for gender,lower in ((0,30),(1,40)):
                pair={r['head']:r for r in rows if r['language']==hex(language)
                      and r['hz']==hz and r['gender']==gender and r['head'] in (lower,lower+1)}
                old=abs(10*math.log10((pair[lower]['before_hf']+1e-5)/(pair[lower+1]['before_hf']+1e-5)))
                new=abs(10*math.log10((pair[lower]['after_hf']+1e-5)/(pair[lower+1]['after_hf']+1e-5)))
                assert new<=old+1,(hex(language),hz,gender,'larger head-size jump',old,new)
                assert new<2.5,(hex(language),hz,gender,'remaining head-size jump',new)
                before_gaps.append(old);after_gaps.append(new)
        assert median(after_gaps)<median(before_gaps) and median(after_gaps)<3,(hz,before_gaps,after_gaps)
        transitions.append({'hz':hz,'median_before_db':round(median(before_gaps),2),
                            'median_after_db':round(median(after_gaps),2)})
    worst=sorted(rows,key=lambda r:r['ratio'],reverse=True)[:12]
    print(json.dumps({'cases':len(rows),'speed_cases':speed_cases,'normal_voice_pcm_matches':normal_matches,
        'german_8khz_noise_energy_ratio':round(new_energy/old_energy,3),
        'transitions':transitions,
        'largest_peak_increases':worst},ensure_ascii=False))
    if args.report:args.report.write_text(json.dumps(rows,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
