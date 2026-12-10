#!/usr/bin/env python3
"""Exercise the experimental source-only mora/stress alternatives."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from independent_latin_mora import candidates, arpabet_candidate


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
    assert arpabet_candidate('HH IY1') == '`[.1hI]'
    assert arpabet_candidate('W IH1 N D OW0') == '`[.0u.1iN.0dO]'
    assert arpabet_candidate('W IH1 N D OW0 Z') == '`[.0u.1iN.0dO.0zu]'
    assert arpabet_candidate('R EH1 D') == '`[.1re.0do]'
    assert arpabet_candidate('R IY1 D') == '`[.1rI.0do]'
    assert arpabet_candidate('S T AA1 P') == '`[.0su.1ta.0pu]'
    assert arpabet_candidate('SH IH1 P') is None  # unsupported consonant
    assert arpabet_candidate('IY0') is None       # no primary stress
    assert arpabet_candidate('HH1 IY1') is None  # consonant stress is invalid
    print('Independent mora/stress alternatives, ambiguity and unsupported input passed')

if __name__ == '__main__': check()
