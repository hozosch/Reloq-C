#!/usr/bin/env python3
"""Exercise independent source candidates without choosing speech output."""
import argparse
import csv
import ctypes as C
import hashlib
import json
import lzma
from pathlib import Path
import random
import re
import subprocess
import tempfile
import unicodedata

import test_independent_japanese_analyzer as jp

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'f846b0904ae3bb01e7d451cd243c793929739cb70db4d0ba055f535f2c755252'

class LatinIndex(C.Structure):
    _fields_ = [('words', jp.Lexicon)]
class LatinMatch(C.Structure):
    _fields_ = [('records', jp.Range), ('casing', C.c_int), ('romaji_possible', C.c_int)]
class Candidate(C.Structure):
    _fields_ = [(name, C.c_char_p) for name in ('origin','surface','kind','pronunciation','reading',
        'accent','accent_connection','part_of_speech','source_left_id','source_right_id','source_cost',
        'variant','reserved','raw_source_record')]


def compile_library(target):
    names = ('lexicon','lattice','matrix','unknown','analyzer','latin','arpabet')
    subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-pedantic','-fPIC','-shared',
                    '-I'+str(ROOT/'include'), *[str(ROOT/'experiments'/f'independent_japanese_{n}.c') for n in names],
                    str(ROOT/'src/reloq_japanese_romaji.c'), '-o',str(target)], check=True)


def configure(lib):
    jp.configure(lib)
    lib.rjp_latin_init.argtypes = [C.POINTER(LatinIndex), C.c_void_p, C.c_size_t]
    lib.rjp_latin_find.argtypes = [C.POINTER(LatinIndex), C.c_void_p, C.c_size_t, C.POINTER(LatinMatch)]
    lib.rjp_latin_find_token.argtypes = [C.POINTER(LatinIndex), C.c_void_p, C.c_size_t, C.POINTER(jp.Token), C.POINTER(LatinMatch)]
    lib.rjp_latin_candidate.argtypes = [C.POINTER(LatinIndex), LatinMatch, C.c_uint32, C.POINTER(Candidate)]
    lib.rjp_latin_romaji_candidate.argtypes = [C.c_void_p, C.c_size_t, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]
    lib.rjp_latin_arpabet_candidate.argtypes = [C.c_void_p, C.c_size_t, C.c_void_p, C.c_size_t, C.POINTER(C.c_size_t)]


def native_arpabet(lib, pronunciation):
    raw=pronunciation.encode('ascii'); output=C.create_string_buffer(4096); written=C.c_size_t()
    status=lib.rjp_latin_arpabet_candidate(raw,len(raw),output,len(output),C.byref(written))
    assert status in (0,1)
    return output.value.decode('ascii') if status else None


def find(lib, index, word):
    raw = word.encode('utf8'); match = LatinMatch()
    assert lib.rjp_latin_find(C.byref(index), raw, len(raw), C.byref(match)), word
    result = []
    for i in range(match.records.count):
        row = Candidate()
        assert lib.rjp_latin_candidate(C.byref(index), match, i, C.byref(row))
        result.append(tuple(getattr(row, n).decode('utf8') for n, _ in Candidate._fields_))
    assert not lib.rjp_latin_candidate(C.byref(index), match, match.records.count, C.byref(Candidate()))
    return match, result


def sample_tests(lib, index):
    for word in ('window', 'windows', 'he', 'nvda', 'live', 'read'):
        lower, entries = find(lib, index, word)
        title, titled = find(lib, index, word.title())
        upper, capital = find(lib, index, word.upper())
        assert entries == titled == capital and (lower.casing, title.casing, upper.casing) == (0,1,2)
    mixed, nvda = find(lib, index, 'nVDA')
    assert mixed.casing == 3 and any(e[0] == 'nvdajp' and e[3] == 'エヌブイディーエー' for e in nvda)
    _, he = find(lib, index, 'he')
    assert any(e[0]=='cmudict' and e[3]=='HH IY1' for e in he)
    assert any(e[0]=='neologd' and e[3]=='ヒー' for e in he)
    assert any(e[0]=='aligned_cmu_neologd' and e[3]=='`[.1hI]' for e in he)
    _, read = find(lib, index, 'read')
    assert {'R EH1 D', 'R IY1 D'} <= {e[3] for e in read if e[0] == 'cmudict'}
    for word, expected in (('window','`[.0u.1iN.0dO]'), ('windows','`[.0u.1iN.0dO.0zu]')):
        _, rows = find(lib, index, word)
        assert any(e[0]=='canonical_family' and e[2]=='RELOQ_PHONES' and e[3]==expected for e in rows)
        if word == 'windows':
            assert any(e[0]=='aligned_cmu_neologd' and e[3]=='`[.0u.1iN.0do.0u.0zu]' for e in rows)
    missing, rows = find(lib, index, 'xqzqzxqzqzxqz')
    assert not rows and not missing.romaji_possible
    for word in (b'', b'a-b', b'he1', b'hello world', b'A'*65, 'の'.encode('utf8'), 'ｗｉｎｄｏｗｓ'.encode('utf8')):
        match = LatinMatch(); assert not lib.rjp_latin_find(C.byref(index), word, len(word), C.byref(match))
    # Alternatives are exposed together: a romaji candidate is not an implicit choice.
    output = C.create_string_buffer(1024); written = C.c_size_t()
    word = b'he'; assert lib.rjp_latin_romaji_candidate(word,len(word),output,len(output),C.byref(written)) == 1
    assert output.value.decode() == 'ヘ' and written.value == len(output.value)
    tiny = C.create_string_buffer(b'XX', 3); written = C.c_size_t()
    assert lib.rjp_latin_romaji_candidate(word,len(word),tiny,1,C.byref(written)) == -1
    assert tiny.value == b'XX' and written.value > 1
    tiny = C.create_string_buffer(b'XX',3); written = C.c_size_t(123)
    assert lib.rjp_latin_romaji_candidate(b'nvda',4,tiny,3,C.byref(written)) == 0
    assert tiny.value == b'XX' and written.value == 0
    print('Latin variants, casing, romaji alternative, buffer handling and requested words passed')


def mixed_tests(lib, index, lexpath, matpath):
    lb = C.create_string_buffer(lexpath.read_bytes()); mb = C.create_string_buffer(matpath.read_bytes())
    lex = jp.Lexicon(); mat = jp.Matrix(); analyzer = jp.Analyzer()
    assert lib.reloq_jp_lexicon_init(C.byref(lex), lb, len(lb)-1)
    assert lib.reloq_jp_matrix_init(C.byref(mat), mb, len(mb)-1)
    max_key = lib.reloq_jp_lexicon_max_key_bytes(C.byref(lex))
    try:
        for word in ('Windows','windows','Window','window','NVDA','nVDA','he'):
            text = ('これは'+word+'の音を聞きます。').encode('utf8')
            data = C.create_string_buffer(text); output = (jp.Token*(len(text)+1))()
            needed = C.c_size_t(); total = C.c_int64(); trailing = C.c_size_t()
            assert lib.rjp_analyze(C.byref(analyzer),C.byref(lex),C.byref(mat),max_key,data,len(text),output,
                                   len(output),C.byref(needed),C.byref(total),C.byref(trailing)) == 0
            surfaces = [text[t.surface_start:t.end].decode('utf8') for t in output[:needed.value]]
            assert word in surfaces and 'の' in surfaces and 'を' in surfaces, surfaces
            for tok in output[:needed.value]:
                value = text[tok.surface_start:tok.end].decode('utf8')
                match = LatinMatch(); valid = lib.rjp_latin_find_token(C.byref(index),data,len(text),C.byref(tok),C.byref(match))
                if value == word:
                    assert valid and match.records.count > 0
                else:
                    assert not valid, value
            assert text == ('これは'+word+'の音を聞きます。').encode('utf8')
        invalid = jp.Token(); invalid.surface_start = 5; invalid.end = 99999
        assert not lib.rjp_latin_find_token(C.byref(index),b'abc',3,C.byref(invalid),C.byref(LatinMatch()))
        print('Latin lookup attached to sentence token offsets; Japanese particles retained')
    finally: lib.rjp_analyzer_dispose(C.byref(analyzer))


def reservoir(stream, count, rng):
    sample = []
    for i, value in enumerate(stream):
        if i < count: sample.append(value)
        else:
            j = rng.randrange(i+1)
            if j < count: sample[j] = value
    return sample


def source_tests(lib, index, neologd, cmudict, naist):
    sources = [('neologd', neologd, '471ae4ac077a7d5f5b40ac5c3d097cdf5d658a71b1cc042db5bdb176790ba2c5'),
               ('cmudict', cmudict, '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'),
               ('naist', naist, 'ab4463fb4aa953986b4e4be13d332e5ca4bb0451615f34fdefc46c971ec8016e')]
    rng = random.Random(81121210)
    tested = 0
    for origin, path, digest in sources:
        with path.open('rb') as stream: assert hashlib.file_digest(stream, 'sha256').hexdigest() == digest
        if origin == 'cmudict':
            def examples():
                with path.open(encoding='utf8') as stream:
                    for line in stream:
                        m = re.fullmatch(r'([a-z]{1,64})(?:\((\d+)\))? +([A-Z0-9 ]+)\s*',line)
                        if m:
                            key,variant,phones=m.groups()
                            yield key, [key, variant or '1', phones]
        else:
            def examples():
                opener = lzma.open if origin == 'neologd' else open
                encoding = 'utf8' if origin == 'neologd' else 'utf-8-sig'
                with opener(path,'rt',encoding=encoding,newline='') as stream:
                    for row in csv.reader(stream):
                        if len(row) != (13 if origin == 'neologd' else 15): continue
                        if not re.fullmatch(r'[A-Za-zＡ-Ｚａ-ｚ]{1,64}',row[0]): continue
                        key=unicodedata.normalize('NFKC',row[0]).lower()
                        if re.fullmatch('[a-z]{1,64}',key): yield key,row
        sample = reservoir(examples(), 1500 if origin != 'naist' else 500, rng)
        assert len(sample) >= (500 if origin == 'naist' else 1500)
        for key, raw in sample:
            _, candidates = find(lib,index,key.swapcase())
            assert any(row[0] == origin and json.loads(row[13]) == raw for row in candidates), (origin,key,raw)
            tested += 1
    print(f'{tested} independently sampled CMUdict, NEologd and NAIST rows preserved in full')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--latin',type=Path,required=True);p.add_argument('--lexicon',type=Path,required=True);p.add_argument('--matrix',type=Path,required=True)
    p.add_argument('--library',type=Path);p.add_argument('--neologd',type=Path);p.add_argument('--cmudict',type=Path);p.add_argument('--naist',type=Path)
    args=p.parse_args()
    if any((args.neologd,args.cmudict,args.naist)) and not all((args.neologd,args.cmudict,args.naist)):
        p.error('Provide all three source paths or none')
    with tempfile.TemporaryDirectory() as d:
        path=args.library.resolve() if args.library else Path(d)/'libjplatin.so'
        if not args.library: compile_library(path)
        lib=C.CDLL(str(path));configure(lib)
        raw=args.latin.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == '5792d4e18c9ac49866109dd04e98e37415d339a4d74158f996f76846dfb4b528'
        blob=C.create_string_buffer(raw); index=LatinIndex()
        assert bytes(blob)[36:68].hex() == MANIFEST
        assert lib.rjp_latin_init(C.byref(index),blob,len(blob)-1)
        assert index.words.keys == 143146 and index.words.records == 214846
        wrong=C.create_string_buffer(args.lexicon.read_bytes())
        assert not lib.rjp_latin_init(C.byref(LatinIndex()),wrong,len(wrong)-1)
        assert not lib.rjp_latin_init(C.byref(LatinIndex()),blob,67)
        sample_tests(lib,index); mixed_tests(lib,index,args.lexicon,args.matrix)
        if args.neologd: source_tests(lib,index,args.neologd,args.cmudict,args.naist)

if __name__ == '__main__': main()
