#!/usr/bin/env python3
"""Compare native English-only candidates with the independent specification."""
import argparse
import ctypes as C
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from independent_latin_mora import arpabet_candidate


def configure(lib):
    lib.rjp_latin_arpabet_candidate.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)]
    return lib.rjp_latin_arpabet_candidate


def check(function, raw):
    data=raw.encode('ascii')
    output=C.create_string_buffer(4096); written=C.c_size_t()
    status=function(data,len(data),output,len(output),C.byref(written))
    expected=arpabet_candidate(raw)
    actual=output.value.decode('ascii') if status==1 else None
    assert status in (0,1) and actual==expected, (raw,status,actual,expected)
    if status==1: assert written.value==len(output.value)
    return status


def fixtures(function):
    for value in ('HH IY1','W IH1 N D OW0','W IH1 N D OW0 Z','R EH1 D','R IY1 D',
                  'S T AA1 P','SH IH1 P','IY0','HH1 IY1','HH IY1 HH IY1',
                  '  HH\tIY1\n','', 'A'*20,'HH IY9','N V D EY1'):
        check(function,value)
    raw=b'W IH1 N D OW0 Z';out=C.create_string_buffer(b'untouched',32);written=C.c_size_t()
    assert function(raw,len(raw),out,1,C.byref(written))==-1
    assert out.value==b'untouched' and written.value>1
    size=written.value
    assert function(raw,len(raw),out,size,C.byref(written))==-1 and out.value==b'untouched'
    assert function(raw,len(raw),out,size+1,C.byref(written))==1 and len(out.value)==size
    for raw in (b'\xff',b'HH\x00IY1',b'HH IY1 '*81,b' '*1025):
        out=C.create_string_buffer(b'untouched',32);written=C.c_size_t(999)
        assert function(raw,len(raw),out,len(out),C.byref(written))==0
        assert out.value==b'untouched' and written.value==0
    print('Native ARPAbet candidates, unsupported inputs and bounded buffers passed')


def source(function,path):
    with path.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()=='81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'
    count=supported=0
    with path.open(encoding='utf8') as stream:
        for line in stream:
            match=re.fullmatch(r'([a-z]{1,64})(?:\((\d+)\))? +([A-Z0-9 ]+)\s*',line)
            if not match:continue
            supported+=check(function,match[3]);count+=1
    assert count==125834 and supported==82299, (count,supported)
    print(f'Native and independent Python agree for all {count} eligible CMUdict variants; {supported} supported')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path);p.add_argument('--cmudict',type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as d:
        target=args.library.resolve() if args.library else Path(d)/'arpabet.so'
        if not args.library:
            subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-pedantic','-fPIC','-shared',
                            '-I'+str(ROOT/'include'),str(ROOT/'experiments/independent_japanese_arpabet.c'),'-o',str(target)],check=True)
        lib=C.CDLL(str(target));function=configure(lib)
        fixtures(function)
        if args.cmudict:source(function,args.cmudict)

if __name__=='__main__':main()
