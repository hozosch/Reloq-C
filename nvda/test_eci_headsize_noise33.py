"""Check separated 8-kHz frication and targeted voice/noise transitions."""
import argparse
from array import array
import math
from pathlib import Path

from _reloq_eci_direct import (DirectEciEngine, GENDER, HEAD_SIZE,
    NATIVE_INFLECTION, NATIVE_SPEED, NATIVE_VOLUME, PROCESS_TAGS, SAMPLE_RATE,
    SAMPLE_RATES)


def render(engine, text):
    chunks=[]
    assert engine.speak([text],chunks.append,lambda _: None)
    result=b''.join(chunks)
    assert result and len(result)%2==0
    return result


def volume(data, start, stop):
    samples=array('h',data)[start:stop]
    assert samples
    return math.sqrt(sum(float(x)*x for x in samples)/len(samples))


def upper_band(data,start,stop):
    samples=array('h',data)[start:stop]
    n=512
    assert len(samples)>=n
    start=(len(samples)-n)//2
    window=[samples[start+i]*(.5-.5*math.cos(2*math.pi*i/(n-1))) for i in range(n)]
    energy=0.0
    # Direct DFT is deliberately limited to the 8-kHz upper speech band;
    # no third-party numeric library is required on the Windows runner.
    for k in range(math.ceil(1800*n/8000),math.ceil(3900*n/8000)):
        angle=-2*math.pi*k/n
        step=complex(math.cos(angle),math.sin(angle));phase=1+0j;total=0j
        for sample in window:
            total+=sample*phase;phase*=step
        energy+=total.real*total.real+total.imag*total.imag
    return math.sqrt(energy)


def delta(a,b):
    return 20*math.log10(max(a,1e-8)/max(b,1e-8))


def engine(path,language=0x40000):
    e=DirectEciEngine(path.resolve(),dialect=language,encoding='utf8',native_voice=True)
    for k,v in ((NATIVE_SPEED,55),(NATIVE_VOLUME,30),(NATIVE_INFLECTION,0),(PROCESS_TAGS,1)):
        e.set_parameter(k,v)
    return e


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('library','baseline','previous','dev30'):
        p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    paths=(args.baseline,args.previous,args.dev30,args.library)
    checks=0
    es=[engine(path) for path in paths]
    try:
        # The first part of these unvoiced German phones is pure frication.
        # It must stay byte-identical to the pre-smoothing dev31 signal.
        for e in es:e.set_parameter(SAMPLE_RATE,0);e.set_parameter(GENDER,0)
        for head in (0,20,25,26,27,28,29,30):
            for e in es:e.set_parameter(HEAD_SIZE,head)
            for phone in ('s','S','f'):
                text='`vf0 `[.1'+phone+'A]'
                old=render(es[0],text);new=render(es[3],text)
                assert old[:640]==new[:640],(head,phone,'8-kHz frication')
                checks+=1
        # Voice and consonants have different source paths. Both a broad
        # and a high-frequency measurement should improve at 30/31.
        ref={};new={}
        for head in (30,31):
            for e in es:e.set_parameter(HEAD_SIZE,head)
            ref[head]=render(es[1],'`vf0 `[.1a]')
            new[head]=render(es[3],'`vf0 `[.1a]')
        assert ref[31]==new[31], '8-kHz upper endpoint changed'
        for measure in (volume,upper_band):
            before=abs(delta(measure(ref[30],400,1440),measure(ref[31],400,1440)))
            after=abs(delta(measure(new[30],400,1440),measure(new[31],400,1440)))
            assert after+0.2<before,(measure.__name__,'8-kHz voiced boundary',before,after)
            checks+=1
        # From 11 kHz up, isolated vowels use exactly the accepted dev32
        # voice, while /s/ and /t/ should approach the dev30 boundary.
        for rate in (1,3,6):
            hz=SAMPLE_RATES[rate]
            for gender,edge in ((0,30),(1,40)):
                rendered={'s':{},'t':{}}
                for e in es:e.set_parameter(SAMPLE_RATE,rate);e.set_parameter(GENDER,gender)
                for head in (edge,edge+1):
                    for e in es:e.set_parameter(HEAD_SIZE,head)
                    vowel=[render(e,'`vf0 `[.1a]') for e in es]
                    assert vowel[1]==vowel[3],(hz,gender,head,'voiced path')
                    for phone in rendered:
                        rendered[phone][head]=[render(e,'`vf0 `[.1'+phone+'A]') for e in es]
                    checks+=1
                for phone in rendered:
                    samples=rendered[phone]
                    assert samples[edge+1][1]==samples[edge+1][3],(hz,gender,phone,'upper endpoint')
                    length=int(hz*(.075 if phone=='s' else .018))
                    old_delta=delta(volume(samples[edge][1],0,length),volume(samples[edge+1][1],0,length))
                    new_delta=delta(volume(samples[edge][3],0,length),volume(samples[edge+1][3],0,length))
                    dev30_delta=delta(volume(samples[edge][2],0,length),volume(samples[edge+1][2],0,length))
                    assert abs(new_delta-dev30_delta)+0.15<abs(old_delta-dev30_delta),(
                        hz,gender,phone,'boundary',old_delta,new_delta,dev30_delta)
                    checks+=1
    finally:
        for e in es:e.close()
    print(f'Separate voice/noise transitions: {checks} reference and boundary checks')


if __name__=='__main__':main()
