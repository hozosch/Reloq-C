#!/usr/bin/env python3
"""Exercise the experimental source-only mora/stress alternatives."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from independent_latin_mora import candidates


def row(origin, kind, value): return (origin, '', kind, value)

def check():
    he = [row('cmudict','ARPABET','HH IY1'),row('neologd','KANA','ヒー')]
    assert candidates(he) == [('`[.1hI]', 'ヒー', 'HH IY1')]
    words = [row('cmudict','ARPABET','L AY1 V'),row('cmudict','ARPABET','L IH1 V'),
             row('neologd','KANA','ライブ'),row('neologd','KANA','レイブ')]
    values=candidates(words)
    assert {v[2] for v in values} == {'L AY1 V','L IH1 V'}
    assert {v[1] for v in values} == {'ライブ','レイブ'}
    assert candidates([row('cmudict','ARPABET','L AY1 V'),row('neologd','KANA','ライヴ')]) == []
    assert candidates([row('cmudict','ARPABET','K AH0 T'),row('neologd','KANA','カット')]) == []
    assert candidates([row('cmudict','ARPABET','HH IY1')]) == []
    excessive = [row('cmudict','ARPABET',f'B IY1 P{i}') for i in range(13)] + [row('neologd','KANA','ヒー')]
    assert candidates(excessive) == []
    print('Independent mora/stress alternatives, ambiguity and unsupported input passed')

if __name__ == '__main__': check()
